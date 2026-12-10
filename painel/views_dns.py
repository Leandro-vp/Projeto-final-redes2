"""F2.3 - Módulo DNS do console: páginas e API.

Destino: /opt/console/app/painel/views_dns.py
"""
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from . import executores  # noqa: F401
from . import tarefas
from .integracao import dns, servicos
from .integracao.erros import ErroConsole
from .models import RegistroDNS, Tarefa, VersaoConfig
from .permissoes import exige
from .views_nucleo import erro_json, tarefa_json


@exige()
def pagina_dns(request):
    return render(request, "painel/dns.html", {"pagina": "dns", "zona": settings.DNS["zona"],
                                               "reversa": settings.DNS["reversa"]})


@exige()
@require_GET
def api_dns_estado(request):
    estado = servicos.estado_servico(["named.service"])
    zonas = []
    for z in dns.zonas():
        try:
            ativo = dns.serial_ativo(z)
        except ErroConsole:
            ativo = None
        ultima = VersaoConfig.objects.filter(servico=f"dns:{z}", aplicada=True).order_by("-numero").first()
        zonas.append({"zona": z, "serial_ativo": ativo, "versao_aplicada": ultima.numero if ultima else None})
    pendente = Tarefa.objects.filter(tipo__startswith="dns.", estado__in=Tarefa.ATIVOS).first()
    return JsonResponse({
        "servico": estado, "porta": 53, "servidor": settings.DNS["servidor"], "zonas": zonas,
        "tarefa_ativa": str(pendente.pk) if pendente else None,
    })


@exige()
@require_GET
def api_dns_registros(request):
    return JsonResponse({"registros": [r.como_dict() for r in RegistroDNS.objects.all()]})


@exige()
@require_GET
def api_dns_versoes(request):
    vs = VersaoConfig.objects.filter(servico__startswith="dns:").order_by("-criada_em")[:30]
    return JsonResponse({"versoes": [
        {"id": v.pk, "zona": v.servico[4:], "numero": v.numero, "autor": v.autor, "aplicada": v.aplicada,
         "criada_em": v.criada_em.isoformat(), "descricao": v.descricao, "sha256": v.sha256[:12]}
        for v in vs]})


@exige()
@require_GET
def api_dns_versao(request, id):
    v = VersaoConfig.objects.filter(pk=id, servico__startswith="dns:").first()
    if not v:
        return JsonResponse({"erro": "nao_encontrada", "mensagem": "Versão não encontrada."}, status=404)
    return JsonResponse({"id": v.pk, "numero": v.numero, "conteudo": v.conteudo, "validacao": v.validacao})


@exige()
@require_GET
def api_dns_consultar(request):
    try:
        return JsonResponse(dns.consultar(request.GET.get("nome", ""), request.GET.get("tipo", "A"),
                                          request.GET.get("tcp") == "1"))
    except ErroConsole as e:
        return erro_json(e)


def _aplicar(request, zona, descricao):
    v, serial = dns.preparar_versao(zona, request.user.username, descricao)
    t, criada = tarefas.solicitar(
        request, "dns.aplicar", zona, {"versao_id": v.pk, "serial": serial, "mudanca": descricao},
        chave=request.POST.get("chave_idempotencia"),
    )
    return t, criada


@exige("painel.alterar_dns")
@require_POST
def api_dns_salvar(request):
    """Cria (sem id) ou altera (com id) um registro e aplica a zona."""
    rid = request.POST.get("id") or None
    try:
        dados = dns.validar(request.POST, registro_id=rid)
        if rid:
            r = RegistroDNS.objects.filter(pk=rid).first()
            if r is None or r.protegido:
                raise ErroConsole("Registro inexistente ou protegido.", "dns_protegido")
            antes = r.como_dict()
            for k, v in dados.items():
                setattr(r, k, v)
            r.save()
            descricao = f"alterar {antes['nome']} {antes['tipo']} {antes['valor']} -> {r.valor}"
        else:
            r = RegistroDNS.objects.create(criado_por=request.user.username, **dados)
            descricao = f"criar {r.nome} {r.tipo} {r.valor}"
        t, criada = _aplicar(request, dados["zona"], descricao)
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.alterar_dns")
@require_POST
def api_dns_remover(request):
    r = RegistroDNS.objects.filter(pk=request.POST.get("id")).first()
    if r is None or r.protegido:
        return JsonResponse({"erro": "dns_protegido", "mensagem": "Registro inexistente ou protegido."}, status=400)
    zona, descricao = r.zona, f"remover {r.nome} {r.tipo} {r.valor}"
    r.delete()
    try:
        t, criada = _aplicar(request, zona, descricao)
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.alterar_dns")
@require_POST
def api_dns_restaurar(request):
    v = VersaoConfig.objects.filter(pk=request.POST.get("versao_id"), servico__startswith="dns:").first()
    if v is None:
        return JsonResponse({"erro": "nao_encontrada", "mensagem": "Versão não encontrada."}, status=404)
    try:
        t, criada = tarefas.solicitar(request, "dns.restaurar", v.servico[4:], {"versao_id": v.pk},
                                      chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


urlpatterns = [
    path("dns/", pagina_dns, name="dns"),
    path("api/dns/estado/", api_dns_estado),
    path("api/dns/registros/", api_dns_registros),
    path("api/dns/versoes/", api_dns_versoes),
    path("api/dns/versoes/<int:id>/", api_dns_versao),
    path("api/dns/consultar/", api_dns_consultar),
    path("api/dns/salvar/", api_dns_salvar),
    path("api/dns/remover/", api_dns_remover),
    path("api/dns/restaurar/", api_dns_restaurar),
]
