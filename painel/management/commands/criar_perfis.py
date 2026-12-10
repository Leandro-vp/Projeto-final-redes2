"""F1.7 - Perfis e permissões (SUBSTITUI painel/management/commands/criar_perfis.py).

Destino: /opt/console/app/painel/management/commands/criar_perfis.py
Rodar de novo sempre que acrescentar módulos:  sudo -u console /opt/console/app/bin/manage criar_perfis
Matriz da seção 7 do enunciado:
  - administrador: tudo (inclusive alterar configurações, DNS, DHCP, MQ e auditoria global)
  - operador: operar serviços, enviar arquivo/e-mail, usar laboratório e publicar no MQ;
              auditoria só das próprias ações; NÃO altera configurações
  - leitor: somente consulta
"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

PERFIS = {
    "administrador": [
        "enviar_arquivo", "enviar_email", "alterar_hostname",
        "operar_servicos", "alterar_config", "ver_auditoria_global",
        "alterar_dns", "alterar_dhcp",
        "usar_laboratorio", "administrar_laboratorio",
        "operar_mq", "administrar_mq",
    ],
    "operador": ["enviar_arquivo", "enviar_email", "operar_servicos", "usar_laboratorio", "operar_mq"],
    "leitor": [],
}


class Command(BaseCommand):
    help = "Cria (ou atualiza) os perfis administrador, operador e leitor com suas permissões."

    def handle(self, *args, **opcoes):
        for nome, codigos in PERFIS.items():
            grupo, criado = Group.objects.get_or_create(name=nome)
            perms = Permission.objects.filter(content_type__app_label="painel", codename__in=codigos)
            faltando = set(codigos) - set(perms.values_list("codename", flat=True))
            grupo.permissions.set(perms)
            self.stdout.write(
                f"{'criado' if criado else 'atualizado'}: {nome} -> {', '.join(codigos) or 'somente consulta'}"
            )
            if faltando:
                self.stdout.write(self.style.WARNING(f"  permissões ainda inexistentes (rode migrate): {faltando}"))
