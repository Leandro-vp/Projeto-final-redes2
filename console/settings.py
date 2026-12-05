"""Configuração do Console N2 (Redes II).

Tudo o que é sensível ou muda de ambiente para ambiente vem de variáveis de
ambiente, carregadas de /etc/console/console.env (fora do repositório).
"""

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(nome, padrao=None):
    return os.environ.get(nome, padrao)


def env_bool(nome, padrao=False):
    return str(env(nome, padrao)).strip().lower() in ("1", "true", "sim", "yes")


def env_lista(nome, padrao=""):
    return [x.strip() for x in env(nome, padrao).split(",") if x.strip()]


# --- Núcleo do Django -------------------------------------------------------
SECRET_KEY = env("CONSOLE_SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("Defina CONSOLE_SECRET_KEY em /etc/console/console.env")
DEBUG = env_bool("CONSOLE_DEBUG", False)
ALLOWED_HOSTS = env_lista("CONSOLE_ALLOWED_HOSTS", "192.168.100.10,console.empresa.test,localhost")
CSRF_TRUSTED_ORIGINS = env_lista("CONSOLE_CSRF_ORIGINS")
ROOT_URLCONF = "console.urls"
WSGI_APPLICATION = "console.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "painel",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "painel.permissoes.contexto",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": env("CONSOLE_DB", "/var/lib/console/db.sqlite3"),
    }
}

# Senhas: PBKDF2-SHA256 (padrão do Django) + validadores de qualidade
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Fortaleza"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# --- Sessão e cookies --------------------------------------------------------
HTTPS = env_bool("CONSOLE_HTTPS", False)
SESSION_COOKIE_AGE = int(env("CONSOLE_SESSAO_SEGUNDOS", 1800))  # 30 min sem uso
SESSION_SAVE_EVERY_REQUEST = True  # renova o prazo a cada requisição
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "visao-geral"
LOGOUT_REDIRECT_URL = "login"

# Uploads: limite aplicado também pelo Django, antes das nossas validações
ARQUIVOS_TAMANHO_MAX = int(env("CONSOLE_UPLOAD_MAX_BYTES", 10 * 1024 * 1024))
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
FILE_UPLOAD_PERMISSIONS = 0o600

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simples": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simples"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"paramiko": {"level": "WARNING"}},
}

# --- Parâmetros do laboratório (valores padrão = ambiente da N1) ---------------
SERVIDOR = {
    "nome": env("CONSOLE_SERVIDOR_NOME", "Debian"),
    "ip": env("CONSOLE_SERVIDOR_IP", "192.168.100.10"),
}
INTERVALO_COLETA = int(env("CONSOLE_INTERVALO_S", 5))  # métricas e estados
INTERVALO_HTTP = int(env("CONSOLE_INTERVALO_HTTP_S", 15))  # teste HTTP periódico
INTERVALO_PROTOCOLOS = int(env("CONSOLE_INTERVALO_PROTO_S", 30))  # banners TCP

HTTP_URL_TESTE = env("CONSOLE_HTTP_URL", "http://site.empresa.test/")
HTTP_URL_ARQUIVOS = env("CONSOLE_HTTP_ARQUIVOS", "http://site.empresa.test/arquivos/")
DISCO_ARQUIVOS = env("CONSOLE_DISCO_ARQUIVOS", "/srv/portal/arquivos")

# Serviços monitorados: unidade(s) systemd, porta e protocolo do teste de banner
SERVICOS = [
    {
        "chave": "apache",
        "rotulo": "Apache · HTTP",
        "aba": "http",
        "unidades": ["apache2.service"],
        "porta": 80,
        "proto": "http",
    },
    {
        "chave": "vsftpd",
        "rotulo": "vsftpd · FTP",
        "aba": "ftp",
        "unidades": ["vsftpd.service"],
        "porta": 21,
        "proto": "ftp",
    },
    {
        "chave": "postfix",
        "rotulo": "Postfix · SMTP",
        "aba": "email",
        "unidades": ["postfix@-.service", "postfix.service"],
        "porta": 25,
        "proto": "smtp",
    },
    {
        "chave": "dovecot",
        "rotulo": "Dovecot · IMAP",
        "aba": "email",
        "unidades": ["dovecot.service"],
        "porta": 143,
        "proto": "imap",
    },
    {
        "chave": "ssh",
        "rotulo": "OpenSSH · SSH",
        "aba": "ssh",
        "unidades": ["ssh.service"],
        "porta": 22,
        "proto": "ssh",
    },
]

