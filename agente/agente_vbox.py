#!/usr/bin/env python3
"""F4.4 - Agente do laboratório virtual (roda no COMPUTADOR FÍSICO, não no Debian).

Arquivo no host: <pasta do agente>/agente_vbox.py   (Windows ou Linux, Python 3.10+, só biblioteca padrão)

Recebe pedidos autenticados do backend do console (Debian, 192.168.56.10) pela rede
host-only e executa operações DELIMITADAS no VirtualBox: inventariar, clonar,
configurar, iniciar, consultar, desligar e excluir instâncias do projeto.
 - Só aceita a origem configurada (AGENTE_ORIGEM) e o token (AGENTE_TOKEN).
 - Só mexe em VMs com prefixo LAB- marcadas com extradata lab/gerenciada=1.
 - Nunca remove a imagem-base nem VMs que não criou.
 - Executa o VBoxManage com argumentos separados (sem shell) e com timeout.

Variáveis de ambiente (veja agente.env.example):
  AGENTE_TOKEN    token longo e aleatório (o mesmo de CONSOLE_LAB_AGENTE_TOKEN no Debian)
  AGENTE_BIND     IP da host-only no host (padrão 192.168.56.1)
  AGENTE_PORTA    padrão 8765
  AGENTE_ORIGEM   IP do Debian na host-only (padrão 192.168.56.10)
  AGENTE_BASES    bases permitidas "NOME:SNAPSHOT[,NOME:SNAPSHOT]" (padrão BASE-LINUX-v1:v1)
  AGENTE_REDE_LAB nome da rede interna dos desktops (padrão lab)
  AGENTE_MAX_VCPU / AGENTE_MAX_RAM_MB  limites por instância (padrão 2 / 4096)
  VBOXMANAGE      caminho do VBoxManage (Windows: C:\\Program Files\\Oracle\\VirtualBox\\VBoxManage.exe)
"""
import hmac
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSAO = "1.0"
VBOX = os.environ.get("VBOXMANAGE", "VBoxManage")
TOKEN = os.environ.get("AGENTE_TOKEN", "")
BIND = os.environ.get("AGENTE_BIND", "192.168.56.1")
PORTA = int(os.environ.get("AGENTE_PORTA", "8765"))
ORIGEM = {o.strip() for o in os.environ.get("AGENTE_ORIGEM", "192.168.56.10").split(",") if o.strip()}
BASES = dict(
    b.split(":", 1) for b in os.environ.get("AGENTE_BASES", "BASE-LINUX-v1:v1").split(",") if ":" in b
)
REDE_LAB = os.environ.get("AGENTE_REDE_LAB", "lab")
MAX_VCPU = int(os.environ.get("AGENTE_MAX_VCPU", "2"))
MAX_RAM = int(os.environ.get("AGENTE_MAX_RAM_MB", "4096"))

NOME = re.compile(r"^LAB-[a-z0-9-]{1,40}$")
USUARIO = re.compile(r"^[a-z][a-z0-9_]{0,30}$")
OPERACAO = re.compile(r"^[a-f0-9]{32}$")
SENHA = re.compile(r"^[A-Za-z0-9]{12,64}$")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("agente")
_trava_clone = threading.Lock()


class ErroAgente(Exception):
    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.status = status


