"""F1.8 - Views da fundação: login seguro, tarefas, auditoria, ciclo de vida e configurações.

Destino: /opt/console/app/painel/views_nucleo.py
Rotas registradas em painel/urls_final.py.
"""
from django.conf import settings
from django.contrib.auth import views as auth_views
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_POST

from . import executores  # noqa: F401  (registra os tipos de tarefa no processo web)
from . import tarefas
from .integracao import ciclo_vida
from .integracao.erros import ErroConsole
from .models import EventoAuditoria, Tarefa
from .permissoes import exige, papel
from .seguranca import FormLogin


def erro_json(e, status=None):
    if status is None:
        status = 409 if e.codigo == "conflito" else 502 if e.codigo.startswith(("ssh_", "remoto_")) else 400
    return JsonResponse({"erro": e.codigo, "mensagem": e.mensagem}, status=status)


def tarefa_json(t, criada=True):
    d = t.como_dict()
    d["nova"] = criada
    return JsonResponse(d, status=202 if criada else 200)


class EntrarSeguro(auth_views.LoginView):
    template_name = "painel/login.html"
    redirect_authenticated_user = True
    authentication_form = FormLogin


# --- Tarefas ---------------------------------------------------------------------------
@exige()
def pagina_tarefas(request):
    return render(request, "painel/tarefas.html", {"pagina": "tarefas"})


def _tarefas_visiveis(request):
    qs = Tarefa.objects.select_related("usuario")
    if not request.user.has_perm("painel.ver_auditoria_global"):
        qs = qs.filter(usuario=request.user)
    return qs


@exige()
@require_GET
def api_tarefas(request):
    qs = _tarefas_visiveis(request)
    if request.GET.get("tipo"):
        qs = qs.filter(tipo__startswith=request.GET["tipo"][:40])
    return JsonResponse({"tarefas": [t.como_dict() for t in qs[:50]]})


@exige()
@require_GET
def api_tarefa(request, id):
    t = _tarefas_visiveis(request).filter(pk=id).first()
    if t is None:
        return JsonResponse({"erro": "nao_encontrada", "mensagem": "Tarefa não encontrada."}, status=404)
    return JsonResponse(t.como_dict())


# --- Auditoria ---------------------------------------------------------------------------
@exige()
def pagina_auditoria(request):
    if papel(request.user) == "leitor":
        return render(request, "painel/403.html", status=403)
    return render(request, "painel/auditoria.html", {"pagina": "auditoria"})


@exige()
@require_GET
def api_auditoria(request):
    if papel(request.user) == "leitor":
        return JsonResponse({"erro": "negado", "mensagem": "O perfil leitor não consulta auditoria."}, status=403)
    qs = EventoAuditoria.objects.all()
    if not request.user.has_perm("painel.ver_auditoria_global"):
        qs = qs.filter(usuario=request.user.username)  # operador: só as próprias ações
    g = request.GET
    if g.get("usuario"):
        qs = qs.filter(usuario__icontains=g["usuario"][:150])
    if g.get("acao"):
        qs = qs.filter(acao__icontains=g["acao"][:60])
    if g.get("recurso"):
        qs = qs.filter(recurso__icontains=g["recurso"][:120])
    if g.get("resultado"):
        qs = qs.filter(resultado=g["resultado"][:20])
    if g.get("correlacao"):
        qs = qs.filter(correlacao=g["correlacao"][:64])
    if parse_date(g.get("desde", "") or ""):
        qs = qs.filter(instante__date__gte=parse_date(g["desde"]))
    if parse_date(g.get("ate", "") or ""):
        qs = qs.filter(instante__date__lte=parse_date(g["ate"]))
    pagina = Paginator(qs, 25).get_page(g.get("pagina", 1))
    return JsonResponse(
        {
            "eventos": [e.como_dict() for e in pagina],
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "total": pagina.paginator.count,
            "escopo": "global" if request.user.has_perm("painel.ver_auditoria_global") else "proprias",
        }
    )


# --- Operar serviços (ciclo de vida) e configurações ------------------------------------
@exige()
def pagina_operar(request):
    lista = [
        {"chave": k, "rotulo": v[0], "unidade": v[1]} for k, v in settings.SERVICOS_OPERAVEIS.items()
    ]
    configs = [
        {"servico": k, "rotulo": v[0], "min": v[1], "max": v[2], "unidade": v[3]}
        for k, v in settings.CONFIGS_BASICAS.items()
    ]
    return render(
        request,
        "painel/operar.html",
        {"pagina": "operar", "servicos_operaveis": lista, "configs": configs,
         "recuperacao_s": settings.SSH_RECUPERACAO_S},
    )


@exige()
@require_GET
def api_operar_estados(request):
    estados = []
    for chave, (rotulo, unidade) in settings.SERVICOS_OPERAVEIS.items():
        e = ciclo_vida.estado(chave)
        ativa = Tarefa.objects.filter(recurso=chave, estado__in=Tarefa.ATIVOS).first()
        estados.append({"chave": chave, "rotulo": rotulo, **e,
                        "tarefa_ativa": str(ativa.pk) if ativa else None})
    return JsonResponse({"servicos": estados})


@exige("painel.operar_servicos")
@require_POST
def api_operar_acao(request):
    chave, acao = request.POST.get("servico", ""), request.POST.get("acao", "")
    if chave not in settings.SERVICOS_OPERAVEIS or acao not in ciclo_vida.ACOES:
        return JsonResponse({"erro": "invalido", "mensagem": "Serviço ou ação inválidos."}, status=400)
    try:
        t, criada = tarefas.solicitar(
            request, f"servico.{acao}", chave, {"acao": acao}, chave=request.POST.get("chave_idempotencia")
        )
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige()
@require_GET
def api_config_ler(request, servico):
    try:
        return JsonResponse({"servico": servico, **ciclo_vida.ler_config(servico)})
    except ErroConsole as e:
        return erro_json(e)


@exige("painel.alterar_config")
@require_POST
def api_config_definir(request, servico):
    try:
        valor = ciclo_vida.validar_config(servico, request.POST.get("valor"))
        t, criada = tarefas.solicitar(
            request, "config.definir", f"config:{servico}", {"valor": valor},
            chave=request.POST.get("chave_idempotencia"),
        )
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.alterar_config")
@require_POST
def api_config_restaurar(request, servico):
    if servico not in settings.CONFIGS_BASICAS:
        return JsonResponse({"erro": "invalido", "mensagem": "Serviço inválido."}, status=400)
    try:
        t, criada = tarefas.solicitar(
            request, "config.restaurar", f"config:{servico}", {},
            chave=request.POST.get("chave_idempotencia"),
        )
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


rotas_prioritarias = [path("login/", EntrarSeguro.as_view(), name="login")]

urlpatterns = [
    path("tarefas/", pagina_tarefas, name="tarefas"),
    path("auditoria/", pagina_auditoria, name="auditoria"),
    path("servicos/operar/", pagina_operar, name="operar"),
    path("api/tarefas/", api_tarefas),
    path("api/tarefas/<uuid:id>/", api_tarefa),
    path("api/auditoria/", api_auditoria),
    path("api/operar/estados/", api_operar_estados),
    path("api/operar/acao/", api_operar_acao),
    path("api/config/<str:servico>/", api_config_ler),
    path("api/config/<str:servico>/definir/", api_config_definir),
    path("api/config/<str:servico>/restaurar/", api_config_restaurar),
]
