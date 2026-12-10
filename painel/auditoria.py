"""F1.2 - Auditoria persistente: registro de eventos e sinais de login/logout.

Destino: /opt/console/app/painel/auditoria.py
É ligado em painel/apps.py (ready). Nunca grava senha, token, chave ou corpo de mensagem.
"""
import logging
import re

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db import connection
from django.db.models.signals import post_migrate

log = logging.getLogger("painel.auditoria")

CHAVES_PROIBIDAS = re.compile(r"(?i)(senha|password|pass|token|secret|chave|key|corpo|body)")


def _sanitizar(valor):
    """Remove campos sensíveis de dicionários (recursivo) e corta textos longos."""
    if isinstance(valor, dict):
        return {
            k: ("***" if CHAVES_PROIBIDAS.search(str(k)) else _sanitizar(v)) for k, v in valor.items()
        }
    if isinstance(valor, (list, tuple)):
        return [_sanitizar(v) for v in valor[:50]]
    if isinstance(valor, str):
        return valor[:300]
    return valor


def _ip(request):
    if request is None:
        return None
    return request.META.get("REMOTE_ADDR")


def _perfil(usuario):
    from .permissoes import papel

    try:
        return papel(usuario) or ""
    except Exception:  # usuário anônimo ou sem grupos
        return ""


def registrar(
    acao,
    recurso,
    resultado,
    usuario=None,
    request=None,
    correlacao="",
    diferenca=None,
    detalhe="",
):
    """Grava um EventoAuditoria. Falha de auditoria vira log, mas não derruba a operação."""
    from .models import EventoAuditoria

    if usuario is None and request is not None:
        usuario = getattr(request, "user", None)
    nome = ""
    perfil = ""
    if usuario is not None and getattr(usuario, "is_authenticated", False):
        nome, perfil = usuario.username, _perfil(usuario)
    elif isinstance(usuario, str):
        nome = usuario
    try:
        EventoAuditoria.objects.create(
            usuario=nome[:150],
            perfil=perfil,
            recurso=str(recurso)[:120],
            acao=str(acao)[:60],
            resultado=str(resultado)[:20],
            correlacao=str(correlacao)[:64],
            diferenca=_sanitizar(diferenca or {}),
            ip_origem=_ip(request),
            detalhe=str(detalhe)[:300],
        )
    except Exception:
        log.exception("falha ao gravar auditoria (%s %s)", acao, recurso)


# --- sinais de autenticação ------------------------------------------------------
def _ao_entrar(sender, request, user, **kwargs):
    import time

    request.session["inicio_sessao"] = time.time()
    request.session["ultima_atividade"] = time.time()
    registrar("login", "sessao", "sucesso", usuario=user, request=request)


def _ao_sair(sender, request, user, **kwargs):
    if user is not None:
        registrar("logout", "sessao", "sucesso", usuario=user, request=request)


def _login_falhou(sender, credentials, request=None, **kwargs):
    nome = (credentials or {}).get("username", "")[:150]
    registrar("login", "sessao", "falha", usuario=nome, request=request, detalhe="credenciais inválidas")


# --- usuários criados/alterados (Django admin ou comandos) --------------------------
def _usuario_salvo(sender, instance, created, **kwargs):
    registrar(
        "usuario.criar" if created else "usuario.alterar",
        f"usuario:{instance.username}",
        "sucesso",
        usuario="(admin/sistema)",
        diferenca={"ativo": instance.is_active, "superusuario": instance.is_superuser},
    )


# --- triggers que tornam a tabela de auditoria somente-inserção no SQLite ------------
TRIGGERS = [
    """CREATE TRIGGER IF NOT EXISTS auditoria_sem_update BEFORE UPDATE ON painel_eventoauditoria
       BEGIN SELECT RAISE(ABORT, 'auditoria imutavel'); END;""",
    """CREATE TRIGGER IF NOT EXISTS auditoria_sem_delete BEFORE DELETE ON painel_eventoauditoria
       BEGIN SELECT RAISE(ABORT, 'auditoria imutavel'); END;""",
]


def _criar_triggers(sender, **kwargs):
    if connection.vendor != "sqlite":
        return
    tabelas = connection.introspection.table_names()
    if "painel_eventoauditoria" not in tabelas:
        return
    with connection.cursor() as c:
        for sql in TRIGGERS:
            c.execute(sql)


def conectar_sinais():
    from django.contrib.auth import get_user_model
    from django.db.models.signals import post_save

    user_logged_in.connect(_ao_entrar, dispatch_uid="aud_login")
    user_logged_out.connect(_ao_sair, dispatch_uid="aud_logout")
    user_login_failed.connect(_login_falhou, dispatch_uid="aud_login_falhou")
    post_save.connect(_usuario_salvo, sender=get_user_model(), dispatch_uid="aud_usuario")
    post_migrate.connect(_criar_triggers, dispatch_uid="aud_triggers")
