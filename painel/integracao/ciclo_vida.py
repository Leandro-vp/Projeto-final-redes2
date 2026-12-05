"""F1.4/F1.5 - Ciclo de vida dos serviços e configurações básicas (handlers do executor).

Destino: /opt/console/app/painel/integracao/ciclo_vida.py
Tarefas:
  servico.start | servico.stop | servico.restart   -> wrapper console-servico
  config.definir | config.restaurar                 -> wrapper console-config
Sucesso só depois de reconsultar o estado (systemctl show) ou ler o valor de volta.
"""
import time

from django.conf import settings

from ..tarefas import executor
from . import remoto, servicos
from .erros import ErroConsole

ACOES = {"start": "iniciar", "stop": "parar", "restart": "reiniciar"}


def unidade_de(chave):
    if chave not in settings.SERVICOS_OPERAVEIS:
        raise ErroConsole("Serviço não permitido.", "servico_invalido")
    return settings.SERVICOS_OPERAVEIS[chave][1]


def estado(chave):
    return servicos.estado_servico([unidade_de(chave) + ".service"])


def _ciclo(t, acao):
    chave = t.recurso
    unidade = unidade_de(chave)
    antes = estado(chave)
    r = remoto.exigir_ok(remoto.executar("servico", acao, unidade, timeout=60), "O servidor recusou a ação")
    saida = remoto.chave_valor(r["saida"])
    if unidade == "ssh" and acao == "stop":
        # a conexão SSH do próprio painel pode cair; a recuperação armada religa sozinha
        return {
            "antes": antes,
            "depois": "parado (recuperação armada)",
            "recuperacao_em_s": int(saida.get("recuperacao_em_s", settings.SSH_RECUPERACAO_S)),
        }
    esperado = "inativo" if acao == "stop" else "ativo"
    depois = estado(chave)
    for _ in range(5):  # reconsulta até 5 s
        if depois["estado"] == esperado:
            break
        time.sleep(1)
        depois = estado(chave)
    if depois["estado"] != esperado:
        raise ErroConsole(
            f"A ação foi enviada, mas o estado lido depois é '{depois['estado']}' (esperado: {esperado}).",
            "estado_divergente",
        )
    return {"antes": antes, "depois": depois}


@executor("servico.start")
def iniciar(t):
    return _ciclo(t, "start")


@executor("servico.stop")
def parar(t):
    return _ciclo(t, "stop")


@executor("servico.restart")
def reiniciar(t):
    return _ciclo(t, "restart")


# --- configurações básicas ------------------------------------------------------------
def validar_config(servico, valor):
    if servico not in settings.CONFIGS_BASICAS:
        raise ErroConsole("Configuração não permitida para este serviço.", "config_invalida")
    _, minimo, maximo, _ = settings.CONFIGS_BASICAS[servico]
    try:
        v = int(str(valor).strip())
    except ValueError:
        raise ErroConsole("Informe um número inteiro.", "config_valor")
    if not minimo <= v <= maximo:
        raise ErroConsole(f"Valor fora da faixa permitida ({minimo} a {maximo}).", "config_valor")
    return v


def ler_config(servico):
    if servico not in settings.CONFIGS_BASICAS:
        raise ErroConsole("Configuração não permitida para este serviço.", "config_invalida")
    r = remoto.exigir_ok(remoto.executar("config-ler", servico), "Não foi possível ler a configuração")
    return remoto.chave_valor(r["saida"])


@executor("config.definir")
def definir_config(t):
    servico = t.recurso.split(":", 1)[1]
    valor = validar_config(servico, t.parametros.get("valor"))
    r = remoto.executar("config-definir", servico, str(valor), timeout=60)
    if r["status"] == 4:
        raise ErroConsole("Validação recusou a alteração; a versão anterior foi preservada.", "config_recusada")
    remoto.exigir_ok(r, "O servidor recusou a configuração")
    saida = remoto.chave_valor(r["saida"])
    if str(saida.get("valor")) != str(valor):
        raise ErroConsole(f"O valor lido de volta ({saida.get('valor')}) não confere.", "config_divergente")
    return {"anterior": saida.get("anterior_valor"), "atual": saida.get("valor")}


@executor("config.restaurar")
def restaurar_config(t):
    servico = t.recurso.split(":", 1)[1]
    r = remoto.exigir_ok(remoto.executar("config-restaurar", servico, timeout=60), "Falha ao restaurar")
    return {"atual": remoto.chave_valor(r["saida"]).get("valor")}
