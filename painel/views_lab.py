"""F4.5 - Módulo Laboratórios Virtuais do console: páginas e API.

Destino: /opt/console/app/painel/views_lab.py
Autorização por PROPRIETÁRIO: cada usuário só vê e opera as próprias instâncias;
administrar_laboratorio vê todas, exclui e reconcilia.
"""
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from . import auditoria, executores  # noqa: F401
from . import tarefas
from .integracao import laboratorio as lab
from .integracao.erros import ErroConsole
from .models import ImagemLab, InstanciaLab, PerfilLab
from .permissoes import exige
from .views_nucleo import erro_json, tarefa_json


@exige()
def pagina_lab(request):
    return render(request, "painel/laboratorio.html", {"pagina": "laboratorio"})


def _visiveis(request):
    qs = InstanciaLab.objects.select_related("dono", "imagem", "perfil").exclude(estado="excluida")
    if not request.user.has_perm("painel.administrar_laboratorio"):
        qs = qs.filter(dono=request.user)
    return qs


@exige()
@require_GET
def api_lab_catalogo(request):
    from django.conf import settings

    return JsonResponse({
        "imagens": [{"id": i.pk, "nome": i.nome, "versao": i.versao, "descricao": i.descricao,
                     "sha256": i.sha256_disco[:16]} for i in ImagemLab.objects.filter(ativa=True)],
        "perfis": [{"id": p.pk, "nome": p.nome, "vcpu": p.vcpu, "ram_mb": p.ram_mb}
                   for p in PerfilLab.objects.filter(ativo=True)],
        "uso": lab.uso_atual(),
        "cota": settings.LAB["cota_por_usuario"],
        "minhas": InstanciaLab.objects.filter(dono=request.user, estado__in=InstanciaLab.NA_COTA).count(),
    })


@exige()
@require_GET
def api_lab_instancias(request):
    return JsonResponse({"instancias": [i.como_dict(com_acesso=(i.dono_id == request.user.pk))
                                        for i in _visiveis(request)]})


@exige()
@require_GET
def api_lab_indicadores(request):
    """Indicadores REAIS do host e das instâncias (consumo medido) x recursos atribuídos."""
    try:
        inv = lab.agente("GET", "/inventario", timeout=20)
    except ErroConsole as e:
        return erro_json(e, 502)
    meus = set(_visiveis(request).values_list("nome", flat=True))
    inv["instancias"] = [i for i in inv["instancias"] if i["nome"] in meus]
    inv["atribuido"] = lab.uso_atual()
    return JsonResponse(inv)


@exige("painel.usar_laboratorio")
@require_POST
def api_lab_solicitar(request):
    try:
        t, criada = lab.solicitar(request, request.POST.get("imagem"), request.POST.get("perfil"),
                                  request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        auditoria.registrar("lab.solicitar", "laboratorio", "recusado", request=request, detalhe=e.mensagem)
        return erro_json(e, 409 if e.codigo in ("lab_cota", "lab_capacidade") else None)
    return tarefa_json(t, criada)


def _acao(request, tipo):
    inst = _visiveis(request).filter(pk=request.POST.get("id")).first()
    if inst is None:  # de outro usuário ou inexistente: mesma resposta (não revela existência)
        auditoria.registrar(tipo, f"instancia:{request.POST.get('id')}", "recusado", request=request,
                            detalhe="não é o proprietário")
        return JsonResponse({"erro": "negado", "mensagem": "Instância não encontrada para o seu usuário."}, status=404)
    validos = {"lab.iniciar": ("desligada",), "lab.desligar": ("disponivel", "iniciando"),
               "lab.excluir": ("desligada", "disponivel", "falha", "iniciando")}
    if inst.estado not in validos[tipo]:
        return JsonResponse({"erro": "estado", "mensagem": f"Ação indisponível no estado '{inst.estado}'."}, status=409)
    try:
        t, criada = tarefas.solicitar(request, tipo, inst.nome, {"instancia_id": inst.pk},
                                      chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.usar_laboratorio")
@require_POST
def api_lab_iniciar(request):
    return _acao(request, "lab.iniciar")


@exige("painel.usar_laboratorio")
@require_POST
def api_lab_desligar(request):
    return _acao(request, "lab.desligar")


@exige("painel.usar_laboratorio")
@require_POST
def api_lab_excluir(request):
    return _acao(request, "lab.excluir")


@exige("painel.administrar_laboratorio")
@require_POST
def api_lab_reconciliar(request):
    try:
        t, criada = tarefas.solicitar(request, "lab.reconciliar", "laboratorio", {},
                                      chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


urlpatterns = [
    path("laboratorio/", pagina_lab, name="laboratorio"),
    path("api/lab/catalogo/", api_lab_catalogo),
    path("api/lab/instancias/", api_lab_instancias),
    path("api/lab/indicadores/", api_lab_indicadores),
    path("api/lab/solicitar/", api_lab_solicitar),
    path("api/lab/iniciar/", api_lab_iniciar),
    path("api/lab/desligar/", api_lab_desligar),
    path("api/lab/excluir/", api_lab_excluir),
    path("api/lab/reconciliar/", api_lab_reconciliar),
]
