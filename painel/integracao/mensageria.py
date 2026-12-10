"""F5.3 - Mensageria (RabbitMQ): adaptador da API HTTP de gerenciamento + handlers de tarefa.

Destino: /opt/console/app/painel/integracao/mensageria.py
O backend fala só com http://127.0.0.1:15672 (o plugin de gerenciamento não escuta na rede).
Antes de cada alteração, as definições atuais (filas, exchanges, permissões) são salvas
em VersaoConfig "mq" para permitir restauração. Corpos de mensagem NUNCA vão para a auditoria.
"""
import base64
import hashlib
import json
import re
import secrets
import string
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.utils import timezone

from ..tarefas import executor
from .erros import ErroConsole

NOME_FILA = re.compile(r"^[a-z][a-z0-9._-]{2,59}$")
NOME_USUARIO = re.compile(r"^[a-z][a-z0-9_-]{2,39}$")
EXCHANGE = "pedidos.ex"
DLX = "pedidos.dlx"


def _vh():
    return urllib.parse.quote(settings.MQ["vhost"], safe="")


def _q(nome):
    return urllib.parse.quote(nome, safe="")


def api(metodo, caminho, corpo=None, timeout=8):
    cfg = settings.MQ
    cred = base64.b64encode(f"{cfg['usuario']}:{cfg['senha']}".encode()).decode()
    req = urllib.request.Request(
        cfg["url_api"] + "/api" + caminho, method=metodo,
        data=json.dumps(corpo).encode() if corpo is not None else None,
        headers={"Content-Type": "application/json", "Authorization": "Basic " + cred},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            dados = r.read()
            return json.loads(dados) if dados else None
    except urllib.error.HTTPError as e:
        try:
            motivo = json.loads(e.read()).get("reason", "")
        except Exception:
            motivo = ""
        if e.code == 401:
            raise ErroConsole("O RabbitMQ recusou as credenciais do console.", "mq_auth")
        if e.code == 404:
            raise ErroConsole("Recurso não encontrado no RabbitMQ.", "nao_encontrado")
        raise ErroConsole(f"O RabbitMQ recusou a operação ({e.code}): {str(motivo)[:200]}", "mq_recusado")
    except (urllib.error.URLError, OSError):
        raise ErroConsole("RabbitMQ indisponível (API de gerenciamento sem resposta).", "mq_indisponivel")


# --- consultas -------------------------------------------------------------------------------
def visao_geral():
    o = api("GET", "/overview")
    nodes = api("GET", "/nodes") or []
    n = nodes[0] if nodes else {}
    return {
        "versao": o.get("rabbitmq_version"), "erlang": o.get("erlang_version"), "no": o.get("node"),
        "totais": o.get("queue_totals", {}), "objetos": o.get("object_totals", {}),
        "taxas": {k: (o.get("message_stats", {}).get(k + "_details") or {}).get("rate")
                  for k in ("publish", "deliver_get", "ack", "redeliver")},
        "memoria_mb": round((n.get("mem_used") or 0) / 2**20, 1),
        "memoria_limite_mb": round((n.get("mem_limit") or 0) / 2**20, 1),
        "disco_livre_mb": round((n.get("disk_free") or 0) / 2**20),
        "descritores": f"{n.get('fd_used')}/{n.get('fd_total')}",
        "alarmes": {"memoria": n.get("mem_alarm"), "disco": n.get("disk_free_alarm")},
        "em_execucao": n.get("running"),
    }


def filas():
    lista = api("GET", f"/queues/{_vh()}") or []
    return [{
        "nome": q["name"], "tipo": q.get("type"), "duravel": q.get("durable"),
        "prontas": q.get("messages_ready", 0), "nao_confirmadas": q.get("messages_unacknowledged", 0),
        "consumidores": q.get("consumers", 0), "estado": q.get("state"),
        "taxa_publicacao": ((q.get("message_stats") or {}).get("publish_details") or {}).get("rate"),
        "taxa_entrega": ((q.get("message_stats") or {}).get("deliver_get_details") or {}).get("rate"),
        "argumentos": q.get("arguments", {}),
    } for q in lista]


def usuarios_broker():
    return {u["name"]: u for u in (api("GET", "/users") or [])}


def permissoes():
    return api("GET", f"/vhosts/{_vh()}/permissions") or []


def espiar(fila, n=5):
    if not NOME_FILA.match(fila or ""):
        raise ErroConsole("Nome de fila inválido.", "mq_nome")
    msgs = api("POST", f"/queues/{_vh()}/{_q(fila)}/get",
               {"count": max(1, min(int(n), 20)), "ackmode": "ack_requeue_true", "encoding": "auto",
                "truncate": 500}) or []
    return [{"message_id": (m.get("properties") or {}).get("message_id"), "redelivered": m.get("redelivered"),
             "tamanho": m.get("payload_bytes"), "previa": str(m.get("payload", ""))[:200],
             "restantes": m.get("message_count")} for m in msgs]


def publicar(texto, chave=None):
    texto = (texto or "").strip()
    if not 1 <= len(texto) <= 2000:
        raise ErroConsole("A mensagem de teste deve ter de 1 a 2000 caracteres.", "mq_mensagem")
    mid = secrets.token_hex(16)
    r = api("POST", f"/exchanges/{_vh()}/{_q(EXCHANGE)}/publish", {
        "routing_key": chave or "pedidos", "payload": texto, "payload_encoding": "string",
        "properties": {"delivery_mode": 2, "message_id": mid, "content_type": "text/plain",
                       "headers": {"origem": "console"}},
    })
    if not (r or {}).get("routed"):
        raise ErroConsole("A mensagem não foi roteada para nenhuma fila (topologia ausente?).", "mq_nao_roteada")
    return {"message_id": mid, "roteada": True, "instante": timezone.now().isoformat()}


# --- versões das definições (backup/restauração) --------------------------------------------
def salvar_definicoes(autor, descricao, tarefa=None):
    from ..models import VersaoConfig

    d = api("GET", f"/definitions/{_vh()}")
    for u in d.get("users", []):  # nunca guardar hash de senha
        u.pop("password_hash", None)
    texto = json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True)
    ultimo = VersaoConfig.objects.filter(servico="mq").order_by("-numero").first()
    return VersaoConfig.objects.create(
        servico="mq", numero=(ultimo.numero + 1) if ultimo else 1, conteudo=texto,
        sha256=hashlib.sha256(texto.encode()).hexdigest(), autor=autor, descricao=descricao[:200],
        aplicada=True, tarefa=tarefa,
    )