# FTP (usa o endereço do vsftpd da N1, mesmo com o backend no próprio Debian)
FTP = {
    "host": SERVIDOR["ip"],
    "porta": int(env("CONSOLE_FTP_PORTA", 21)),
    "usuario": env("CONSOLE_FTP_USER", "ftpuser"),
    "senha": env("CONSOLE_FTP_PASSWORD", ""),
    "diretorio": env("CONSOLE_FTP_DIR", "/arquivos"),
    "timeout": 10,
}
ARQUIVOS_EXTENSOES = {e.lower() for e in env_lista("CONSOLE_UPLOAD_EXTENSOES", ".pdf,.txt,.png,.jpg,.csv")}

# E-mail: SMTP/IMAP sem TLS (laboratório isolado). Contas em arquivo JSON à parte.
SMTP = {"host": SERVIDOR["ip"], "porta": int(env("CONSOLE_SMTP_PORTA", 25)), "timeout": 10}
IMAP = {"host": SERVIDOR["ip"], "porta": int(env("CONSOLE_IMAP_PORTA", 143)), "timeout": 10}
EMAIL_DOMINIOS_PERMITIDOS = {d.lower() for d in env_lista("CONSOLE_EMAIL_DOMINIOS", "empresa.test")}
EMAIL_HELO = env("CONSOLE_EMAIL_HELO", "console.empresa.test")


def _carregar_contas():
    caminho = env("CONSOLE_CONTAS_EMAIL", "/etc/console/contas_email.json")
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


CONTAS_EMAIL = _carregar_contas()

# SSH: conta técnica, chave privada e known_hosts fora do repositório
SSH = {
    "host": SERVIDOR["ip"],
    "porta": int(env("CONSOLE_SSH_PORTA", 22)),
    "usuario": env("CONSOLE_SSH_USER", "consolesvc"),
    "chave": env("CONSOLE_SSH_KEY", "/etc/console/ssh/console_ed25519"),
    "known_hosts": env("CONSOLE_SSH_KNOWN_HOSTS", "/etc/console/ssh/known_hosts"),
    "timeout": 8,
}

# Logs técnicos: serviço -> unidade do journal e/ou arquivo
LOGS = {
    "apache": {"rotulo": "Apache (acesso)", "arquivo": "/var/log/apache2/access.log"},
    "apache-erro": {
        "rotulo": "Apache (erros)",
        "arquivo": "/var/log/apache2/error.log",
        "unidade": "apache2.service",
    },
    "vsftpd": {"rotulo": "vsftpd", "unidade": "vsftpd.service", "arquivo": "/var/log/vsftpd.log"},
    "postfix": {"rotulo": "Postfix", "unidade": "postfix@-.service", "arquivo": "/var/log/mail.log"},
    "dovecot": {"rotulo": "Dovecot", "unidade": "dovecot.service"},
    "ssh": {"rotulo": "OpenSSH", "unidade": "ssh.service"},
}
# =============================================================================
# F1.0 - ACRESCENTAR AO FINAL de /opt/console/app/console/settings.py
# (cole este conteúdo inteiro depois da última linha do settings.py da Parte 1)
# Tudo que é segredo continua vindo do /etc/console/console.env.
# =============================================================================

# --- Banco: transações de escrita serializadas (Django 5.1+) ----------------
# Evita que duas solicitações simultâneas reservem a mesma capacidade.
DATABASES["default"]["OPTIONS"] = {"transaction_mode": "IMMEDIATE", "timeout": 20}

# --- Sessão: expiração por inatividade e absoluta ---------------------------
# O polling das páginas (GET /api/...) NÃO conta como atividade do usuário.
SESSAO_INATIVIDADE_S = int(env("CONSOLE_SESSAO_INATIVIDADE_S", 15 * 60))
SESSAO_ABSOLUTA_S = int(env("CONSOLE_SESSAO_ABSOLUTA_S", 8 * 3600))
SESSION_COOKIE_AGE = SESSAO_ABSOLUTA_S
LOGIN_MAX_FALHAS = int(env("CONSOLE_LOGIN_MAX_FALHAS", 5))
LOGIN_JANELA_S = int(env("CONSOLE_LOGIN_JANELA_S", 15 * 60))

MIDDLEWARE.append("painel.seguranca.SessaoMiddleware")
TEMPLATES[0]["OPTIONS"]["context_processors"].append("painel.seguranca.contexto_final")

# --- Serviços que o painel pode iniciar/parar/reiniciar ----------------------
# chave -> (rótulo, unidade systemd). A MESMA lista existe no wrapper
# /usr/local/sbin/console-servico (o servidor valida de novo).
SERVICOS_OPERAVEIS = {
    "apache2": ("Apache (HTTP)", "apache2"),
    "vsftpd": ("vsftpd (FTP)", "vsftpd"),
    "postfix": ("Postfix (SMTP)", "postfix"),
    "dovecot": ("Dovecot (IMAP)", "dovecot"),
    "ssh": ("OpenSSH (SSH)", "ssh"),
    "named": ("BIND 9 (DNS)", "named"),
    "kea-dhcp4-server": ("Kea (DHCPv4)", "kea-dhcp4-server"),
    "rabbitmq-server": ("RabbitMQ (mensageria)", "rabbitmq-server"),
}
SSH_RECUPERACAO_S = 90  # o wrapper religa o SSH sozinho depois deste tempo

