"""F5.3 - Modelos da mensageria (RabbitMQ): filas, usuários de aplicação e experimentos de carga.

Destino: /opt/console/app/painel/models_mq.py
Ativação: acrescentar ao FINAL de painel/models.py
    from .models_mq import *  # noqa: F401,F403
"""
from django.db import models

__all__ = ["FilaMQ", "UsuarioMQ", "ExperimentoCarga"]


class FilaMQ(models.Model):
    """Estado DESEJADO das filas gerenciadas pelo console (o broker é reconciliado a partir daqui)."""

    nome = models.CharField(max_length=60, unique=True)
    tipo = models.CharField(max_length=10, choices=[("quorum", "quorum"), ("classic", "classic")])
    duravel = models.BooleanField(default=True)
    dlx = models.CharField(max_length=60, blank=True)  # exchange de mensagens mortas
    limite_entregas = models.PositiveSmallIntegerField(null=True, blank=True)  # x-delivery-limit (quorum)
    max_mensagens = models.PositiveIntegerField(null=True, blank=True)  # x-max-length
    ttl_ms = models.PositiveIntegerField(null=True, blank=True)  # x-message-ttl
    exchange = models.CharField(max_length=60, blank=True)
    chave_roteamento = models.CharField(max_length=60, blank=True)
    criada_por = models.CharField(max_length=150, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    def argumentos(self):
        a = {"x-queue-type": self.tipo}
        if self.dlx:
            a["x-dead-letter-exchange"] = self.dlx
        if self.limite_entregas and self.tipo == "quorum":
            a["x-delivery-limit"] = self.limite_entregas
        if self.max_mensagens:
            a["x-max-length"] = self.max_mensagens
        if self.ttl_ms:
            a["x-message-ttl"] = self.ttl_ms
        return a


class UsuarioMQ(models.Model):
    """Usuário de APLICAÇÃO do broker. A senha NÃO fica aqui: é mostrada uma única vez."""

    PAPEIS = [("produtor", "produtor"), ("consumidor", "consumidor")]
    nome = models.CharField(max_length=40, unique=True)
    papel = models.CharField(max_length=12, choices=PAPEIS)
    ativo = models.BooleanField(default=True)
    criado_por = models.CharField(max_length=150, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    revogado_em = models.DateTimeField(null=True, blank=True)


class ExperimentoCarga(models.Model):
    cenario = models.CharField(max_length=10)  # A, B, C, C1...
    parametros = models.JSONField(default=dict)
    resultado = models.JSONField(default=dict)
    origem = models.CharField(max_length=30, default="console (Debian)")
    executado_por = models.CharField(max_length=150, blank=True)
    executado_em = models.DateTimeField(auto_now_add=True)
    versao_app = models.CharField(max_length=40, blank=True)  # commit/tag do console

    class Meta:
        ordering = ["-executado_em"]
