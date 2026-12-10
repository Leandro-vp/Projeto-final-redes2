"""F1.8 - Rotas do projeto final, montadas a partir dos módulos já instalados.

Destino: /opt/console/app/painel/urls_final.py
Ativação: acrescentar ao FINAL de painel/urls.py:

    from .urls_final import rotas_prioritarias, rotas_finais
    urlpatterns = rotas_prioritarias + urlpatterns + rotas_finais

Cada views_*.py define a própria lista `urlpatterns`. Os módulos de fases
futuras são ignorados enquanto o arquivo não existir.
"""
import importlib
import importlib.util

from .views_nucleo import rotas_prioritarias  # noqa: F401  (login com limite de tentativas)

rotas_finais = []
for _nome in ("painel.views_nucleo", "painel.views_dns", "painel.views_dhcp", "painel.views_lab", "painel.views_mq"):
    if importlib.util.find_spec(_nome) is not None:
        rotas_finais += importlib.import_module(_nome).urlpatterns
