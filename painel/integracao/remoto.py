"""F1.4 - Camada remota genérica: chama UMA operação do console-gateway por SSH.

Destino: /opt/console/app/painel/integracao/remoto.py
Usa a mesma conta técnica, chave e known_hosts da Parte 1 (settings.SSH).
Diferenças em relação a ssh.executar(): aceita mais operações, argumentos já
validados e um conteúdo enviado pelo stdin (zona DNS, JSON do Kea).
"""
import logging
import re
import socket

import paramiko
from django.conf import settings

from .erros import ErroConsole

log = logging.getLogger("painel.remoto")

# operação -> quantidade de argumentos aceitos (o gateway confere de novo)
OPERACOES = {
    "servico": 2,  # servico ACAO UNIDADE
    "config-ler": 1,  # config-ler SERVICO
    "config-definir": 2,  # config-definir SERVICO VALOR
    "config-restaurar": 1,  # config-restaurar SERVICO
    "dns-aplicar": 1,  # dns-aplicar ZONA   (+ stdin)
    "dhcp-aplicar": 0,  # dhcp-aplicar       (+ stdin)
    "dhcp-concessoes": 0,
    "dhcp-estado": 0,
}
ARG_SEGURO = re.compile(r"^[A-Za-z0-9._@:-]{1,64}$")


def executar(operacao, *args, entrada=None, timeout=30):
    """Executa e devolve {'saida', 'erro', 'status'}. Levanta ErroConsole em falha de comunicação.

    Timeout DEPOIS de enviar o comando levanta TimeoutRemoto (resultado desconhecido).
    """
    from ..tarefas import TimeoutRemoto

    if operacao not in OPERACOES or len(args) != OPERACOES[operacao]:
        raise ErroConsole("Operação remota não permitida.", "remoto_operacao")
    for a in args:
        if not ARG_SEGURO.match(str(a)):
            raise ErroConsole("Argumento inválido para a operação remota.", "remoto_argumento")
    comando = " ".join([operacao, *map(str, args)])
    cfg, cliente = settings.SSH, paramiko.SSHClient()
    enviado = False
    try:
        cliente.load_host_keys(cfg["known_hosts"])
        cliente.set_missing_host_key_policy(paramiko.RejectPolicy())
        cliente.connect(
            cfg["host"],
            port=cfg["porta"],
            username=cfg["usuario"],
            key_filename=cfg["chave"],
            look_for_keys=False,
            allow_agent=False,
            timeout=cfg["timeout"],
            banner_timeout=cfg["timeout"],
            auth_timeout=cfg["timeout"],
        )
        stdin, out, err = cliente.exec_command(comando, timeout=timeout)
        enviado = True
        if entrada is not None:
            stdin.write(entrada.encode("utf-8") if isinstance(entrada, str) else entrada)
        stdin.channel.shutdown_write()
        saida = out.read(1024 * 1024).decode("utf-8", "replace")
        erro = err.read(65536).decode("utf-8", "replace")
        status = out.channel.recv_exit_status()
    except (socket.timeout, TimeoutError) as e:
        if enviado:
            raise TimeoutRemoto() from e
        raise ErroConsole("Tempo esgotado ao conectar por SSH.", "ssh_indisponivel") from e
    except paramiko.BadHostKeyException as e:
        raise ErroConsole("A identidade do servidor SSH não confere (known_hosts).", "ssh_hostkey") from e
    except paramiko.AuthenticationException as e:
        raise ErroConsole("O servidor SSH recusou a conta técnica.", "ssh_auth") from e
    except (paramiko.SSHException, OSError) as e:
        if enviado:
            raise TimeoutRemoto("Conexão perdida após enviar o comando; resultado desconhecido.") from e
        log.warning("falha SSH: %s", e.__class__.__name__)
        raise ErroConsole("Sem comunicação SSH com o servidor.", "ssh_indisponivel") from e
    finally:
        cliente.close()
    return {"saida": saida, "erro": erro.strip()[:2000], "status": status}


def exigir_ok(r, mensagem):
    """Converte status != 0 em ErroConsole com a mensagem do wrapper (sem dados sensíveis)."""
    if r["status"] != 0:
        raise ErroConsole(f"{mensagem} (código {r['status']}): {r['erro'][:300]}", "remoto_comando")
    return r


def chave_valor(texto):
    return dict(linha.split("=", 1) for linha in texto.splitlines() if "=" in linha)