# Configurações básicas por serviço: (rótulo, mínimo, máximo, unidade)
CONFIGS_BASICAS = {
    "vsftpd": ("max_clients (conexões simultâneas)", 1, 50, "conexões"),
    "postfix": ("message_size_limit (tamanho máximo)", 1, 50, "MiB"),
    "dovecot": ("mail_max_userip_connections (IMAP por usuário/IP)", 1, 50, "conexões"),
    "ssh": ("MaxAuthTries (tentativas de autenticação)", 2, 10, "tentativas"),
}

# --- Logs dos novos serviços (lidos pelo journal; o usuário console está no grupo systemd-journal)
LOGS.update({
    "named": {"rotulo": "BIND 9 (DNS)", "unidade": "named.service"},
    "kea": {"rotulo": "Kea DHCPv4", "unidade": "kea-dhcp4-server.service"},
    "rabbitmq": {"rotulo": "RabbitMQ", "unidade": "rabbitmq-server.service"},
    "executor": {"rotulo": "Executor de tarefas do console", "unidade": "console-executor.service"},
})

# --- DNS ---------------------------------------------------------------------
DNS = {
    "servidor": SERVIDOR["ip"],
    "zona": env("CONSOLE_DNS_ZONA", "empresa.test"),
    "reversa": env("CONSOLE_DNS_REVERSA", "100.168.192.in-addr.arpa"),
    "rede": env("CONSOLE_DNS_REDE", "192.168.100.0/24"),
    "ns": "ns",
    "email_soa": "admin",
}

# --- DHCP --------------------------------------------------------------------
DHCP = {
    "interface": env("CONSOLE_DHCP_INTERFACE", "enp0s8"),
    "servidor": SERVIDOR["ip"],
    "rede": env("CONSOLE_DHCP_REDE", "192.168.100.0/24"),
    "faixa_inicio": env("CONSOLE_DHCP_INICIO", "192.168.100.100"),
    "faixa_fim": env("CONSOLE_DHCP_FIM", "192.168.100.150"),
    "dns": SERVIDOR["ip"],
    "dominio": env("CONSOLE_DNS_ZONA", "empresa.test"),
    "duracao_s": int(env("CONSOLE_DHCP_DURACAO_S", 3600)),
    "socket": env("CONSOLE_DHCP_SOCKET", "/run/kea/kea4-ctrl-socket"),
    "hook_lease_cmds": env(
        "CONSOLE_DHCP_HOOK", "/usr/lib/x86_64-linux-gnu/kea/hooks/libdhcp_lease_cmds.so"
    ),
    # endereços fixos de infraestrutura que nunca podem ser reservados para outro MAC
    "protegidos": env_lista("CONSOLE_DHCP_PROTEGIDOS", "192.168.100.10"),
}

# --- Laboratório virtual -----------------------------------------------------
LAB = {
    "agente_url": env("CONSOLE_LAB_AGENTE_URL", "http://192.168.56.1:8765"),
    "agente_token": env("CONSOLE_LAB_AGENTE_TOKEN", ""),
    "cap_vcpu": int(env("CONSOLE_LAB_CAP_VCPU", 4)),
    "cap_ram_mb": int(env("CONSOLE_LAB_CAP_RAM_MB", 5120)),
    "cota_por_usuario": int(env("CONSOLE_LAB_COTA", 1)),
    "prontidao_max_s": int(env("CONSOLE_LAB_PRONTIDAO_MAX_S", 600)),
    "porta_rdp": 3389,
    # chave Fernet para cifrar a senha de acesso do desktop (gerada na instalação)
    "chave_fernet": env("CONSOLE_LAB_CHAVE_FERNET", ""),
}

# --- Mensageria (RabbitMQ) ---------------------------------------------------
MQ = {
    "url_api": env("CONSOLE_MQ_URL", "http://127.0.0.1:15672"),
    "usuario": env("CONSOLE_MQ_USER", "console-api"),
    "senha": env("CONSOLE_MQ_PASSWORD", ""),
    "vhost": env("CONSOLE_MQ_VHOST", "empresa"),
    "amqp_host": SERVIDOR["ip"],
    "amqp_porta": int(env("CONSOLE_MQ_AMQP_PORTA", 5672)),
}
