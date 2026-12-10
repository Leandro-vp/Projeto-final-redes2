"""F1.3 - Registro dos handlers de tarefa de todos os módulos instalados.

Destino: /opt/console/app/painel/executores.py
Cada módulo só é carregado se o arquivo já existir, então você pode instalar
fase por fase (DNS, DHCP, laboratório, mensageria) sem quebrar o executor.
"""
import importlib
import importlib.util

PERIODICOS = []  # funções chamadas a cada ~5 s pelo executor (ex.: prontidão das VMs)

MODULOS = [
    "painel.integracao.ciclo_vida",  # Fase 1: iniciar/parar/reiniciar e configurações
    "painel.integracao.dns",  # Fase 2
    "painel.integracao.dhcp",  # Fase 3
    "painel.integracao.laboratorio",  # Fase 4
    "painel.integracao.mensageria",  # Fase 5
]

for _nome in MODULOS:
    if importlib.util.find_spec(_nome) is not None:
        _mod = importlib.import_module(_nome)
        PERIODICOS.extend(getattr(_mod, "PERIODICOS", []))
