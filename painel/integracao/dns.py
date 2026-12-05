"""F2.3 - DNS (BIND 9): validação, geração das zonas, aplicação e consulta.

Destino: /opt/console/app/painel/integracao/dns.py
O banco é a fonte da verdade. Cada aplicação gera o arquivo de zona INTEIRO,
grava uma VersaoConfig e envia pelo gateway (dns-aplicar ZONA, conteúdo no stdin).
Sucesso só quando o serial devolvido pelo servidor é o serial novo.
"""
import hashlib
import ipaddress
import re
import subprocess

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ..tarefas import executor
from . import remoto
from .erros import ErroConsole

ROTULO = re.compile(r"^(@|[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)$")
FQDN = re.compile(r"^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\.?$")
TXT_OK = re.compile(r'^[\x20-\x7e]{1,200}$')


def zonas():
    return [settings.DNS["zona"], settings.DNS["reversa"]]


def _rede():
    return ipaddress.ip_network(settings.DNS["rede"])


def _absoluto(nome):
    """'site' -> 'site.empresa.test.' ; 'algo.outro.' fica como está."""
    nome = nome.strip().lower()
    if nome.endswith("."):
        return nome
    if FQDN.match(nome) and "." in nome:
        return nome + "."
    return f"{nome}.{settings.DNS['zona']}."


def _destino(valor):
    """Destino de CNAME/MX: rótulo da zona ('mail') ou nome completo (vira absoluto, com ponto final)."""
    valor = (valor or "").strip().lower()
    if ROTULO.match(valor) and valor != "@":
        return valor
    if FQDN.match(valor):
        return valor if valor.endswith(".") else valor + "."
    raise ErroConsole("Destino inválido: use um nome da zona (ex.: mail) ou um nome completo.", "dns_valor")


def validar(dados, registro_id=None):
    """Valida e normaliza um registro vindo do formulário. Levanta ErroConsole."""
    from ..models import RegistroDNS

    zona = (dados.get("zona") or settings.DNS["zona"]).strip().lower()
    nome = (dados.get("nome") or "").strip().lower()
    tipo = (dados.get("tipo") or "").strip().upper()
    valor = (dados.get("valor") or "").strip()
    try:
        ttl = int(dados.get("ttl") or 300)
    except ValueError:
        raise ErroConsole("TTL deve ser número inteiro.", "dns_ttl")
    if zona not in zonas():
        raise ErroConsole("Zona não gerenciada pelo console.", "dns_zona")
    if not ROTULO.match(nome):
        raise ErroConsole(
            "Nome inválido: use letras minúsculas, números e hífen (até 63), sem ponto.", "dns_nome"
        )
    if not 60 <= ttl <= 86400:
        raise ErroConsole("TTL fora da faixa (60 a 86400 s).", "dns_ttl")
    prioridade = None
    if zona == settings.DNS["reversa"]:
        if tipo != "PTR":
            raise ErroConsole("Na zona reversa só é permitido PTR.", "dns_tipo")
        if not nome.isdigit() or not 1 <= int(nome) <= 254:
            raise ErroConsole("Na zona reversa o nome é o último octeto (1 a 254).", "dns_nome")
        if not FQDN.match(valor.lower()):
            raise ErroConsole("O PTR deve apontar para um nome completo.", "dns_valor")
        valor = _absoluto(valor)
    elif tipo == "A":
        try:
            ip = ipaddress.ip_address(valor)
        except ValueError:
            raise ErroConsole("Endereço IPv4 inválido.", "dns_valor")
        if ip.version != 4 or ip not in _rede():
            raise ErroConsole(f"O endereço precisa estar em {settings.DNS['rede']}.", "dns_valor")
    elif tipo == "CNAME":
        if nome == "@":
            raise ErroConsole("A raiz da zona não pode ser CNAME.", "dns_nome")
        valor = _destino(valor)
    elif tipo == "MX":
        try:
            prioridade = int(dados.get("prioridade") or 10)
        except ValueError:
            raise ErroConsole("Prioridade do MX deve ser número.", "dns_valor")
        if not 0 <= prioridade <= 100:
            raise ErroConsole("Prioridade do MX entre 0 e 100.", "dns_valor")
        valor = _destino(valor)
    elif tipo == "TXT":
        if not TXT_OK.match(valor) or '"' in valor:
            raise ErroConsole("TXT: até 200 caracteres ASCII imprimíveis, sem aspas.", "dns_valor")
    else:
        raise ErroConsole("Tipo não permitido.", "dns_tipo")

    outros = RegistroDNS.objects.filter(zona=zona, nome=nome).exclude(pk=registro_id)
    if tipo == "CNAME" and outros.exists():
        raise ErroConsole("CNAME não pode coexistir com outro registro de mesmo nome.", "dns_conflito")
    if outros.filter(tipo="CNAME").exists():
        raise ErroConsole("Já existe um CNAME com esse nome.", "dns_conflito")
    if outros.filter(tipo=tipo, valor=valor).exists():
        raise ErroConsole("Registro duplicado.", "dns_duplicado")
    if tipo in ("CNAME", "MX"):
        sufixo = "." + settings.DNS["zona"] + "."
        alvo = valor[: -len(sufixo)] if valor.endswith(sufixo) else (None if valor.endswith(".") else valor)
        if alvo and not RegistroDNS.objects.filter(zona=settings.DNS["zona"], nome=alvo, tipo="A").exists():
            raise ErroConsole(f"O destino '{valor}' não tem registro A na zona.", "dns_destino")
    return {"zona": zona, "nome": nome, "tipo": tipo, "valor": valor, "ttl": ttl, "prioridade": prioridade}


