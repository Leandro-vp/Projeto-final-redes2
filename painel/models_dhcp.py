"""F3.4 - Reservas DHCP gerenciadas pelo console.

Destino: /opt/console/app/painel/models_dhcp.py
Ativação: acrescentar ao FINAL de painel/models.py
    from .models_dhcp import *  # noqa: F401,F403
As CONCESSÕES não ficam no banco: são lidas do Kea (lease4-get-all) quando a tela pede.
"""
from django.db import models

__all__ = ["ReservaDHCP"]


class ReservaDHCP(models.Model):
    mac = models.CharField(max_length=17, unique=True)
    ip = models.GenericIPAddressField(protocol="IPv4", unique=True)
    hostname = models.CharField(max_length=63, unique=True)
    descricao = models.CharField(max_length=120, blank=True)
    criada_por = models.CharField(max_length=150, blank=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["ip"]

    def como_dict(self):
        return {"id": self.pk, "mac": self.mac, "ip": self.ip, "hostname": self.hostname,
                "descricao": self.descricao, "criada_por": self.criada_por,
                "atualizada_em": self.atualizada_em.isoformat() if self.atualizada_em else None}
