"""F1.2 - Configuração do app (SUBSTITUI painel/apps.py da Parte 1).

Destino: /opt/console/app/painel/apps.py
Liga os sinais de auditoria quando o Django inicia (web e executor).
"""
from django.apps import AppConfig


class PainelConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "painel"

    def ready(self):
        from . import auditoria

        auditoria.conectar_sinais()
