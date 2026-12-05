"""F2.3 - Modelo dos registros DNS gerenciados pelo console.

Destino: /opt/console/app/painel/models_dns.py
Ativação: acrescentar ao FINAL de painel/models.py
    from .models_dns import *  # noqa: F401,F403
"""
from django.db import models

__all__ = ["RegistroDNS"]


class RegistroDNS(models.Model):
    TIPOS = [("A", "A"), ("CNAME", "CNAME"), ("MX", "MX"), ("TXT", "TXT"), ("PTR", "PTR")]

    zona = models.CharField(max_length=80)  # empresa.test ou 100.168.192.in-addr.arpa
    nome = models.CharField(max_length=63)  # rótulo relativo à zona; "@" = a própria zona
    tipo = models.CharField(max_length=6, choices=TIPOS)
    valor = models.CharField(max_length=255)
    ttl = models.PositiveIntegerField(default=300)
    prioridade = models.PositiveSmallIntegerField(null=True, blank=True)  # só MX
    protegido = models.BooleanField(default=False)  # infraestrutura: não editável no painel
    criado_por = models.CharField(max_length=150, blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["zona", "nome", "tipo"]
        unique_together = ("zona", "nome", "tipo", "valor")

    def __str__(self):
        return f"{self.nome}.{self.zona} {self.tipo} {self.valor}"

    def como_dict(self):
        return {
            "id": self.pk,
            "zona": self.zona,
            "nome": self.nome,
            "tipo": self.tipo,
            "valor": self.valor,
            "ttl": self.ttl,
            "prioridade": self.prioridade,
            "protegido": self.protegido,
            "atualizado_em": self.atualizado_em.isoformat() if self.atualizado_em else None,
        }
