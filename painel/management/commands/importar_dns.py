"""F2.3 - Carga inicial dos registros DNS no banco do console (rodar UMA vez).

Destino: /opt/console/app/painel/management/commands/importar_dns.py
Uso:  sudo -u console /opt/console/app/bin/manage importar_dns
Cria os mesmos registros da zona inicial (F2.1). Os de infraestrutura ficam protegidos.
"""
from django.conf import settings
from django.core.management.base import BaseCommand

from painel.models import RegistroDNS

IP = "192.168.100.10"


class Command(BaseCommand):
    help = "Cadastra os registros iniciais das zonas direta e reversa."

    def handle(self, *args, **kw):
        z, rev = settings.DNS["zona"], settings.DNS["reversa"]
        iniciais = [
            (z, "@", "MX", "mail", 10, True),
            (z, "ns", "A", IP, None, True),
            (z, "debian", "A", IP, None, True),
            (z, "site", "A", IP, None, True),
            (z, "mail", "A", IP, None, True),
            (z, "console", "A", IP, None, True),
            (z, "ubuntu", "A", "192.168.100.20", None, False),
            (rev, "10", "PTR", f"debian.{z}.", None, True),
            (rev, "20", "PTR", f"ubuntu.{z}.", None, False),
        ]
        for zona, nome, tipo, valor, prio, prot in iniciais:
            _, criado = RegistroDNS.objects.get_or_create(
                zona=zona, nome=nome, tipo=tipo, valor=valor,
                defaults={"prioridade": prio, "protegido": prot, "ttl": 300, "criado_por": "carga-inicial"},
            )
            self.stdout.write(f"{'criado ' if criado else 'existia'} {nome}.{zona} {tipo} {valor}")