# --- handlers de tarefa ----------------------------------------------------------------------
def _autor(t):
    return t.usuario.username if t.usuario else ""


def _declarar_fila(f):
    api("PUT", f"/queues/{_vh()}/{_q(f.nome)}", {"durable": f.duravel, "auto_delete": False,
                                                    "arguments": f.argumentos()})
    if f.exchange:
        api("POST", f"/bindings/{_vh()}/e/{_q(f.exchange)}/q/{_q(f.nome)}",
            {"routing_key": f.chave_roteamento or f.nome})


@executor("mq.topologia")
def topologia(t):
    """Cria a topologia padrão: pedidos.ex -> pedidos (quorum, DLX) e pedidos.dlx -> pedidos.dlq."""
    from ..models import FilaMQ

    salvar_definicoes(_autor(t), "antes de aplicar a topologia padrão", t)
    api("PUT", f"/exchanges/{_vh()}/{_q(EXCHANGE)}", {"type": "direct", "durable": True})
    api("PUT", f"/exchanges/{_vh()}/{_q(DLX)}", {"type": "fanout", "durable": True})
    padrao = [
        dict(nome="pedidos", tipo="quorum", duravel=True, dlx=DLX, limite_entregas=3,
             exchange=EXCHANGE, chave_roteamento="pedidos"),
        dict(nome="pedidos.dlq", tipo="quorum", duravel=True, exchange=DLX, chave_roteamento=""),
    ]
    for p in padrao:
        f, _ = FilaMQ.objects.update_or_create(nome=p["nome"], defaults={**p, "criada_por": _autor(t)})
        _declarar_fila(f)
    nomes = {q["nome"] for q in filas()}
    if not {"pedidos", "pedidos.dlq"} <= nomes:
        raise ErroConsole("As filas não aparecem no broker após a criação.", "mq_divergente")
    return {"filas": sorted(nomes)}


@executor("mq.criar_fila")
def criar_fila(t):
    from ..models import FilaMQ

    salvar_definicoes(_autor(t), f"antes de criar a fila {t.recurso}", t)
    f = FilaMQ.objects.get(nome=t.recurso)
    try:
        _declarar_fila(f)
        if t.recurso not in {q["nome"] for q in filas()}:
            raise ErroConsole("A fila não aparece no broker após a criação.", "mq_divergente")
    except ErroConsole:
        f.delete()  # o estado desejado volta a refletir o broker
        raise
    return {"fila": f.nome, "argumentos": f.argumentos()}