# --- geração do arquivo de zona ---------------------------------------------------------
def _serial_novo(zona):
    from ..models import VersaoConfig

    hoje = int(timezone.localdate().strftime("%Y%m%d")) * 100
    ultimo = VersaoConfig.objects.filter(servico=f"dns:{zona}").order_by("-numero").first()
    atual = 0
    if ultimo:
        m = re.search(r"\(\s*(\d{10})", ultimo.conteudo)
        atual = int(m.group(1)) if m else 0
    try:
        ativo = int(serial_ativo(zona) or 0)
    except Exception:
        ativo = 0
    return max(hoje + 1, atual + 1, ativo + 1)


def gerar_zona(zona, serial, registros=None):
    from ..models import RegistroDNS

    cfg = settings.DNS
    if registros is None:
        registros = RegistroDNS.objects.filter(zona=zona).order_by("tipo", "nome")
    ns = f"{cfg['ns']}.{cfg['zona']}."
    linhas = [
        f"; Gerado pelo Console N2 em {timezone.localtime():%Y-%m-%d %H:%M:%S} - NÃO editar à mão",
        "$TTL 300",
        f"@ IN SOA {ns} {cfg['email_soa']}.{cfg['zona']}. ( {serial} 3600 900 604800 300 )",
        f"@ IN NS {ns}",
    ]
    for r in registros:
        if r.tipo == "MX":
            dado = f"{r.prioridade or 10} {r.valor}"
        elif r.tipo == "TXT":
            dado = f'"{r.valor}"'
        else:
            dado = r.valor
        linhas.append(f"{r.nome:<20} {r.ttl} IN {r.tipo:<5} {dado}")
    return "\n".join(linhas) + "\n"


def preparar_versao(zona, autor, descricao=""):
    from ..models import VersaoConfig

    with transaction.atomic():
        serial = _serial_novo(zona)
        texto = gerar_zona(zona, serial)
        servico = f"dns:{zona}"
        ultimo = VersaoConfig.objects.filter(servico=servico).order_by("-numero").first()
        v = VersaoConfig.objects.create(
            servico=servico,
            numero=(ultimo.numero + 1) if ultimo else 1,
            conteudo=texto,
            sha256=hashlib.sha256(texto.encode()).hexdigest(),
            autor=autor,
            descricao=descricao[:200],
        )
    return v, serial


def _aplicar_texto(zona, texto, serial):
    r = remoto.executar("dns-aplicar", zona, entrada=texto, timeout=60)
    if r["status"] == 4:
        raise ErroConsole("named-checkzone recusou a zona; a versão anterior continua ativa. " + r["erro"][:300], "dns_invalida")
    remoto.exigir_ok(r, "Falha ao aplicar a zona")
    saida = remoto.chave_valor(r["saida"])
    if str(saida.get("serial")) != str(serial):
        raise ErroConsole(
            f"Zona instalada, mas o servidor responde com serial {saida.get('serial')} (esperado {serial}).",
            "dns_serial",
        )
    return saida


@executor("dns.aplicar")
def aplicar(t):
    from ..models import VersaoConfig

    v = VersaoConfig.objects.get(pk=t.parametros["versao_id"])
    serial = t.parametros["serial"]
    try:
        saida = _aplicar_texto(t.recurso, v.conteudo, serial)
    except ErroConsole:
        ressincronizar(t.recurso)  # o banco volta a refletir a última versão aplicada
        raise
    v.aplicada, v.tarefa_id, v.validacao = True, t.pk, saida.get("validacao", "")
    v.save(update_fields=["aplicada", "tarefa", "validacao"])
    return {"zona": t.recurso, "versao": v.numero, "serial": serial}


def ressincronizar(zona):
    """Recarrega os registros não protegidos a partir da última versão APLICADA da zona."""
    from ..models import RegistroDNS, VersaoConfig

    ultima = VersaoConfig.objects.filter(servico=f"dns:{zona}", aplicada=True).order_by("-numero").first()
    if ultima is None:
        return
    with transaction.atomic():
        RegistroDNS.objects.filter(zona=zona, protegido=False).delete()
        for r in importar_texto(zona, ultima.conteudo):
            if not RegistroDNS.objects.filter(zona=zona, nome=r["nome"], tipo=r["tipo"], valor=r["valor"]).exists():
                RegistroDNS.objects.create(zona=zona, criado_por="ressincronizacao", **r)


