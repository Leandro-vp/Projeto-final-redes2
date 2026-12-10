"""F4.5 - Cadastra a imagem-base e os perfis do laboratório (rodar depois de criar a base).

Destino: /opt/console/app/painel/management/commands/criar_catalogo_lab.py
Uso:
  sudo -u console /opt/console/app/bin/manage criar_catalogo_lab --sha256 <hash do .vdi da base>
Ajuste os perfis às medições do seu host (seção F4.1) e justifique no ADR.
"""
from django.core.management.base import BaseCommand

from painel.models import ImagemLab, PerfilLab

PERFIS = [("pequeno", 1, 1536), ("medio", 2, 2560)]


class Command(BaseCommand):
    help = "Cria/atualiza o catálogo do laboratório (imagem BASE-LINUX-v1 e perfis)."

    def add_arguments(self, parser):
        parser.add_argument("--sha256", default="", help="checksum do disco da imagem-base")
        parser.add_argument("--vm-base", default="BASE-LINUX-v1")
        parser.add_argument("--snapshot", default="v1")

    def handle(self, *args, sha256="", vm_base="BASE-LINUX-v1", snapshot="v1", **kw):
        img, criada = ImagemLab.objects.update_or_create(
            nome="Debian 13 XFCE",
            defaults={"vm_base": vm_base, "snapshot": snapshot, "versao": snapshot, "sha256_disco": sha256,
                      "descricao": "Debian 13 + XFCE + xrdp + Firefox; desktop descartável", "ativa": True},
        )
        self.stdout.write(f"{'criada' if criada else 'atualizada'}: {img}")
        for nome, vcpu, ram in PERFIS:
            p, c = PerfilLab.objects.update_or_create(nome=nome, defaults={"vcpu": vcpu, "ram_mb": ram, "ativo": True})
            self.stdout.write(f"{'criado' if c else 'atualizado'}: {p}")