def vbox(*args, timeout=120, aceitar_erro=False):
    """Executa o VBoxManage SEM shell. Nenhum argumento vem cru do pedido: todos foram validados."""
    try:
        r = subprocess.run([VBOX, *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ErroAgente("VBoxManage excedeu o tempo limite", 504)
    except FileNotFoundError:
        raise ErroAgente("VBoxManage não encontrado (ajuste VBOXMANAGE)", 500)
    if r.returncode != 0 and not aceitar_erro:
        log.warning("VBoxManage %s falhou: %s", args[:2], r.stderr.strip()[:300])
        raise ErroAgente("VBoxManage falhou: " + r.stderr.strip().splitlines()[-1][:200] if r.stderr.strip() else "erro", 502)
    return r.stdout


def info(nome):
    saida = vbox("showvminfo", nome, "--machinereadable", aceitar_erro=True)
    dados = {}
    for linha in saida.splitlines():
        if "=" in linha:
            k, v = linha.split("=", 1)
            dados[k.strip('"')] = v.strip('"')
    return dados


def existe(nome):
    return f'"{nome}"' in vbox("list", "vms")


def extradata(nome, chave):
    s = vbox("getextradata", nome, chave, aceitar_erro=True).strip()
    return s.split("Value: ", 1)[1].strip() if "Value: " in s else ""


def guestprop(nome, chave):
    s = vbox("guestproperty", "get", nome, chave, aceitar_erro=True).strip()
    return s.split("Value: ", 1)[1].strip() if s.startswith("Value: ") else ""


def gerenciada(nome):
    return NOME.match(nome) is not None and existe(nome) and extradata(nome, "lab/gerenciada") == "1"


def exigir_gerenciada(nome):
    if not NOME.match(nome or ""):
        raise ErroAgente("nome de instância inválido")
    if nome in BASES:
        raise ErroAgente("a imagem-base nunca é operada pelo agente", 403)
    if not gerenciada(nome):
        raise ErroAgente("instância inexistente ou não gerenciada pelo projeto", 404)


def estado_instancia(nome):
    d = info(nome)
    return {
        "nome": nome,
        "uuid": d.get("UUID"),
        "estado": d.get("VMState"),  # running, poweroff, starting, stopping, aborted...
        "vcpu": int(d.get("cpus", 0) or 0),
        "ram_mb": int(d.get("memory", 0) or 0),
        "dono": extradata(nome, "lab/dono"),
        "operacao": extradata(nome, "lab/operacao"),
        "pronto": guestprop(nome, "/lab/pronto") == "1",
        "ip": guestprop(nome, "/VirtualBox/GuestInfo/Net/0/V4/IP"),
        "mac": d.get("macaddress1"),
    }


# --- métricas ----------------------------------------------------------------------------
def metricas(objeto, nomes):
    """VBoxManage metrics query -> {metrica: valor_texto}."""
    saida = vbox("metrics", "query", objeto, ",".join(nomes), aceitar_erro=True)
    res = {}
    for linha in saida.splitlines():
        p = linha.split(None, 2)
        if len(p) == 3 and p[1] in nomes:
            res[p[1]] = p[2].strip()
    return res


def _num(texto):
    m = re.search(r"([\d.]+)", texto or "")
    return float(m.group(1)) if m else None


def inventario():
    host = metricas("host", ["CPU/Load/User", "CPU/Load/Kernel", "RAM/Usage/Used", "RAM/Usage/Total"])
    props = vbox("list", "systemproperties")
    m = re.search(r"Default machine folder:\s+(.+)", props)
    pasta = m.group(1).strip() if m else os.path.expanduser("~")
    disco = shutil.disk_usage(pasta)
    ram_total = _num(host.get("RAM/Usage/Total"))
    ram_usada = _num(host.get("RAM/Usage/Used"))
    instancias = []
    for linha in vbox("list", "vms").splitlines():
        mm = re.match(r'^"(LAB-[a-z0-9-]+)"', linha)
        if mm and extradata(mm.group(1), "lab/gerenciada") == "1":
            e = estado_instancia(mm.group(1))
            if e["estado"] == "running":
                g = metricas(mm.group(1), ["CPU/Load/User", "RAM/Usage/Used"])
                e["cpu_uso_pct"] = _num(g.get("CPU/Load/User"))
                e["ram_uso_kb"] = _num(g.get("RAM/Usage/Used"))
            instancias.append(e)
    return {
        "instante": time.time(),
        "host": {
            "nucleos_logicos": os.cpu_count(),
            "cpu_uso_pct": round((_num(host.get("CPU/Load/User")) or 0) + (_num(host.get("CPU/Load/Kernel")) or 0), 1),
            "ram_total_mb": round(ram_total / 1024) if ram_total else None,
            "ram_usada_mb": round(ram_usada / 1024) if ram_usada else None,
            "disco_pasta": pasta,
            "disco_livre_gb": round(disco.free / 2**30, 1),
            "disco_total_gb": round(disco.total / 2**30, 1),
            "vbox_versao": vbox("--version").strip(),
            "vms_em_execucao": len(vbox("list", "runningvms").splitlines()),
        },
        "instancias": instancias,
    }


# --- operações ----------------------------------------------------------------------------
def criar(d):
    nome, dono, op, senha = d.get("nome", ""), d.get("dono", ""), d.get("operacao", ""), d.get("senha", "")
    base, vcpu, ram = d.get("base", ""), int(d.get("vcpu", 0)), int(d.get("ram_mb", 0))
    if not NOME.match(nome) or not USUARIO.match(dono) or not OPERACAO.match(op) or not SENHA.match(senha):
        raise ErroAgente("parâmetros inválidos")
    if base not in BASES:
        raise ErroAgente("imagem-base não permitida")
    if not (1 <= vcpu <= MAX_VCPU and 512 <= ram <= MAX_RAM):
        raise ErroAgente("perfil fora dos limites do host")
    with _trava_clone:
        if existe(nome):  # idempotência: repetir o pedido não cria outro clone
            if extradata(nome, "lab/operacao") == op:
                log.info("criar %s: já existia (mesma operação)", nome)
                return {"ja_existia": True, **estado_instancia(nome)}
            raise ErroAgente("nome já usado por outra operação", 409)
        log.info("clonando %s a partir de %s@%s", nome, base, BASES[base])
        vbox("clonevm", base, "--snapshot", BASES[base], "--options", "link", "--name", nome, "--register",
             timeout=300)
    try:
        vbox("modifyvm", nome, "--cpus", str(vcpu), "--memory", str(ram), "--macaddress1", "auto",
             "--nic1", "intnet", "--intnet1", REDE_LAB, "--nic2", "none", "--nic3", "none")
        for k, v in (("lab/gerenciada", "1"), ("lab/dono", dono), ("lab/operacao", op), ("lab/base", base)):
            vbox("setextradata", nome, k, v)
        vbox("guestproperty", "set", nome, "/lab/hostname", nome.lower())
        vbox("guestproperty", "set", nome, "/lab/usuario", dono)
        vbox("guestproperty", "set", nome, "/lab/senha", senha, "--flags", "TRANSRESET")
        vbox("guestproperty", "set", nome, "/lab/pronto", "0")
        vbox("metrics", "setup", "--period", "5", "--samples", "1", nome, aceitar_erro=True)
        vbox("startvm", nome, "--type", "headless", timeout=120)
    except ErroAgente:
        log.warning("falha após clonar %s; removendo clone parcial", nome)
        vbox("controlvm", nome, "poweroff", aceitar_erro=True)
        vbox("unregistervm", nome, "--delete", aceitar_erro=True, timeout=180)
        raise
    return estado_instancia(nome)


def iniciar(nome):
    exigir_gerenciada(nome)
    if info(nome).get("VMState") != "running":
        vbox("guestproperty", "set", nome, "/lab/pronto", "0")
        vbox("startvm", nome, "--type", "headless", timeout=120)
    return estado_instancia(nome)


def desligar(nome, forcar=False):
    exigir_gerenciada(nome)
    if info(nome).get("VMState") == "running":
        if forcar:
            vbox("controlvm", nome, "poweroff")
        else:
            vbox("controlvm", nome, "acpipowerbutton")  # pede ao convidado; confirmar depois
    return estado_instancia(nome)


def excluir(nome, dono):
    exigir_gerenciada(nome)
    if extradata(nome, "lab/dono") != dono:
        raise ErroAgente("dono não confere", 403)
    if info(nome).get("VMState") in ("running", "paused", "stuck"):
        vbox("controlvm", nome, "poweroff", aceitar_erro=True)
        time.sleep(2)
    vbox("unregistervm", nome, "--delete", timeout=180)
    return {"nome": nome, "excluida": True}


def listar():
    lista = []
    for linha in vbox("list", "vms").splitlines():
        m = re.match(r'^"(LAB-[a-z0-9-]+)"', linha)
        if m and extradata(m.group(1), "lab/gerenciada") == "1":
            lista.append(estado_instancia(m.group(1)))
    return lista


# --- HTTP ----------------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "AgenteVBox/" + VERSAO

    def log_message(self, fmt, *args):
        log.info("%s %s", self.client_address[0], fmt % args)

    def _json(self, status, obj):
        corpo = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _autorizado(self):
        if self.client_address[0] not in ORIGEM:
            return False
        recebido = self.headers.get("Authorization", "")
        return bool(TOKEN) and hmac.compare_digest(recebido, "Bearer " + TOKEN)

    def _corpo(self):
        n = int(self.headers.get("Content-Length", "0") or 0)
        if n > 4096:
            raise ErroAgente("corpo grande demais")
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            raise ErroAgente("JSON inválido")

    def _rota(self, metodo):
        if not self._autorizado():
            log.warning("recusado: %s %s", self.client_address[0], self.path)
            return self._json(403, {"erro": "negado"})
        partes = [p for p in self.path.split("?")[0].split("/") if p]
        try:
            if metodo == "GET" and partes == ["saude"]:
                return self._json(200, {"ok": True, "versao": VERSAO, "vbox": vbox("--version").strip()})
            if metodo == "GET" and partes == ["inventario"]:
                return self._json(200, inventario())
            if metodo == "GET" and partes == ["instancias"]:
                return self._json(200, {"instancias": listar()})
            if metodo == "GET" and len(partes) == 2 and partes[0] == "instancias":
                exigir_gerenciada(partes[1])
                return self._json(200, estado_instancia(partes[1]))
            if metodo == "POST" and partes == ["instancias"]:
                return self._json(201, criar(self._corpo()))
            if metodo == "POST" and len(partes) == 3 and partes[0] == "instancias":
                corpo = self._corpo()
                if partes[2] == "iniciar":
                    return self._json(200, iniciar(partes[1]))
                if partes[2] == "desligar":
                    return self._json(200, desligar(partes[1], bool(corpo.get("forcar"))))
            if metodo == "DELETE" and len(partes) == 2 and partes[0] == "instancias":
                dono = (self.headers.get("X-Lab-Dono") or "").strip()
                return self._json(200, excluir(partes[1], dono))
            return self._json(404, {"erro": "rota inexistente"})
        except ErroAgente as e:
            return self._json(e.status, {"erro": str(e)})
        except Exception:
            log.exception("erro inesperado")
            return self._json(500, {"erro": "erro interno do agente"})

    def do_GET(self):
        self._rota("GET")

    def do_POST(self):
        self._rota("POST")

    def do_DELETE(self):
        self._rota("DELETE")


def main():
    if len(TOKEN) < 32:
        raise SystemExit("Defina AGENTE_TOKEN com pelo menos 32 caracteres.")
    vbox("metrics", "setup", "--period", "5", "--samples", "1", "host", aceitar_erro=True)
    log.info("agente %s em %s:%s; origens %s; bases %s", VERSAO, BIND, PORTA, ORIGEM, BASES)
    ThreadingHTTPServer((BIND, PORTA), Handler).serve_forever()


if __name__ == "__main__":
    main()
