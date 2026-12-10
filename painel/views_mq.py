"""F5.3 - Módulo Mensageria (RabbitMQ) do console: páginas e API.

Destino: /opt/console/app/painel/views_mq.py
Permissões: leitor vê; operar_mq publica, espia e roda carga; administrar_mq cria/remove filas,
esvazia, gerencia usuários de aplicação e restaura definições.
"""
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from . import auditoria, executores  # noqa: F401
from . import tarefas
from .integracao import mensageria as mq
from .integracao import servicos
from .integracao.erros import ErroConsole
from .models import ExperimentoCarga, FilaMQ, UsuarioMQ, VersaoConfig
from .permissoes import exige
from .views_nucleo import erro_json, tarefa_json


@exige()
def pagina_mq(request):
    return render(request, "painel/mensageria.html", {"pagina": "mensageria"})


@exige()
@require_GET
def api_mq_estado(request):
    estado = servicos.estado_servico(["rabbitmq-server.service"])
    try:
        geral, lista = mq.visao_geral(), mq.filas()
    except ErroConsole as e:
        return JsonResponse({"servico": estado, "erro": e.mensagem, "filas": []})
    return JsonResponse({"servico": estado, "geral": geral, "filas": lista})


@exige()
@require_GET
def api_mq_usuarios(request):
    return JsonResponse({"usuarios": [
        {"nome": u.nome, "papel": u.papel, "ativo": u.ativo, "criado_por": u.criado_por,
         "criado_em": u.criado_em.isoformat(), "revogado_em": u.revogado_em.isoformat() if u.revogado_em else None}
        for u in UsuarioMQ.objects.order_by("-criado_em")]})


@exige()
@require_GET
def api_mq_versoes(request):
    return JsonResponse({"versoes": [
        {"id": v.pk, "numero": v.numero, "autor": v.autor, "criada_em": v.criada_em.isoformat(),
         "descricao": v.descricao, "sha256": v.sha256[:12]}
        for v in VersaoConfig.objects.filter(servico="mq").order_by("-numero")[:30]]})


@exige()
@require_GET
def api_mq_experimentos(request):
    return JsonResponse({"experimentos": [
        {"id": e.pk, "cenario": e.cenario, "resultado": e.resultado, "executado_em": e.executado_em.isoformat(),
         "executado_por": e.executado_por} for e in ExperimentoCarga.objects.all()[:60]]})


@exige("painel.operar_mq")
@require_GET
def api_mq_espiar(request):
    try:
        return JsonResponse({"mensagens": mq.espiar(request.GET.get("fila", ""), request.GET.get("n", 5))})
    except ErroConsole as e:
        return erro_json(e)


@exige("painel.operar_mq")
@require_POST
def api_mq_publicar(request):
    try:
        r = mq.publicar(request.POST.get("texto", ""))
    except ErroConsole as e:
        auditoria.registrar("mq.publicar", "pedidos.ex", "falha", request=request, detalhe=e.mensagem)
        return erro_json(e)
    auditoria.registrar("mq.publicar", "pedidos.ex", "sucesso", request=request, correlacao=r["message_id"],
                        detalhe=f"message_id {r['message_id']} (corpo não registrado)")
    return JsonResponse(r)


