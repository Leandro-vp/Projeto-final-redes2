"""F1.3 - Fila de tarefas no banco: solicitar, executar, finalizar e reconciliar.

Destino: /opt/console/app/painel/tarefas.py

Fluxo (seção 6 do enunciado):
 1. a view valida e chama solicitar() -> a tarefa é gravada ANTES da execução;
 2. o executor (manage.py executor) pega a tarefa, marca em_execucao e chama o handler;
 3. o handler executa e RECONSULTA o serviço; só então a tarefa fica concluida;
 4. timeout remoto -> desconhecido (reconciliar antes de repetir).
"""
import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from . import auditoria
from .integracao.erros import ErroConsole

log = logging.getLogger("painel.tarefas")

EXECUTORES = {}  # tipo -> função(tarefa) -> dict | ADIADA
RECONCILIADORES = {}  # prefixo do tipo -> função(tarefa)
ADIADA = object()  # o handler devolve isto quando a conclusão vem depois (ex.: VM iniciando)


class TimeoutRemoto(ErroConsole):
    """A execução remota pode ter ocorrido, mas não houve confirmação."""

    def __init__(self, mensagem="Tempo esgotado sem confirmação do servidor."):
        super().__init__(mensagem, "remoto_timeout")


def executor(tipo):
    def registrar(func):
        EXECUTORES[tipo] = func
        return func

    return registrar


def reconciliador(prefixo):
    def registrar(func):
        RECONCILIADORES[prefixo] = func
        return func

    return registrar


def solicitar(request, tipo, recurso, parametros=None, chave=None, exclusiva=True):
    """Cria a tarefa (estado solicitada). Recusa operação concorrente no mesmo recurso.

    chave: chave de idempotência enviada pelo formulário; repetir o clique devolve a MESMA tarefa.
    """
    from .models import Tarefa

    if tipo not in EXECUTORES:
        raise ErroConsole("Tipo de tarefa desconhecido.", "tarefa_tipo")
    chave = (chave or "").strip()[:64] or None
    with transaction.atomic():
        if chave:
            existente = Tarefa.objects.filter(chave_idempotencia=chave).first()
            if existente:
                return existente, False
        if exclusiva and Tarefa.objects.filter(recurso=recurso, estado__in=Tarefa.ATIVOS).exists():
            raise ErroConsole(
                f"Já existe uma operação em andamento para {recurso}. Aguarde a conclusão.", "conflito"
            )
        try:
            t = Tarefa.objects.create(
                tipo=tipo,
                servidor=settings.SERVIDOR["nome"],
                recurso=recurso,
                parametros=parametros or {},
                chave_idempotencia=chave,
                usuario=request.user,
            )
        except IntegrityError:
            return Tarefa.objects.get(chave_idempotencia=chave), False
    auditoria.registrar(
        tipo, recurso, "solicitada", request=request, correlacao=t.id.hex, diferenca=parametros or {}
    )
    return t, True


def finalizar(t, estado, resultado=None, erro=""):
    agora = timezone.now()
    t.estado = estado
    t.concluida_em = agora
    if t.iniciada_em:
        t.duracao_ms = int((agora - t.iniciada_em).total_seconds() * 1000)
    if resultado is not None:
        t.resultado = resultado
    t.erro = (erro or "")[:2000]
    t.save(update_fields=["estado", "concluida_em", "duracao_ms", "resultado", "erro"])
    mapa = {"concluida": "sucesso", "falha": "falha", "desconhecido": "desconhecido"}
    auditoria.registrar(
        t.tipo,
        t.recurso,
        mapa.get(estado, estado),
        usuario=t.usuario,
        correlacao=t.id.hex,
        detalhe=(erro or str(resultado or ""))[:300],
    )


def pegar_proxima():
    """Pega a tarefa solicitada mais antiga e marca em_execucao (atômico)."""
    from .models import Tarefa

    with transaction.atomic():
        t = Tarefa.objects.filter(estado="solicitada").order_by("criada_em").first()
        if t is None:
            return None
        atualizadas = Tarefa.objects.filter(pk=t.pk, estado="solicitada").update(
            estado="em_execucao", iniciada_em=timezone.now()
        )
    if not atualizadas:
        return None
    t.refresh_from_db()
    return t


def executar(t):
    func = EXECUTORES.get(t.tipo)
    if func is None:
        finalizar(t, "falha", erro="Tipo de tarefa sem executor.")
        return
    try:
        resultado = func(t)
    except TimeoutRemoto as e:
        finalizar(t, "desconhecido", erro=e.mensagem + " Reconciliar antes de repetir.")
    except ErroConsole as e:
        finalizar(t, "falha", erro=e.mensagem)
    except Exception:
        log.exception("erro inesperado na tarefa %s", t.pk)
        finalizar(t, "falha", erro="Erro interno no executor (consulte journalctl -u console-executor).")
    else:
        if resultado is not ADIADA:
            finalizar(t, "concluida", resultado=resultado or {})


def reconciliar_interrompidas():
    """Na partida do executor: o que ficou em_execucao vira desconhecido e é reconciliado."""
    from .models import Tarefa

    for t in Tarefa.objects.filter(estado="em_execucao"):
        prefixo = t.tipo.split(".")[0]
        rec = RECONCILIADORES.get(prefixo)
        if rec:
            try:
                rec(t)
                continue
            except Exception:
                log.exception("reconciliação falhou para %s", t.pk)
        finalizar(t, "desconhecido", erro="Executor reiniciado durante a execução; conferir o serviço.")
