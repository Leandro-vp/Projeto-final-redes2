"""F1.2 - Perfis e autorização no BACKEND (SUBSTITUI painel/permissoes.py da Parte 1).

Destino: /opt/console/app/painel/permissoes.py
Mudanças em relação à Parte 1:
  - toda recusa (401/403) vira evento de auditoria;
  - o contexto dos templates ganha as permissões novas (serviços, DNS, DHCP, lab, MQ).
Esconder um botão não protege nada: cada view continua chamando exige().
"""
from functools import wraps

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode

PAPEIS = ("administrador", "operador", "leitor")


def papel(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return "administrador"
    nomes = set(user.groups.values_list("name", flat=True))
    return next((p for p in PAPEIS if p in nomes), None)


def contas_permitidas(user):
    """Chaves das contas de e-mail que o usuário pode abrir (administrador: todas)."""
    if papel(user) == "administrador":
        return list(settings.CONTAS_EMAIL)
    concedidas = user.contas_email.values_list("conta", flat=True)
    return [c for c in concedidas if c in settings.CONTAS_EMAIL]


def contexto(request):
    """Variáveis disponíveis em todos os templates (apenas para exibição)."""
    u = getattr(request, "user", None)
    if u is None or not u.is_authenticated:
        return {"servidor": settings.SERVIDOR}
    p = u.has_perm
    return {
        "servidor": settings.SERVIDOR,
        "papel": papel(u),
        "pode": {
            "arquivo": p("painel.enviar_arquivo"),
            "email": p("painel.enviar_email"),
            "hostname": p("painel.alterar_hostname"),
            "operar": p("painel.operar_servicos"),
            "config": p("painel.alterar_config"),
            "auditoria_global": p("painel.ver_auditoria_global"),
            "dns": p("painel.alterar_dns"),
            "dhcp": p("painel.alterar_dhcp"),
            "lab": p("painel.usar_laboratorio"),
            "lab_admin": p("painel.administrar_laboratorio"),
            "mq": p("painel.operar_mq"),
            "mq_admin": p("painel.administrar_mq"),
        },
    }


def _api(request):
    return request.path.startswith("/api/")


def _auditar_recusa(request, motivo, permissao):
    from . import auditoria

    auditoria.registrar(
        "acesso.recusado",
        request.path[:120],
        "recusado",
        request=request,
        detalhe=f"{motivo}; permissão exigida: {permissao or 'perfil'}; método {request.method}",
    )


def exige(permissao=None):
    """Exige sessão válida, um perfil e (opcionalmente) a permissão da operação."""

    def decorador(view):
        @wraps(view)
        def interno(request, *args, **kwargs):
            u = request.user
            if not u.is_authenticated:
                if _api(request):
                    return JsonResponse(
                        {"erro": "sessao_expirada", "mensagem": "Sessão expirada. Entre novamente."},
                        status=401,
                    )
                params = {"next": request.get_full_path()}
                if request.COOKIES.get(settings.SESSION_COOKIE_NAME):
                    params["expirada"] = "1"  # havia cookie de sessão, mas não vale mais
                return redirect(f"{reverse('login')}?{urlencode(params)}")
            if papel(u) is None or (permissao and not u.has_perm(permissao)):
                _auditar_recusa(request, "sem perfil" if papel(u) is None else "sem permissão", permissao)
                if _api(request):
                    return JsonResponse(
                        {"erro": "negado", "mensagem": "Seu perfil não permite esta operação."}, status=403
                    )
                return render(request, "painel/403.html", status=403)
            return view(request, *args, **kwargs)

        return interno

    return decorador
