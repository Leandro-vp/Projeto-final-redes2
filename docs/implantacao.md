<!-- F6.2 - docs/implantacao.md -->
# Implantação

## A partir de clone limpo (T-DEP)
Pré-requisitos: Debian 13 com a Parte 1 (usuários `console` e `consolesvc`, venv em /opt/console/venv, /etc/console/console.env).
```bash
sudo systemctl stop console console-executor
cd /tmp && rm -rf console-dep && git clone <URL do repositório> console-dep
cd console-dep && git checkout entrega-final-n2
rsync -a --exclude .git ./ /opt/console/app/
cd /opt/console/app
/opt/console/venv/bin/pip install -r requirements.txt
sudo install -m 755 -o root -g root deploy/console-gateway deploy/console-servico deploy/console-config deploy/console-dns deploy/console-dhcp /usr/local/sbin/
sudo install -m 440 -o root -g root deploy/sudoers-console /etc/sudoers.d/console-ssh && sudo visudo -cf /etc/sudoers.d/console-ssh
sudo install -m 644 config/console-executor.service /etc/systemd/system/ && sudo systemctl daemon-reload
sudo -u console /opt/console/app/bin/manage migrate
sudo -u console /opt/console/app/bin/manage criar_perfis
CONSOLE_SECRET_KEY=dev CONSOLE_DB=/tmp/dev.sqlite3 /opt/console/venv/bin/python manage.py collectstatic --noinput
sudo systemctl start console console-executor
curl -sk https://192.168.100.10:8443/login/ -o /dev/null -w '%{http_code}\n'   # 200
```

## Atualização
`git pull`, os mesmos passos de `install`, `migrate`, `collectstatic` e `systemctl restart console console-executor`.

## Backup
```bash
sudo systemctl stop console-executor
sudo sqlite3 /var/lib/console/db.sqlite3 ".backup '/var/backups/console-$(date +%F).sqlite3'"
sudo systemctl start console-executor
```

## Voltar à versão anterior
`git checkout <tag anterior>`, restaurar o backup do banco se houve migração, reinstalar wrappers e reiniciar os serviços.
