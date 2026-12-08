"""F4.5 - Laboratório virtual: admissão, provisionamento, prontidão e reconciliação.

Destino: /opt/console/app/painel/integracao/laboratorio.py
O console decide (dono, cota, capacidade); o agente no host executa o VBoxManage.
Estados: solicitada -> em_criacao -> iniciando -> disponivel -> desligada -> em_exclusao -> excluida
         (qualquer passo pode ir para falha)
"""
import json
import logging
import re
import secrets
import socket
import string
import urllib.error
import urllib.request

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .. import auditoria
from ..tarefas import ADIADA, TimeoutRemoto, executor, finalizar, reconciliador
from .erros import ErroConsole

log = logging.getLogger("painel.lab")


# --- segredo da senha de acesso ----------------------------------------------------------
def _fernet():
    from cryptography.fernet import Fernet

    chave = settings.LAB["chave_fernet"]
    if not chave:
        raise ErroConsole("CONSOLE_LAB_CHAVE_FERNET não configurada.", "lab_config")
    return Fernet(chave.encode())


def cifrar(texto):
    return _fernet().encrypt(texto.encode()).decode()


def decifrar(token):
    try:
        return _fernet().decrypt(token.encode()).decode()
    except Exception:
        return "(indisponível)"


# --- cliente do agente --------------------------------------------------------------------
def agente(metodo, caminho, corpo=None, timeout=30, cabecalhos=None):
    cfg = settings.LAB
    req = urllib.request.Request(
        cfg["agente_url"] + caminho, method=metodo,
        data=json.dumps(corpo).encode() if corpo is not None else None,
        headers={"Authorization": "Bearer " + cfg["agente_token"], "Content-Type": "application/json",
                 **(cabecalhos or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("erro", "")
        except Exception:
            msg = ""
        raise ErroConsole(f"O agente recusou ({e.code}): {msg[:200]}", "lab_agente_comando")
    except (socket.timeout, TimeoutError):
        if metodo != "GET":
            raise TimeoutRemoto("O agente não respondeu a tempo; a operação pode ter ocorrido no host.")
        raise ErroConsole("O agente não respondeu a tempo.", "lab_agente_indisponivel")
    except (urllib.error.URLError, OSError):
        raise ErroConsole("Sem comunicação com o agente do host (rede host-only).", "lab_agente_indisponivel")


# --- admissão (reserva de capacidade em transação) ----------------------------------------
def uso_atual():
    from ..models import InstanciaLab

    q = InstanciaLab.objects.filter(estado__in=InstanciaLab.RESERVANDO)
    s = q.aggregate(vcpu=Sum("vcpu"), ram=Sum("ram_mb"))
    return {"vcpu": s["vcpu"] or 0, "ram_mb": s["ram"] or 0, "instancias": q.count(),
            "cap_vcpu": settings.LAB["cap_vcpu"], "cap_ram_mb": settings.LAB["cap_ram_mb"]}


def _verificar_capacidade(vcpu, ram_mb, ignorar_id=None):
    from ..models import InstanciaLab

    q = InstanciaLab.objects.filter(estado__in=InstanciaLab.RESERVANDO).exclude(pk=ignorar_id)
    s = q.aggregate(vcpu=Sum("vcpu"), ram=Sum("ram_mb"))
    usados_cpu, usados_ram = s["vcpu"] or 0, s["ram"] or 0
    if usados_cpu + vcpu > settings.LAB["cap_vcpu"] or usados_ram + ram_mb > settings.LAB["cap_ram_mb"]:
        raise ErroConsole(
            f"Capacidade insuficiente: em uso {usados_cpu}/{settings.LAB['cap_vcpu']} vCPU e "
            f"{usados_ram}/{settings.LAB['cap_ram_mb']} MiB; o perfil pede {vcpu} vCPU e {ram_mb} MiB. "
            "Tente mais tarde ou escolha um perfil menor.", "lab_capacidade")


def usuario_so(user):
    nome = re.sub(r"[^a-z0-9_]", "", user.username.lower())
    if not nome or not nome[0].isalpha():
        nome = "u" + nome
    return nome[:30]


def solicitar(request, imagem_id, perfil_id, chave):
    """Admissão: confere imagem, perfil, cota e capacidade e RESERVA na mesma transação."""
    from .. import tarefas
    from ..models import ImagemLab, InstanciaLab, PerfilLab, Tarefa

    chave = (chave or "").strip()[:64]
    if chave:
        existente = Tarefa.objects.filter(chave_idempotencia=chave).first()
        if existente:
            return existente, False
    imagem = ImagemLab.objects.filter(pk=imagem_id, ativa=True).first()
    perfil = PerfilLab.objects.filter(pk=perfil_id, ativo=True).first()
    if imagem is None or perfil is None:
        raise ErroConsole("Imagem ou perfil inválido.", "lab_catalogo")
    user = request.user
    with transaction.atomic():  # modo IMMEDIATE: solicitações concorrentes ficam em fila
        if InstanciaLab.objects.filter(dono=user, estado__in=InstanciaLab.NA_COTA).count() >= settings.LAB["cota_por_usuario"]:
            raise ErroConsole(
                f"Cota atingida: cada usuário pode ter {settings.LAB['cota_por_usuario']} desktop(s). "
                "Exclua um antes de pedir outro.", "lab_cota")
        _verificar_capacidade(perfil.vcpu, perfil.ram_mb)
        base = usuario_so(user).replace("_", "-")
        n = InstanciaLab.objects.filter(nome__startswith=f"LAB-{base}-").count() + 1
        nome = f"LAB-{base}-{n}"
        while InstanciaLab.objects.filter(nome=nome).exists():
            n += 1
            nome = f"LAB-{base}-{n}"
        inst = InstanciaLab.objects.create(
            nome=nome, dono=user, imagem=imagem, perfil=perfil, vcpu=perfil.vcpu, ram_mb=perfil.ram_mb,
            usuario_so=usuario_so(user), operacao=secrets.token_hex(16),
        )
        t, criada = tarefas.solicitar(request, "lab.criar", nome,
                                      {"instancia_id": inst.pk, "imagem": imagem.nome, "perfil": perfil.nome},
                                      chave=chave or None)
        inst.tarefa = t
        inst.save(update_fields=["tarefa"])
    return t, criada


def _instancia(t):
    from ..models import InstanciaLab

    return InstanciaLab.objects.select_related("imagem", "dono").get(pk=t.parametros["instancia_id"])


def _mudar(inst, estado, **campos):
    anterior = inst.estado
    inst.estado = estado
    for k, v in campos.items():
        setattr(inst, k, v)
    inst.save()
    auditoria.registrar("lab.estado", inst.nome, "sucesso", usuario=inst.dono,
                        correlacao=inst.tarefa_id.hex if inst.tarefa_id else "",
                        diferenca={"de": anterior, "para": estado})


# --- handlers do executor ----------------------------------------------------------------
@executor("lab.criar")
def criar(t):
    inst = _instancia(t)
    alfabeto = string.ascii_letters + string.digits
    senha = "".join(secrets.choice(alfabeto) for _ in range(16))
    _mudar(inst, "em_criacao", senha_cifrada=cifrar(senha))
    try:
        r = agente("POST", "/instancias", {
            "nome": inst.nome, "base": inst.imagem.vm_base, "vcpu": inst.vcpu, "ram_mb": inst.ram_mb,
            "dono": inst.usuario_so, "operacao": inst.operacao, "senha": senha,
        }, timeout=300)
    except TimeoutRemoto:
        _mudar(inst, "iniciando", iniciada_em=timezone.now())  # a verificação periódica confirma no host
        return ADIADA
    except ErroConsole as e:
        _mudar(inst, "falha", erro=e.mensagem[:300])
        raise
    _mudar(inst, "iniciando", uuid_vbox=r.get("uuid") or "", iniciada_em=timezone.now())
    return ADIADA  # a conclusão vem da verificação de prontidão


@executor("lab.iniciar")
def iniciar(t):
    inst = _instancia(t)
    with transaction.atomic():
        _verificar_capacidade(inst.vcpu, inst.ram_mb, ignorar_id=inst.pk)
        _mudar(inst, "iniciando", iniciada_em=timezone.now(), tarefa=t, pronta_em=None)
    try:
        agente("POST", f"/instancias/{inst.nome}/iniciar", {}, timeout=120)
    except ErroConsole as e:
        _mudar(inst, "desligada", erro=e.mensagem[:300])
        raise
    return ADIADA


@executor("lab.desligar")
def desligar(t):
    import time

    inst = _instancia(t)
    agente("POST", f"/instancias/{inst.nome}/desligar", {"forcar": False}, timeout=60)
    for _ in range(30):  # até 60 s para o convidado desligar (ACPI)
        e = agente("GET", f"/instancias/{inst.nome}")
        if e.get("estado") in ("poweroff", "aborted", "saved"):
            _mudar(inst, "desligada", pronta_em=None)
            return {"estado_hipervisor": e.get("estado"), "metodo": "acpi"}
        time.sleep(2)
    agente("POST", f"/instancias/{inst.nome}/desligar", {"forcar": True}, timeout=60)
    _mudar(inst, "desligada", pronta_em=None)
    return {"estado_hipervisor": "poweroff", "metodo": "forçado após 60 s sem resposta ao ACPI"}


@executor("lab.excluir")
def excluir(t):
    inst = _instancia(t)
    _mudar(inst, "em_exclusao")
    try:
        agente("DELETE", f"/instancias/{inst.nome}", timeout=240, cabecalhos={"X-Lab-Dono": inst.usuario_so})
    except ErroConsole as e:
        if "inexistente" not in e.mensagem:
            _mudar(inst, "falha", erro=e.mensagem[:300])
            raise
    _mudar(inst, "excluida", senha_cifrada="", ip=None)
    return {"excluida": inst.nome, "politica_dados": "desktop descartável: o disco do clone foi removido"}


def _rdp_aberto(ip):
    try:
        with socket.create_connection((ip, settings.LAB["porta_rdp"]), timeout=3):
            return True
    except OSError:
        return False


def verificar_prontidao():
    """Chamado a cada ~5 s pelo executor: VM ligada NÃO é desktop disponível."""
    from ..models import InstanciaLab

    for inst in InstanciaLab.objects.filter(estado="iniciando").select_related("tarefa", "dono"):
        decorrido = (timezone.now() - (inst.iniciada_em or inst.criada_em)).total_seconds()
        try:
            e = agente("GET", f"/instancias/{inst.nome}", timeout=15)
        except ErroConsole as erro:
            e = {"erro": erro.mensagem}
        pronto = e.get("pronto") and e.get("ip") and e.get("estado") == "running" and _rdp_aberto(e["ip"])
        if pronto:
            _mudar(inst, "disponivel", ip=e["ip"], uuid_vbox=e.get("uuid") or inst.uuid_vbox,
                   pronta_em=timezone.now(), segundos_ate_pronta=round(decorrido, 1), erro="")
            if inst.tarefa and inst.tarefa.estado == "em_execucao":
                finalizar(inst.tarefa, "concluida", {"ip": e["ip"], "uuid": e.get("uuid"),
                                                     "segundos_ate_pronta": round(decorrido, 1)})
        elif decorrido > settings.LAB["prontidao_max_s"]:
            msg = f"Não ficou pronta em {settings.LAB['prontidao_max_s']} s (estado {e.get('estado')}, ip {e.get('ip')})."
            _mudar(inst, "falha", erro=msg)
            if inst.tarefa and inst.tarefa.estado == "em_execucao":
                finalizar(inst.tarefa, "falha", erro=msg + " Recursos parciais: o clone continua no host; exclua pelo painel.")


PERIODICOS = [verificar_prontidao]


# --- reconciliação ------------------------------------------------------------------------
def reconciliar():
    """Compara banco e host. Não apaga nada sozinho: só corrige estados e aponta órfãs."""
    from ..models import InstanciaLab

    host = {i["nome"]: i for i in agente("GET", "/instancias")["instancias"]}
    relatorio = {"corrigidas": [], "orfas_no_host": [], "sumidas_do_host": []}
    vivas = InstanciaLab.objects.exclude(estado="excluida")
    for inst in vivas:
        h = host.get(inst.nome)
        if h is None:
            if inst.estado not in ("solicitada", "em_criacao"):
                relatorio["sumidas_do_host"].append(inst.nome)
                _mudar(inst, "falha", erro="VM não encontrada no host durante a reconciliação.")
            continue
        if h["estado"] == "running" and inst.estado in ("desligada", "falha", "em_criacao"):
            _mudar(inst, "iniciando", iniciada_em=timezone.now())
            relatorio["corrigidas"].append(f"{inst.nome}: running no host -> iniciando")
        elif h["estado"] in ("poweroff", "aborted") and inst.estado in ("disponivel", "iniciando"):
            _mudar(inst, "desligada")
            relatorio["corrigidas"].append(f"{inst.nome}: {h['estado']} no host -> desligada")
    nomes = set(vivas.values_list("nome", flat=True))
    relatorio["orfas_no_host"] = sorted(set(host) - nomes)
    return relatorio


@executor("lab.reconciliar")
def tarefa_reconciliar(t):
    return reconciliar()


@reconciliador("lab")
def reconciliar_tarefa(t):
    """Executor reiniciou com tarefa de laboratório em execução: confere o host antes de repetir."""
    if t.tipo == "lab.reconciliar":
        finalizar(t, "desconhecido", erro="Interrompida; execute a reconciliação de novo.")
        return
    inst = _instancia(t)
    try:
        e = agente("GET", f"/instancias/{inst.nome}", timeout=15)
    except ErroConsole:
        e = None
    if t.tipo in ("lab.criar", "lab.iniciar") and e and e.get("estado") == "running":
        _mudar(inst, "iniciando", iniciada_em=inst.iniciada_em or timezone.now())
        return  # continua em_execucao; verificar_prontidao conclui
    finalizar(t, "desconhecido", erro=f"Executor reiniciado; estado no host: {e.get('estado') if e else 'sem resposta'}.")
