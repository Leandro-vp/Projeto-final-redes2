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
