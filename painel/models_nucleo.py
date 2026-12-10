"""F1.1 - Modelos da fundação: tarefas, auditoria e versões de configuração.

Destino: /opt/console/app/painel/models_nucleo.py
Ativação: acrescentar ao FINAL de painel/models.py a linha
    from .models_nucleo import *  # noqa: F401,F403
"""
import uuid

from django.conf import settings
from django.db import models

__all__ = ["Tarefa", "EventoAuditoria", "VersaoConfig", "PermissoesFinais"]


class Tarefa(models.Model):
    """Operação que altera um serviço. Registrada ANTES de executar (seção 6 do enunciado)."""

    ESTADOS = [
        ("solicitada", "Solicitada"),
        ("em_execucao", "Em execução"),
        ("concluida", "Concluída"),
        ("falha", "Falha"),
        ("desconhecido", "Resultado desconhecido"),
    ]
    ATIVOS = ("solicitada", "em_execucao")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tipo = models.CharField(max_length=60)  # ex.: servico.reiniciar, dns.aplicar
    servidor = models.CharField(max_length=60, default="Debian")
    recurso = models.CharField(max_length=120)  # ex.: apache2, empresa.test, LAB-operador1-1
    parametros = models.JSONField(default=dict, blank=True)  # sem segredos
    estado = models.CharField(max_length=20, choices=ESTADOS, default="solicitada", db_index=True)
    chave_idempotencia = models.CharField(max_length=64, unique=True, null=True, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="tarefas"
    )
    criada_em = models.DateTimeField(auto_now_add=True, db_index=True)
    iniciada_em = models.DateTimeField(null=True, blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    duracao_ms = models.PositiveIntegerField(null=True, blank=True)
    resultado = models.JSONField(default=dict, blank=True)
    erro = models.TextField(blank=True)

    class Meta:
        ordering = ["-criada_em"]

    def __str__(self):
        return f"{self.tipo} {self.recurso} [{self.estado}]"

    def como_dict(self):
        return {
            "id": str(self.id),
            "tipo": self.tipo,
            "servidor": self.servidor,
            "recurso": self.recurso,
            "estado": self.estado,
            "usuario": self.usuario.username if self.usuario_id else None,
            "criada_em": self.criada_em.isoformat() if self.criada_em else None,
            "iniciada_em": self.iniciada_em.isoformat() if self.iniciada_em else None,
            "concluida_em": self.concluida_em.isoformat() if self.concluida_em else None,
            "duracao_ms": self.duracao_ms,
            "resultado": self.resultado,
            "erro": self.erro,
        }


class EventoAuditoria(models.Model):
    """Trilha persistente. Não pode ser alterada nem apagada pelo painel.

    Além do save()/delete() abaixo, painel/auditoria.py cria TRIGGERS no SQLite que
    recusam UPDATE e DELETE nesta tabela. Isso NÃO protege contra um administrador
    do banco/sistema (que pode apagar o trigger) - documente essa limitação.
    """

    usuario = models.CharField(max_length=150, blank=True)  # texto: sobrevive à exclusão do usuário
    perfil = models.CharField(max_length=20, blank=True)
    recurso = models.CharField(max_length=120)
    acao = models.CharField(max_length=60, db_index=True)
    instante = models.DateTimeField(auto_now_add=True, db_index=True)
    resultado = models.CharField(max_length=20)  # sucesso | falha | recusado | solicitada | desconhecido
    correlacao = models.CharField(max_length=64, blank=True, db_index=True)
    diferenca = models.JSONField(default=dict, blank=True)  # sanitizada (sem senhas/corpos)
    ip_origem = models.GenericIPAddressField(null=True, blank=True)
    detalhe = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-instante"]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("Eventos de auditoria não podem ser alterados.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Eventos de auditoria não podem ser apagados pelo painel.")

    def como_dict(self):
        return {
            "id": self.pk,
            "usuario": self.usuario,
            "perfil": self.perfil,
            "recurso": self.recurso,
            "acao": self.acao,
            "instante": self.instante.isoformat(),
            "resultado": self.resultado,
            "correlacao": self.correlacao,
            "diferenca": self.diferenca,
            "ip_origem": self.ip_origem,
            "detalhe": self.detalhe,
        }


class VersaoConfig(models.Model):
    """Versão de uma configuração gerada pelo console (zona DNS, kea-dhcp4.conf, definições MQ...)."""

    servico = models.CharField(max_length=60, db_index=True)  # ex.: dns:empresa.test, dhcp, mq
    numero = models.PositiveIntegerField()
    conteudo = models.TextField()
    sha256 = models.CharField(max_length=64)
    autor = models.CharField(max_length=150)
    criada_em = models.DateTimeField(auto_now_add=True)
    validacao = models.TextField(blank=True)  # saída do validador (named-checkzone, kea -t...)
    aplicada = models.BooleanField(default=False)
    tarefa = models.ForeignKey(Tarefa, null=True, blank=True, on_delete=models.SET_NULL)
    descricao = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["servico", "-numero"]
        unique_together = ("servico", "numero")

    def __str__(self):
        return f"{self.servico} v{self.numero}"


class PermissoesFinais(models.Model):
    """Modelo vazio que só existe para declarar as permissões novas (sem tabela de dados útil)."""

    class Meta:
        managed = True
        default_permissions = ()
        permissions = [
            ("operar_servicos", "Pode iniciar, parar e reiniciar serviços do servidor atribuído"),
            ("alterar_config", "Pode alterar configurações básicas dos serviços"),
            ("ver_auditoria_global", "Pode consultar a auditoria de todos os usuários"),
            ("alterar_dns", "Pode criar, alterar, remover e restaurar registros DNS"),
            ("alterar_dhcp", "Pode criar, alterar, remover e restaurar reservas DHCP"),
            ("usar_laboratorio", "Pode solicitar e operar os próprios desktops virtuais"),
            ("administrar_laboratorio", "Pode ver e excluir desktops de qualquer usuário e reconciliar"),
            ("operar_mq", "Pode publicar e inspecionar mensagens e rodar testes de carga"),
            ("administrar_mq", "Pode criar/remover filas, esvaziar, gerenciar usuários MQ e restaurar"),
        ]
