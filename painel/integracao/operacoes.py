"""F1.2 - Operações da sessão (SUBSTITUI painel/integracao/operacoes.py da Parte 1).

Destino: /opt/console/app/painel/integracao/operacoes.py
Continua guardando a lista "operações recentes" em memória (para as telas da Parte 1),
mas agora TODA operação também vira evento de auditoria persistente, com o mesmo
identificador de correlação no início e no fim.
"""
import collections
import itertools
import logging
import threading
import time
import uuid
from contextlib import contextmanager

from .erros import ErroConsole

log = logging.getLogger("painel.operacoes")
_trava = threading.Lock()
_ops = collections.deque(maxlen=300)
_ids = itertools.count(1)


class Operacao:
    def __init__(self, usuario, tipo, descricao):
        self.id = next(_ids)
        self.correlacao = uuid.uuid4().hex
        self.usuario, self.tipo, self.descricao = usuario, tipo, descricao
        self.estado, self.detalhe = "em_andamento", ""
        self.progresso = None  # 0-100 quando disponível
        self.inicio, self.fim = time.time(), None

    def atualizar(self, progresso=None, detalhe=None):
        if progresso is not None:
            self.progresso = round(progresso)
        if detalhe is not None:
            self.detalhe = detalhe

    def finalizar(self, estado, detalhe=""):
        self.estado, self.fim = estado, time.time()
        if detalhe:
            self.detalhe = detalhe

    def como_dict(self):
        return {
            "id": self.id,
            "tipo": self.tipo,
            "descricao": self.descricao,
            "estado": self.estado,
            "detalhe": self.detalhe,
            "progresso": self.progresso,
            "inicio": self.inicio,
            "fim": self.fim,
        }


def _auditar(op, resultado):
    from .. import auditoria

    auditoria.registrar(
        op.tipo,
        op.descricao[:120],
        resultado,
        usuario=op.usuario,
        correlacao=op.correlacao,
        detalhe=(op.detalhe or "")[:300],
    )


@contextmanager
def registrar(usuario, tipo, descricao):
    """with registrar(user, 'ftp.upload', 'relatorio.pdf') as op: ..."""
    op = Operacao(usuario, tipo, descricao)
    with _trava:
        _ops.appendleft(op)
    _auditar(op, "solicitada")
    try:
        yield op
    except ErroConsole as e:
        op.finalizar("falha", e.mensagem)
        _auditar(op, "falha")
        raise
    except Exception:
        log.exception("erro inesperado em %s", tipo)
        op.finalizar("falha", "erro interno (consulte o log do serviço)")
        _auditar(op, "falha")
        raise
    else:
        if op.estado == "em_andamento":
            op.finalizar("concluida")
        _auditar(op, "sucesso" if op.estado == "concluida" else op.estado)


def recentes(usuario, limite=15):
    with _trava:
        return [o.como_dict() for o in _ops if o.usuario == usuario][:limite]
