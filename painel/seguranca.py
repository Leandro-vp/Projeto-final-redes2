"""F1.6 - Sessão (inatividade e expiração absoluta), limite de login e contexto do menu.

Destino: /opt/console/app/painel/seguranca.py
Ligado pelo settings_acrescentar.py (MIDDLEWARE e context_processors) e por
views_nucleo.Entrar (formulário de login com limite de tentativas).
"""
import importlib.util
import time
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.forms import AuthenticationForm
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils import timezone

from . import auditoria


# Consultas iniciadas pelo usuário que viram auditoria (o polling automático fica de fora)
CONSULTAS_AUDITADAS = (
    "/api/logs/",
    "/api/email/mensagens/",
    "/api/email/mensagem/",
    "/api/auditoria/",
    "/api/arquivos/",
    "/api/dhcp/concessoes/",
    "/api/dns/consultar/",
    "/api/mq/espiar/",
)


class SessaoMiddleware:
    """Encerra a sessão após inatividade ou após o prazo absoluto.

    Só contam como ATIVIDADE: navegação de páginas e requisições POST.
    O polling (GET /api/...) não renova o prazo de inatividade.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated:
            agora = time.time()
            s = request.session
            inicio = s.get("inicio_sessao", agora)
            ultima = s.get("ultima_atividade", agora)
            motivo = None
            if agora - inicio > settings.SESSAO_ABSOLUTA_S:
                motivo = "expiração absoluta"
            elif agora - ultima > settings.SESSAO_INATIVIDADE_S:
                motivo = "inatividade"
            if motivo:
                auditoria.registrar("sessao.expirada", "sessao", "sucesso", request=request, detalhe=motivo)
                logout(request)  # invalida a sessão no servidor
                if request.path.startswith("/api/"):
                    return JsonResponse(
                        {"erro": "sessao_expirada", "mensagem": "Sessão expirada. Entre novamente."},
                        status=401,
                    )
                return redirect(f"/login/?expirada=1&next={request.path}")
            s.setdefault("inicio_sessao", agora)
            if request.method == "POST" or not request.path.startswith("/api/"):
                s["ultima_atividade"] = agora
        resposta = self.get_response(request)
        if request.method == "GET" and request.path.startswith(CONSULTAS_AUDITADAS):
            auditoria.registrar(
                "consulta",
                request.get_full_path()[:120],
                "sucesso" if resposta.status_code < 400 else "falha",
                request=request,
                detalhe=f"HTTP {resposta.status_code}",
            )
        return resposta


class FormLogin(AuthenticationForm):
    """Bloqueia o usuário/IP após N falhas na janela (contadas na própria auditoria)."""

    def clean(self):
        from .models import EventoAuditoria

        nome = (self.data.get("username") or "")[:150]
        ip = self.request.META.get("REMOTE_ADDR") if self.request else None
        desde = timezone.now() - timedelta(seconds=settings.LOGIN_JANELA_S)
        falhas = EventoAuditoria.objects.filter(
            acao="login", resultado="falha", instante__gte=desde, usuario=nome
        ).count()
        falhas_ip = (
            EventoAuditoria.objects.filter(
                acao="login", resultado="falha", instante__gte=desde, ip_origem=ip
            ).count()
            if ip
            else 0
        )
        if falhas >= settings.LOGIN_MAX_FALHAS or falhas_ip >= settings.LOGIN_MAX_FALHAS * 3:
            auditoria.registrar(
                "login", "sessao", "recusado", usuario=nome, request=self.request, detalhe="bloqueio temporário"
            )
            raise forms.ValidationError(
                "Muitas tentativas sem sucesso. Aguarde alguns minutos e tente novamente.",
                code="bloqueado",
            )
        return super().clean()


MODULOS_OPCIONAIS = {
    "dns": "painel.views_dns",
    "dhcp": "painel.views_dhcp",
    "lab": "painel.views_lab",
    "mq": "painel.views_mq",
}


def contexto_final(request):
    """Quais módulos já foram instalados (o menu só mostra o que existe)."""
    return {
        "modulos": {k: importlib.util.find_spec(m) is not None for k, m in MODULOS_OPCIONAIS.items()}
    }
