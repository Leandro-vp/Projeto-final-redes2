"""F4.5 - Modelos do laboratório virtual: catálogo, perfis e instâncias.

Destino: /opt/console/app/painel/models_lab.py
Ativação: acrescentar ao FINAL de painel/models.py
    from .models_lab import *  # noqa: F401,F403
"""
from django.conf import settings
from django.db import models

__all__ = ["ImagemLab", "PerfilLab", "InstanciaLab"]


class ImagemLab(models.Model):
    nome = models.CharField(max_length=60, unique=True)  # rótulo exibido: "Debian 13 XFCE"
    vm_base = models.CharField(max_length=60)  # BASE-LINUX-v1 (no VirtualBox do host)
    snapshot = models.CharField(max_length=30, default="v1")
    versao = models.CharField(max_length=20, default="v1")
    sha256_disco = models.CharField(max_length=64, blank=True)
    descricao = models.CharField(max_length=200, blank=True)
    ativa = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nome} ({self.versao})"


class PerfilLab(models.Model):
    nome = models.CharField(max_length=30, unique=True)  # pequeno, medio
    vcpu = models.PositiveSmallIntegerField()
    ram_mb = models.PositiveIntegerField()
    ativo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nome} ({self.vcpu} vCPU / {self.ram_mb} MiB)"


class InstanciaLab(models.Model):
    ESTADOS = [
        ("solicitada", "Solicitada"),
        ("em_criacao", "Em criação"),
        ("iniciando", "Iniciando"),
        ("disponivel", "Disponível"),
        ("desligada", "Desligada"),
        ("falha", "Falha"),
        ("em_exclusao", "Em exclusão"),
        ("excluida", "Excluída"),
    ]
    # Estados que RESERVAM CPU/RAM. Desligada libera CPU/RAM (o disco continua ocupado).
    RESERVANDO = ("solicitada", "em_criacao", "iniciando", "disponivel")
    # Estados que contam na cota de instâncias do usuário
    NA_COTA = ("solicitada", "em_criacao", "iniciando", "disponivel", "desligada", "falha", "em_exclusao")

    nome = models.CharField(max_length=50, unique=True)  # LAB-<usuario>-<n>
    dono = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="instancias_lab")
    imagem = models.ForeignKey(ImagemLab, on_delete=models.PROTECT)
    perfil = models.ForeignKey(PerfilLab, on_delete=models.PROTECT)
    vcpu = models.PositiveSmallIntegerField()  # copiado do perfil no momento da solicitação
    ram_mb = models.PositiveIntegerField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default="solicitada", db_index=True)
    uuid_vbox = models.CharField(max_length=40, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    usuario_so = models.CharField(max_length=32, blank=True)
    senha_cifrada = models.TextField(blank=True)  # Fernet; chave fica no console.env, fora do banco
    operacao = models.CharField(max_length=32)  # id usado para idempotência no agente
    tarefa = models.ForeignKey("painel.Tarefa", null=True, blank=True, on_delete=models.SET_NULL)
    criada_em = models.DateTimeField(auto_now_add=True)
    iniciada_em = models.DateTimeField(null=True, blank=True)
    pronta_em = models.DateTimeField(null=True, blank=True)
    segundos_ate_pronta = models.FloatField(null=True, blank=True)
    erro = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-criada_em"]

    def como_dict(self, com_acesso=False):
        d = {
            "id": self.pk, "nome": self.nome, "dono": self.dono.username, "imagem": str(self.imagem),
            "perfil": self.perfil.nome, "vcpu": self.vcpu, "ram_mb": self.ram_mb, "estado": self.estado,
            "uuid_vbox": self.uuid_vbox, "ip": self.ip, "criada_em": self.criada_em.isoformat(),
            "pronta_em": self.pronta_em.isoformat() if self.pronta_em else None,
            "segundos_ate_pronta": self.segundos_ate_pronta, "erro": self.erro,
            "tarefa": str(self.tarefa_id) if self.tarefa_id else None,
        }
        if com_acesso and self.estado == "disponivel":
            from .integracao.laboratorio import decifrar

            d["acesso"] = {"protocolo": "RDP", "endereco": f"{self.ip}:3389", "usuario": self.usuario_so,
                           "senha": decifrar(self.senha_cifrada)}
        return d