@exige("painel.operar_mq")
@require_POST
def api_mq_carga(request):
    cenario = request.POST.get("cenario", "")
    try:
        n = int(request.POST.get("n", 10000))
    except ValueError:
        n = 0
    if cenario not in ("A", "B", "C", "C1") or not 100 <= n <= 50000:
        return JsonResponse({"erro": "invalido", "mensagem": "Cenário A, B, C ou C1 e n entre 100 e 50000."}, status=400)
    try:
        t, criada = tarefas.solicitar(request, "mq.carga", f"mq-carga-{cenario}", {"cenario": cenario, "n": n},
                                      chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.administrar_mq")
@require_POST
def api_mq_topologia(request):
    try:
        t, criada = tarefas.solicitar(request, "mq.topologia", "mq-topologia", {},
                                      chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.administrar_mq")
@require_POST
def api_mq_criar_fila(request):
    p = request.POST
    nome = (p.get("nome") or "").strip().lower()
    tipo = p.get("tipo", "quorum")
    try:
        if not mq.NOME_FILA.match(nome) or nome.startswith("amq."):
            raise ErroConsole("Nome de fila inválido (3 a 60: minúsculas, números, ponto, _ e -; sem amq.).", "mq_nome")
        if tipo not in ("quorum", "classic"):
            raise ErroConsole("Tipo deve ser quorum ou classic.", "mq_tipo")
        if FilaMQ.objects.filter(nome=nome).exists():
            raise ErroConsole("Essa fila já existe.", "mq_conflito")

        def faixa(campo, minimo, maximo):
            v = (p.get(campo) or "").strip()
            if not v:
                return None
            if not v.isdigit() or not minimo <= int(v) <= maximo:
                raise ErroConsole(f"{campo} fora da faixa {minimo}–{maximo}.", "mq_valor")
            return int(v)

        f = FilaMQ.objects.create(
            nome=nome, tipo=tipo, duravel=True if tipo == "quorum" else p.get("duravel") == "1",
            dlx=mq.DLX if p.get("dlx") == "1" else "", limite_entregas=faixa("limite_entregas", 1, 20),
            max_mensagens=faixa("max_mensagens", 1, 1000000), ttl_ms=faixa("ttl_ms", 1000, 86400000),
            exchange=mq.EXCHANGE if p.get("ligar") == "1" else "", chave_roteamento=nome,
            criada_por=request.user.username,
        )
        t, criada = tarefas.solicitar(request, "mq.criar_fila", f.nome, {"tipo": tipo, "argumentos": f.argumentos()},
                                      chave=p.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


def _tarefa_fila(request, tipo):
    nome = request.POST.get("fila", "")
    if not mq.NOME_FILA.match(nome):
        return JsonResponse({"erro": "mq_nome", "mensagem": "Fila inválida."}, status=400)
    try:
        t, criada = tarefas.solicitar(request, tipo, nome, {}, chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.administrar_mq")
@require_POST
def api_mq_remover_fila(request):
    return _tarefa_fila(request, "mq.remover_fila")


@exige("painel.administrar_mq")
@require_POST
def api_mq_esvaziar(request):
    return _tarefa_fila(request, "mq.esvaziar")


@exige("painel.administrar_mq")
@require_POST
def api_mq_restaurar(request):
    v = VersaoConfig.objects.filter(pk=request.POST.get("versao_id"), servico="mq").first()
    if v is None:
        return JsonResponse({"erro": "nao_encontrada", "mensagem": "Versão não encontrada."}, status=404)
    try:
        t, criada = tarefas.solicitar(request, "mq.restaurar", "mq-definicoes", {"versao_id": v.pk},
                                      chave=request.POST.get("chave_idempotencia"))
    except ErroConsole as e:
        return erro_json(e)
    return tarefa_json(t, criada)


@exige("painel.administrar_mq")
@require_POST
def api_mq_usuario_criar(request):
    nome, papel = (request.POST.get("nome") or "").strip().lower(), request.POST.get("papel", "")
    try:
        r = mq.criar_usuario_app(nome, papel, request.user.username)
    except ErroConsole as e:
        auditoria.registrar("mq.usuario.criar", f"mq-usuario:{nome}", "falha", request=request, detalhe=e.mensagem)
        return erro_json(e)
    auditoria.registrar("mq.usuario.criar", f"mq-usuario:{nome}", "sucesso", request=request,
                        diferenca={"papel": papel, "permissoes": r["permissoes"]})
    return JsonResponse(r)  # a senha só aparece nesta resposta


@exige("painel.administrar_mq")
@require_POST
def api_mq_usuario_revogar(request):
    nome = (request.POST.get("nome") or "").strip().lower()
    try:
        r = mq.revogar_usuario_app(nome, request.user.username)
    except ErroConsole as e:
        auditoria.registrar("mq.usuario.revogar", f"mq-usuario:{nome}", "falha", request=request, detalhe=e.mensagem)
        return erro_json(e)
    auditoria.registrar("mq.usuario.revogar", f"mq-usuario:{nome}", "sucesso", request=request)
    return JsonResponse(r)


urlpatterns = [
    path("mensageria/", pagina_mq, name="mensageria"),
    path("api/mq/estado/", api_mq_estado),
    path("api/mq/usuarios/", api_mq_usuarios),
    path("api/mq/versoes/", api_mq_versoes),
    path("api/mq/experimentos/", api_mq_experimentos),
    path("api/mq/espiar/", api_mq_espiar),
    path("api/mq/publicar/", api_mq_publicar),
    path("api/mq/carga/", api_mq_carga),
    path("api/mq/topologia/", api_mq_topologia),
    path("api/mq/filas/criar/", api_mq_criar_fila),
    path("api/mq/filas/remover/", api_mq_remover_fila),
    path("api/mq/filas/esvaziar/", api_mq_esvaziar),
    path("api/mq/restaurar/", api_mq_restaurar),
    path("api/mq/usuarios/criar/", api_mq_usuario_criar),
    path("api/mq/usuarios/revogar/", api_mq_usuario_revogar),
]