@executor("mq.remover_fila")
def remover_fila(t):
    from ..models import FilaMQ

    salvar_definicoes(_autor(t), f"antes de remover a fila {t.recurso}", t)
    try:
        api("DELETE", f"/queues/{_vh()}/{_q(t.recurso)}")
    except ErroConsole as e:
        if e.codigo != "nao_encontrado":
            raise
    FilaMQ.objects.filter(nome=t.recurso).delete()
    return {"removida": t.recurso}


@executor("mq.esvaziar")
def esvaziar(t):
    antes = next((q["prontas"] for q in filas() if q["nome"] == t.recurso), None)
    api("DELETE", f"/queues/{_vh()}/{_q(t.recurso)}/contents")
    depois = next((q["prontas"] for q in filas() if q["nome"] == t.recurso), None)
    return {"fila": t.recurso, "prontas_antes": antes, "prontas_depois": depois}


@executor("mq.restaurar")
def restaurar(t):
    """Reaplica filas/exchanges/bindings/permissões de uma versão. Usuários não são recriados."""
    from ..models import VersaoConfig

    v = VersaoConfig.objects.get(pk=t.parametros["versao_id"], servico="mq")
    d = json.loads(v.conteudo)
    salvar_definicoes(_autor(t), f"antes de restaurar a v{v.numero}", t)
    d.pop("users", None)
    api("POST", f"/definitions/{_vh()}", d, timeout=30)
    return {"restaurada_de": v.numero, "filas": len(d.get("queues", []))}


@executor("mq.carga")
def carga(t):
    """Roda um cenário de carga do Debian contra o broker e guarda o resultado."""
    from ..models import ExperimentoCarga
    from .mq_carga import executar_cenario

    p = t.parametros
    cfg = settings.MQ
    r = executar_cenario(cfg["amqp_host"], cfg["amqp_porta"], cfg["usuario"], cfg["senha"], cfg["vhost"],
                         p["cenario"], int(p.get("n", 10000)), int(p.get("tamanho", 1024)))
    ExperimentoCarga.objects.create(cenario=p["cenario"], parametros=p, resultado=r, executado_por=_autor(t),
                                    versao_app=p.get("versao_app", ""))
    return {k: r[k] for k in ("cenario", "vazao_fim_a_fim_msg_s", "latencia_ms", "perdidas", "duplicadas")}


# --- usuários de aplicação (síncrono: a senha aparece UMA vez para quem criou) --------------
def criar_usuario_app(nome, papel, autor):
    from ..models import UsuarioMQ

    if not NOME_USUARIO.match(nome or ""):
        raise ErroConsole("Nome de usuário inválido (3 a 40: letras minúsculas, números, _ e -).", "mq_nome")
    if papel not in ("produtor", "consumidor"):
        raise ErroConsole("Papel inválido.", "mq_papel")
    if nome in ("console-api", "guest", "admin") or nome in usuarios_broker():
        raise ErroConsole("Esse usuário já existe no broker.", "mq_conflito")
    senha = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(24))
    salvar_definicoes(autor, f"antes de criar o usuário {nome}")
    api("PUT", f"/users/{_q(nome)}", {"password": senha, "tags": ""})
    perms = {"produtor": {"configure": "^$", "write": r"^pedidos\.ex$", "read": "^$"},
             "consumidor": {"configure": "^$", "write": "^$", "read": r"^pedidos(\.dlq)?$"}}[papel]
    api("PUT", f"/permissions/{_vh()}/{_q(nome)}", perms)
    UsuarioMQ.objects.update_or_create(nome=nome, defaults={"papel": papel, "ativo": True, "criado_por": autor,
                                                            "revogado_em": None})
    return {"usuario": nome, "papel": papel, "senha": senha, "permissoes": perms}


def revogar_usuario_app(nome, autor):
    from ..models import UsuarioMQ

    u = UsuarioMQ.objects.filter(nome=nome, ativo=True).first()
    if u is None:
        raise ErroConsole("Usuário de aplicação não encontrado ou já revogado.", "nao_encontrado")
    salvar_definicoes(autor, f"antes de revogar o usuário {nome}")
    api("DELETE", f"/users/{_q(nome)}")  # o broker fecha as conexões abertas desse usuário
    try:
        for c in api("GET", "/connections") or []:
            if c.get("user") == nome:
                api("DELETE", f"/connections/{_q(c['name'])}")
    except ErroConsole:
        pass
    u.ativo, u.revogado_em = False, timezone.now()
    u.save(update_fields=["ativo", "revogado_em"])
    return {"revogado": nome}
