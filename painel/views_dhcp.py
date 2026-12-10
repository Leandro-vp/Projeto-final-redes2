"""F3.4 - Módulo DHCP do console: páginas e API.

Destino: /opt/console/app/painel/views_dhcp.py
"""
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from . import executores  # noqa: F401
from . import tarefas
from .integracao import dhcp, servicos
from .integracao.erros import ErroConsole
from .models import ReservaDHCP, Tarefa, VersaoConfig
from .permissoes import exige
from .views_nucleo import erro_json, tarefa_json


@exige()
def pagina_dhcp(request):
    return render(request, "painel/dhcp.html", {"pagina": "dhcp", "dhcp": settings.DHCP})


@exige()
@require_GET
def api_dhcp_estado(request):
    pendente = Tarefa.objects.filter(tipo__startswith="dhcp.", estado__in=Tarefa.ATIVOS).first()
    ultima = VersaoConfig.objects.filter(servico="dhcp", aplicada=True).order_by("-numero").first()
    return JsonResponse({
        "servico": servicos.estado_servico(["kea-dhcp4-server.service"]),
        "config": {k: settings.DHCP[k] for k in ("interface", "rede", "faixa_inicio", "faixa_fim", "dns",
                                                 "dominio", "duracao_s")},
        "versao_aplicada": ultima.numero if ultima else None,
        "tarefa_ativa": str(pendente.pk) if pendente else None,
    })


@exige()
@require_GET
def api_dhcp_concessoes(request):
    try:
        return JsonResponse({"concessoes": dhcp.concessoes()})
    except ErroConsole as e:
        return erro_json(e)


@exige()
@require_GET
def api_dhcp_reservas(request):
    return JsonResponse({"reservas": [r.como_dict() for r in ReservaDHCP.objects.all()]})


@exige()
@require_GET
def api_dhcp_versoes(request):
    vs = VersaoConfig.objects.filter(servico="dhcp").order_by("-numero")[:30]
    return JsonResponse({"versoes": [
        {"id": v.pk, "numero": v.numero, "autor": v.autor, "aplicada": v.aplicada, "criada_em": v.criada_em.isoformat(),
         "descricao": v.descricao, "sha256": v.sha256[:12]} for v in vs]})


@exige()
@require_GET
def api_dhcp_versao(request, id):
    v = VersaoConfig.objects.filter(pk=id, servico="dhcp").first()
    if not v:
        return JsonResponse({"erro": "nao_encontrada", "mensagem": "Versão não encontrada."}, status=404)
    return JsonResponse({"id": v.pk, "numero": v.numero, "conteudo": v.conteudo, "validacao": v.validacao})


def _aplicar(request, descricao):
    v = dhcp.preparar_versao(request.user.username, descricao)
    return tarefas.solicitar(request, "dhcp.aplicar", "dhcp", {"versao_id": v.pk, "mudanca": descricao},
                             chave=request.POST.get("chave_idempotencia"))


@exige("painel.alterar_dhcp")
@require_POST
def api_dhcp_salvar(request):
    rid = request.POST.get("id") or None
    try:
        try:
            ativas = dhcp.concessoes()
        except ErroConsole:
            ativas = []  # Kea parado: valida só contra o banco
        dados = dhcp.validar_reserva(request.POST, reserva_id=rid, concessoes=ativas)
        if rid:
            r = ReservaDHCP.objects.filter(pk=rid).first()
            if r is None:
                raise ErroConsole("Reserva inexistente.", "nao_encontrada")
            antes = f"{r.mac} {r.ip} {r.hostname}"
            for k, v in dados.items():
                setattr(r, k, v)
            r.save()
            descricao = f"alterar reserva {antes} -> {r.mac} {r.ip} {r.hostname}"
        else:
            r = ReservaDHCP.objects.create(criada_por=request.user.username, **dados)
            descricao = f"criar reserva {r.mac} {r.ip} {r.hostname}"
        t, criada = _aplicar(request, descricao)
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.alterar_dhcp")
@require_POST
def api_dhcp_remover(request):
    r = ReservaDHCP.objects.filter(pk=request.POST.get("id")).first()
    if r is None:
        return JsonResponse({"erro": "nao_encontrada", "mensagem": "Reserva inexistente."}, status=404)
    descricao = f"remover reserva {r.mac} {r.ip} {r.hostname}"
    r.delete()
    try:
        t, criada = _aplicar(request, descricao)
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.alterar_dhcp")
@require_POST
def api_dhcp_restaurar(request):
    v = VersaoConfig.objects.filter(pk=request.POST.get("versao_id"), servico="dhcp").first()
    if v is None:
        return JsonResponse({"erro": "nao_encontrada", "mensagem": "Versão não encontrada."}, status=404)
    try:
        t, criada = tarefas.solicitar(request, "dhcp.restaurar", "dhcp", {"versao_id": v.pk},
                                      chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


urlpatterns = [
    path("dhcp/", pagina_dhcp, name="dhcp"),
    path("api/dhcp/estado/", api_dhcp_estado),
    path("api/dhcp/concessoes/", api_dhcp_concessoes),
    path("api/dhcp/reservas/", api_dhcp_reservas),
    path("api/dhcp/versoes/", api_dhcp_versoes),
    path("api/dhcp/versoes/<int:id>/", api_dhcp_versao),
    path("api/dhcp/salvar/", api_dhcp_salvar),
    path("api/dhcp/remover/", api_dhcp_remover),
    path("api/dhcp/restaurar/", api_dhcp_restaurar),
]
