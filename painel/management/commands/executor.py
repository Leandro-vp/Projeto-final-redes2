"""F1.3 - Executor de tarefas (serviço systemd console-executor).

Destino: /opt/console/app/painel/management/commands/executor.py
Teste manual:  sudo -u console /opt/console/app/bin/manage executor --uma-vez
"""
import logging
import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from painel import executores, tarefas  # noqa: F401  (importar registra os handlers)

log = logging.getLogger("painel.executor")


class Command(BaseCommand):
    help = "Executa as tarefas solicitadas pelo console (fila no banco)."

    def add_arguments(self, parser):
        parser.add_argument("--uma-vez", action="store_true", help="processa a fila uma vez e sai")
        parser.add_argument("--intervalo", type=float, default=1.0)

    def handle(self, *args, uma_vez=False, intervalo=1.0, **kw):
        self.parar = False
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "parar", True))
        log.info("executor iniciado; tipos: %s", ", ".join(sorted(tarefas.EXECUTORES)))
        tarefas.reconciliar_interrompidas()
        ultimo_periodico = 0.0
        while not self.parar:
            close_old_connections()
            t = tarefas.pegar_proxima()
            if t is not None:
                log.info("executando %s %s (%s)", t.tipo, t.recurso, t.pk)
                tarefas.executar(t)
            agora = time.monotonic()
            if agora - ultimo_periodico >= 5:
                ultimo_periodico = agora
                for func in executores.PERIODICOS:
                    try:
                        func()
                    except Exception:
                        log.exception("tarefa periódica %s falhou", func.__name__)
            if uma_vez and t is None:
                break
            if t is None:
                time.sleep(intervalo)
        log.info("executor encerrado")