@executor("dns.restaurar")
def restaurar(t):
    """Reaplica o CONTEÚDO de uma versão antiga com serial NOVO e recarrega o banco a partir dela."""
    from ..models import RegistroDNS, VersaoConfig

    antiga = VersaoConfig.objects.get(pk=t.parametros["versao_id"])
    zona = t.recurso
    serial = _serial_novo(zona)
    texto = re.sub(r"\(\s*\d{10}", f"( {serial}", antiga.conteudo, count=1)
    saida = _aplicar_texto(zona, texto, serial)
    registros = importar_texto(zona, texto)
    with transaction.atomic():
        RegistroDNS.objects.filter(zona=zona, protegido=False).delete()
        for r in registros:
            if not RegistroDNS.objects.filter(zona=zona, nome=r["nome"], tipo=r["tipo"], valor=r["valor"]).exists():
                RegistroDNS.objects.create(zona=zona, criado_por="restauracao", **r)
        ultimo = VersaoConfig.objects.filter(servico=f"dns:{zona}").order_by("-numero").first()
        VersaoConfig.objects.create(
            servico=f"dns:{zona}", numero=ultimo.numero + 1, conteudo=texto,
            sha256=hashlib.sha256(texto.encode()).hexdigest(), autor=t.usuario.username if t.usuario else "",
            aplicada=True, tarefa=t, validacao=saida.get("validacao", ""),
            descricao=f"restauração da v{antiga.numero}",
        )
    return {"zona": zona, "restaurada_de": antiga.numero, "serial": serial}


def importar_texto(zona, texto):
    """Lê as linhas geradas por gerar_zona() de volta para dicionários (usado na restauração).

    Formato das linhas de registro: NOME TTL IN TIPO DADO...  (SOA e NS da raiz são ignorados)
    """
    regs = []
    for linha in texto.splitlines():
        p = linha.split()
        if len(p) < 5 or linha.startswith((";", "$")) or p[2] != "IN":
            continue
        nome, ttl, tipo = p[0], int(p[1]), p[3]
        if tipo == "MX":
            regs.append({"nome": nome, "ttl": ttl, "tipo": tipo, "prioridade": int(p[4]), "valor": p[5]})
        elif tipo == "TXT":
            regs.append({"nome": nome, "ttl": ttl, "tipo": tipo, "prioridade": None,
                         "valor": " ".join(p[4:]).strip('"')})
        elif tipo in ("A", "CNAME", "PTR"):
            regs.append({"nome": nome, "ttl": ttl, "tipo": tipo, "prioridade": None, "valor": p[4]})
    return regs


# --- consulta de teste (dig com argumentos fixos) ---------------------------------------
def consultar(nome, tipo="A", tcp=False):
    nome = (nome or "").strip().lower().rstrip(".")
    tipo = (tipo or "A").upper()
    if tipo not in ("A", "MX", "CNAME", "TXT", "PTR", "SOA", "NS"):
        raise ErroConsole("Tipo de consulta inválido.", "dns_tipo")
    if tipo == "PTR":
        try:
            nome = ipaddress.ip_address(nome).reverse_pointer
        except ValueError:
            raise ErroConsole("Para PTR informe um endereço IPv4.", "dns_valor")
    elif not FQDN.match(nome + ".") and not ROTULO.match(nome):
        raise ErroConsole("Nome inválido.", "dns_nome")
    if "." not in nome:
        nome = f"{nome}.{settings.DNS['zona']}"
    args = ["dig", f"@{settings.DNS['servidor']}", nome, tipo, "+noall", "+answer", "+comments", "+stats",
            "+time=3", "+tries=1"]
    if tcp:
        args.append("+tcp")
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=8, check=False)
    except (OSError, subprocess.SubprocessError):
        raise ErroConsole("Não foi possível executar o dig no servidor.", "dns_indisponivel")
    m = re.search(r"status: (\w+)", r.stdout)
    respostas = [linha for linha in r.stdout.splitlines() if linha and not linha.startswith(";")]
    ms = re.search(r"Query time: (\d+) msec", r.stdout)
    return {
        "consulta": f"{nome} {tipo}{' (TCP)' if tcp else ' (UDP)'}",
        "status": m.group(1) if m else "SEM_RESPOSTA",
        "respostas": respostas,
        "tempo_ms": int(ms.group(1)) if ms else None,
        "servidor": settings.DNS["servidor"],
        "instante": timezone.now().isoformat(),
    }


def serial_ativo(zona):
    r = consultar(zona, "SOA")
    for linha in r["respostas"]:
        p = linha.split()
        if "SOA" in p:
            return p[p.index("SOA") + 3]
    return None
