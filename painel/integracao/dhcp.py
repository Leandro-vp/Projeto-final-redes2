"""F3.4 - DHCP (Kea DHCPv4): validação de reservas, geração da configuração e concessões.

Destino: /opt/console/app/painel/integracao/dhcp.py
O console gera o kea-dhcp4.conf INTEIRO a partir de settings.DHCP + reservas do banco,
guarda uma VersaoConfig e envia pelo gateway (dhcp-aplicar, JSON no stdin).
No Kea 2.6 do Debian 13 o hook de reservas (host_cmds) não é livre; por isso as
reservas vão no arquivo e o Kea recarrega com config-reload. Concessões: lease_cmds.
"""
import hashlib
import ipaddress
import json
import re
from datetime import datetime, timezone as tz

from django.conf import settings
from django.db import transaction

from ..tarefas import executor
from . import remoto
from .erros import ErroConsole

MAC = re.compile(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$")
HOST = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
ESTADOS_LEASE = {0: "ativa", 1: "recusada (declined)", 2: "expirada/recuperada"}


def _faixa():
    c = settings.DHCP
    return ipaddress.ip_address(c["faixa_inicio"]), ipaddress.ip_address(c["faixa_fim"])


def validar_reserva(dados, reserva_id=None, concessoes=None):
    from ..models import ReservaDHCP

    mac = (dados.get("mac") or "").strip().lower().replace("-", ":")
    hostname = (dados.get("hostname") or "").strip().lower()
    descricao = (dados.get("descricao") or "").strip()[:120]
    if not MAC.match(mac):
        raise ErroConsole("MAC inválido (formato 08:00:27:aa:bb:cc).", "dhcp_mac")
    if mac in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff") or int(mac[:2], 16) & 1:
        raise ErroConsole("MAC de grupo/broadcast não pode ser reservado.", "dhcp_mac")
    try:
        ip = ipaddress.ip_address((dados.get("ip") or "").strip())
    except ValueError:
        raise ErroConsole("Endereço IPv4 inválido.", "dhcp_ip")
    rede = ipaddress.ip_network(settings.DHCP["rede"])
    if ip.version != 4 or ip not in rede or ip in (rede.network_address, rede.broadcast_address):
        raise ErroConsole(f"O endereço precisa estar dentro de {rede} (sem rede/broadcast).", "dhcp_ip")
    if str(ip) in settings.DHCP["protegidos"]:
        raise ErroConsole("Endereço de infraestrutura (servidor) não pode ser reservado.", "dhcp_ip")
    ini, fim = _faixa()
    if ini <= ip <= fim:
        raise ErroConsole(f"Use um endereço FORA da faixa dinâmica ({ini}–{fim}).", "dhcp_ip")
    if not HOST.match(hostname):
        raise ErroConsole("Hostname inválido (letras minúsculas, números e hífen).", "dhcp_hostname")
    outros = ReservaDHCP.objects.exclude(pk=reserva_id)
    if outros.filter(mac=mac).exists():
        raise ErroConsole("Já existe reserva para esse MAC.", "dhcp_conflito")
    if outros.filter(ip=str(ip)).exists():
        raise ErroConsole("Esse IP já está reservado para outro MAC.", "dhcp_conflito")
    if outros.filter(hostname=hostname).exists():
        raise ErroConsole("Esse hostname já está em outra reserva.", "dhcp_conflito")
    for c in concessoes or []:
        if c["ip"] == str(ip) and c["mac"] != mac and c["estado"] == "ativa":
            raise ErroConsole(f"{ip} está em concessão ATIVA para outro MAC ({c['mac']}).", "dhcp_conflito")
    return {"mac": mac, "ip": str(ip), "hostname": hostname, "descricao": descricao}


def gerar_config(reservas=None):
    from ..models import ReservaDHCP

    c = settings.DHCP
    if reservas is None:
        reservas = ReservaDHCP.objects.order_by("ip")
    cfg = {
        "Dhcp4": {
            "interfaces-config": {"interfaces": [f"{c['interface']}/{c['servidor']}"]},
            "control-socket": {"socket-type": "unix", "socket-name": c["socket"]},
            "lease-database": {"type": "memfile", "persist": True, "lfc-interval": 3600},
            "hooks-libraries": [{"library": c["hook_lease_cmds"]}],
            "valid-lifetime": c["duracao_s"],
            "renew-timer": c["duracao_s"] // 4,
            "rebind-timer": c["duracao_s"] // 2,
            "subnet4": [{
                "id": 1,
                "subnet": c["rede"],
                "pools": [{"pool": f"{c['faixa_inicio']} - {c['faixa_fim']}"}],
                "option-data": [
                    {"name": "domain-name-servers", "data": c["dns"]},
                    {"name": "domain-name", "data": c["dominio"]},
                    {"name": "domain-search", "data": c["dominio"]},
                ],
                "reservations": [
                    {"hw-address": r.mac, "ip-address": r.ip, "hostname": r.hostname} for r in reservas
                ],
            }],
            "loggers": [{
                "name": "kea-dhcp4",
                "output-options": [{"output": "/var/log/kea/kea-dhcp4.log", "maxsize": 1048576, "maxver": 4}],
                "severity": "INFO",
            }],
        }
    }
    return json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"


def preparar_versao(autor, descricao=""):
    from ..models import VersaoConfig

    with transaction.atomic():
        texto = gerar_config()
        ultimo = VersaoConfig.objects.filter(servico="dhcp").order_by("-numero").first()
        return VersaoConfig.objects.create(
            servico="dhcp", numero=(ultimo.numero + 1) if ultimo else 1, conteudo=texto,
            sha256=hashlib.sha256(texto.encode()).hexdigest(), autor=autor, descricao=descricao[:200],
        )


def _aplicar_texto(texto):
    r = remoto.executar("dhcp-aplicar", entrada=texto, timeout=60)
    if r["status"] == 4:
        raise ErroConsole("kea-dhcp4 -t recusou a configuração; a anterior continua ativa. " + r["erro"][:300],
                          "dhcp_invalida")
    if r["status"] == 5:
        raise ErroConsole("O Kea não recarregou a configuração; a anterior foi restaurada.", "dhcp_recarga")
    remoto.exigir_ok(r, "Falha ao aplicar a configuração DHCP")
    return remoto.chave_valor(r["saida"])


def ressincronizar():
    """Banco volta a refletir as reservas da última versão aplicada."""
    from ..models import ReservaDHCP, VersaoConfig

    ultima = VersaoConfig.objects.filter(servico="dhcp", aplicada=True).order_by("-numero").first()
    if ultima is None:
        return
    reservas = json.loads(ultima.conteudo)["Dhcp4"]["subnet4"][0].get("reservations", [])
    with transaction.atomic():
        ReservaDHCP.objects.all().delete()
        for r in reservas:
            ReservaDHCP.objects.create(mac=r["hw-address"], ip=r["ip-address"], hostname=r.get("hostname", ""),
                                       criada_por="ressincronizacao")


@executor("dhcp.aplicar")
def aplicar(t):
    from ..models import VersaoConfig

    v = VersaoConfig.objects.get(pk=t.parametros["versao_id"])
    try:
        saida = _aplicar_texto(v.conteudo)
    except ErroConsole:
        ressincronizar()
        raise
    v.aplicada, v.tarefa_id, v.validacao = True, t.pk, saida.get("validacao", "")
    v.save(update_fields=["aplicada", "tarefa", "validacao"])
    return {"versao": v.numero, "reservas": len(json.loads(v.conteudo)["Dhcp4"]["subnet4"][0]["reservations"])}


@executor("dhcp.restaurar")
def restaurar(t):
    from ..models import ReservaDHCP, VersaoConfig

    antiga = VersaoConfig.objects.get(pk=t.parametros["versao_id"], servico="dhcp")
    saida = _aplicar_texto(antiga.conteudo)
    reservas = json.loads(antiga.conteudo)["Dhcp4"]["subnet4"][0].get("reservations", [])
    with transaction.atomic():
        ReservaDHCP.objects.all().delete()
        for r in reservas:
            ReservaDHCP.objects.create(mac=r["hw-address"], ip=r["ip-address"], hostname=r.get("hostname", ""),
                                       criada_por="restauracao")
        ultimo = VersaoConfig.objects.filter(servico="dhcp").order_by("-numero").first()
        VersaoConfig.objects.create(
            servico="dhcp", numero=ultimo.numero + 1, conteudo=antiga.conteudo, sha256=antiga.sha256,
            autor=t.usuario.username if t.usuario else "", aplicada=True, tarefa=t,
            validacao=saida.get("validacao", ""), descricao=f"restauração da v{antiga.numero}",
        )
    return {"restaurada_de": antiga.numero, "reservas": len(reservas)}


def concessoes():
    r = remoto.exigir_ok(remoto.executar("dhcp-concessoes", timeout=20), "Não foi possível consultar o Kea")
    try:
        dados = json.loads(r["saida"])
    except ValueError:
        raise ErroConsole("Resposta inesperada do socket de controle do Kea.", "dhcp_indisponivel")
    if dados.get("result") not in (0, 3):  # 3 = nenhuma concessão
        raise ErroConsole("O Kea recusou a consulta de concessões: " + str(dados.get("text"))[:200], "dhcp_indisponivel")
    lista = []
    for c in (dados.get("arguments") or {}).get("leases", []):
        inicio = c.get("cltt", 0)
        validade = inicio + c.get("valid-lft", 0)
        lista.append({
            "ip": c.get("ip-address"),
            "mac": (c.get("hw-address") or "").lower(),
            "hostname": c.get("hostname", ""),
            "inicio": datetime.fromtimestamp(inicio, tz.utc).isoformat() if inicio else None,
            "validade": datetime.fromtimestamp(validade, tz.utc).isoformat() if inicio else None,
            "estado": ESTADOS_LEASE.get(c.get("state", 0), str(c.get("state"))),
            "expirada": validade < datetime.now(tz.utc).timestamp(),
        })
    return sorted(lista, key=lambda x: ipaddress.ip_address(x["ip"]))


def estado_kea():
    r = remoto.executar("dhcp-estado", timeout=15)
    if r["status"] != 0:
        return {"ok": False, "texto": r["erro"][:200]}
    return {"ok": True, "texto": r["saida"][:600]}
