# Mapa de arquivos do projeto final

Cada arquivo começa com o número da seção do guia em que é usado (ex.: `F2.2__console-dns` → seção 2.2).
Máquinas: Debian = VM `lab`, Ubuntu = VM `lab 2`, host = `leand` (Windows 11).

| Seção | Arquivo | No pacote | Máquina | Destino |
|---|---|---|---|---|
| F1.0 | `F1.0__settings_acrescentar.py` | `console/settings_acrescentar.py` | Debian | colar no FINAL de /opt/console/app/console/settings.py |
| F1.0 | `F1.0__console.env.acrescentar` | `config/console.env.acrescentar` | Debian | acrescentar a /etc/console/console.env |
| F1.1 | `F1.1__models_nucleo.py` | `painel/models_nucleo.py` | Debian | /opt/console/app/painel/models_nucleo.py |
| F1.2 | `F1.2__auditoria.py` | `painel/auditoria.py` | Debian | /opt/console/app/painel/auditoria.py |
| F1.2 | `F1.2__apps.py` | `painel/apps.py` | Debian | /opt/console/app/painel/apps.py (substitui) |
| F1.2 | `F1.2__permissoes.py` | `painel/permissoes.py` | Debian | /opt/console/app/painel/permissoes.py (substitui) |
| F1.2 | `F1.2__operacoes.py` | `painel/integracao/operacoes.py` | Debian | /opt/console/app/painel/integracao/operacoes.py (substitui) |
| F1.3 | `F1.3__tarefas.py` | `painel/tarefas.py` | Debian | /opt/console/app/painel/tarefas.py |
| F1.3 | `F1.3__executores.py` | `painel/executores.py` | Debian | /opt/console/app/painel/executores.py |
| F1.3 | `F1.3__executor.py` | `painel/management/commands/executor.py` | Debian | /opt/console/app/painel/management/commands/executor.py |
| F1.3 | `F1.3__console-executor.service` | `config/console-executor.service` | Debian | /etc/systemd/system/console-executor.service |
| F1.4 | `F1.4__remoto.py` | `painel/integracao/remoto.py` | Debian | /opt/console/app/painel/integracao/remoto.py |
| F1.4 | `F1.4__ciclo_vida.py` | `painel/integracao/ciclo_vida.py` | Debian | /opt/console/app/painel/integracao/ciclo_vida.py |
| F1.4 | `F1.4__console-gateway` | `deploy/console-gateway` | Debian | /usr/local/sbin/console-gateway (substitui) |
| F1.4 | `F1.4__console-servico` | `deploy/console-servico` | Debian | /usr/local/sbin/console-servico |
| F1.4 | `F1.4__sudoers-console` | `deploy/sudoers-console` | Debian | /etc/sudoers.d/console-ssh (substitui) |
| F1.5 | `F1.5__console-config` | `deploy/console-config` | Debian | /usr/local/sbin/console-config |
| F1.6 | `F1.6__seguranca.py` | `painel/seguranca.py` | Debian | /opt/console/app/painel/seguranca.py |
| F1.7 | `F1.7__criar_perfis.py` | `painel/management/commands/criar_perfis.py` | Debian | /opt/console/app/painel/management/commands/criar_perfis.py (substitui) |
| F1.8 | `F1.8__views_nucleo.py` | `painel/views_nucleo.py` | Debian | /opt/console/app/painel/views_nucleo.py |
| F1.8 | `F1.8__urls_final.py` | `painel/urls_final.py` | Debian | /opt/console/app/painel/urls_final.py |
| F1.8 | `F1.8__base.html` | `painel/templates/painel/base.html` | Debian | /opt/console/app/painel/templates/painel/base.html (substitui) |
| F1.8 | `F1.8__tarefas.html` | `painel/templates/painel/tarefas.html` | Debian | /opt/console/app/painel/templates/painel/tarefas.html |
| F1.8 | `F1.8__auditoria.html` | `painel/templates/painel/auditoria.html` | Debian | /opt/console/app/painel/templates/painel/auditoria.html |
| F1.8 | `F1.8__operar.html` | `painel/templates/painel/operar.html` | Debian | /opt/console/app/painel/templates/painel/operar.html |
| F1.8 | `F1.8__nucleo.js` | `painel/static/painel/nucleo.js` | Debian | /opt/console/app/painel/static/painel/nucleo.js |
| F1.8 | `F1.8__nucleo.css` | `painel/static/painel/nucleo.css` | Debian | /opt/console/app/painel/static/painel/nucleo.css |
| F2.1 | `F2.1__named.conf.options` | `infra/bind/named.conf.options` | Debian | /etc/bind/named.conf.options (substitui) |
| F2.1 | `F2.1__named.conf.local` | `infra/bind/named.conf.local` | Debian | /etc/bind/named.conf.local (substitui) |
| F2.1 | `F2.1__db.empresa.test` | `infra/bind/db.empresa.test` | Debian | /etc/bind/zonas/db.empresa.test |
| F2.1 | `F2.1__db.192.168.100` | `infra/bind/db.192.168.100` | Debian | /etc/bind/zonas/db.192.168.100 |
| F2.1 | `F2.1__ubuntu_dns_hosts.sh` | `infra/ubuntu/ubuntu_dns_hosts.sh` | Ubuntu | ~/final/ (executar com sudo bash) |
| F2.2 | `F2.2__console-dns` | `deploy/console-dns` | Debian | /usr/local/sbin/console-dns |
| F2.3 | `F2.3__models_dns.py` | `painel/models_dns.py` | Debian | /opt/console/app/painel/models_dns.py |
| F2.3 | `F2.3__dns.py` | `painel/integracao/dns.py` | Debian | /opt/console/app/painel/integracao/dns.py |
| F2.3 | `F2.3__views_dns.py` | `painel/views_dns.py` | Debian | /opt/console/app/painel/views_dns.py |
| F2.3 | `F2.3__dns.html` | `painel/templates/painel/dns.html` | Debian | /opt/console/app/painel/templates/painel/dns.html |
| F2.3 | `F2.3__importar_dns.py` | `painel/management/commands/importar_dns.py` | Debian | /opt/console/app/painel/management/commands/importar_dns.py |
| F3.2 | `F3.2__kea-dhcp4.conf` | `infra/kea/kea-dhcp4.conf` | Debian | /etc/kea/kea-dhcp4.conf (substitui) |
| F3.3 | `F3.3__ubuntu_migrar_dhcp.sh` | `infra/ubuntu/ubuntu_migrar_dhcp.sh` | Ubuntu | ~/final/ (executar pelo console da VM) |
| F3.3 | `F3.3__ubuntu_renovar_dhcp.sh` | `infra/ubuntu/ubuntu_renovar_dhcp.sh` | Ubuntu | ~/final/ |
| F3.3 | `F3.3__ubuntu_reverter_estatico.sh` | `infra/ubuntu/ubuntu_reverter_estatico.sh` | Ubuntu | ~/final/ (só se precisar voltar) |
| F3.4 | `F3.4__console-dhcp` | `deploy/console-dhcp` | Debian | /usr/local/sbin/console-dhcp |
| F3.4 | `F3.4__models_dhcp.py` | `painel/models_dhcp.py` | Debian | /opt/console/app/painel/models_dhcp.py |
| F3.4 | `F3.4__dhcp.py` | `painel/integracao/dhcp.py` | Debian | /opt/console/app/painel/integracao/dhcp.py |
| F3.4 | `F3.4__views_dhcp.py` | `painel/views_dhcp.py` | Debian | /opt/console/app/painel/views_dhcp.py |
| F3.4 | `F3.4__dhcp.html` | `painel/templates/painel/dhcp.html` | Debian | /opt/console/app/painel/templates/painel/dhcp.html |
| F4.2 | `F4.2__debian-hostonly` | `infra/rede/debian-hostonly` | Debian | /etc/network/interfaces.d/hostonly |
| F4.3 | `F4.3__preparar_base.sh` | `base-lab/preparar_base.sh` | BASE-LINUX-v1 | ~/base-lab/ do usuário preparo (executar com sudo bash) |
| F4.3 | `F4.3__lab-firstboot.sh` | `base-lab/lab-firstboot.sh` | BASE-LINUX-v1 | ~/base-lab/ do usuário preparo (o preparar_base.sh instala em /usr/local/sbin/lab-firstboot) |
| F4.3 | `F4.3__lab-firstboot.service` | `base-lab/lab-firstboot.service` | BASE-LINUX-v1 | ~/base-lab/ do usuário preparo (instalado em /etc/systemd/system/) |
| F4.3 | `F4.3__finalizar_base.sh` | `base-lab/finalizar_base.sh` | BASE-LINUX-v1 | ~/base-lab/ do usuário preparo (último comando antes do snapshot) |
| F4.4 | `F4.4__agente_vbox.py` | `agente/agente_vbox.py` | Host Windows | C:\agente-vbox\ |
| F4.4 | `F4.4__agente.env.example` | `agente/agente.env.example` | Host Windows | copiar como agente.env na mesma pasta |
| F4.4 | `F4.4__iniciar_agente.ps1` | `agente/iniciar_agente.ps1` | Host Windows | C:\agente-vbox\ |
| F4.4 | `F4.4__instalar_agente_windows.ps1` | `agente/instalar_agente_windows.ps1` | Host Windows | C:\agente-vbox\ (executar como administrador) |
| F4.5 | `F4.5__models_lab.py` | `painel/models_lab.py` | Debian | /opt/console/app/painel/models_lab.py |
| F4.5 | `F4.5__laboratorio.py` | `painel/integracao/laboratorio.py` | Debian | /opt/console/app/painel/integracao/laboratorio.py |
| F4.5 | `F4.5__views_lab.py` | `painel/views_lab.py` | Debian | /opt/console/app/painel/views_lab.py |
| F4.5 | `F4.5__laboratorio.html` | `painel/templates/painel/laboratorio.html` | Debian | /opt/console/app/painel/templates/painel/laboratorio.html |
| F4.5 | `F4.5__criar_catalogo_lab.py` | `painel/management/commands/criar_catalogo_lab.py` | Debian | /opt/console/app/painel/management/commands/criar_catalogo_lab.py |
| F5.0 | `F5.0__registro-opcao20.md` | `docs/registro-opcao20.md` | — | texto do e-mail para o professor |
| F5.1 | `F5.1__rabbitmq.conf` | `infra/rabbitmq/rabbitmq.conf` | Debian | /etc/rabbitmq/rabbitmq.conf |
| F5.1 | `F5.1__rabbitmq-nftables.nft` | `infra/rabbitmq/rabbitmq-nftables.nft` | Debian | /etc/nftables.d/rabbitmq.nft |
| F5.3 | `F5.3__models_mq.py` | `painel/models_mq.py` | Debian | /opt/console/app/painel/models_mq.py |
| F5.3 | `F5.3__mensageria.py` | `painel/integracao/mensageria.py` | Debian | /opt/console/app/painel/integracao/mensageria.py |
| F5.3 | `F5.3__views_mq.py` | `painel/views_mq.py` | Debian | /opt/console/app/painel/views_mq.py |
| F5.3 | `F5.3__mensageria.html` | `painel/templates/painel/mensageria.html` | Debian | /opt/console/app/painel/templates/painel/mensageria.html |
| F5.4 | `F5.4__produtor.py` | `clientes/produtor.py` | Ubuntu | ~/mq/produtor.py |
| F5.4 | `F5.4__consumidor.py` | `clientes/consumidor.py` | Ubuntu | ~/mq/consumidor.py |
| F5.5 | `F5.5__mq_carga.py` | `painel/integracao/mq_carga.py` | Debian + Ubuntu | Debian: /opt/console/app/painel/integracao/mq_carga.py · Ubuntu: ~/mq/mq_carga.py |
| F6.1 | `F6.1__gitignore.acrescentar` | `gitignore.acrescentar` | Debian (repositório) | acrescentar ao .gitignore |
| F6.1 | `F6.1__LEIAME.md` | `evidencias/LEIAME.md` | Debian (repositório) | /opt/console/app/evidencias/LEIAME.md |
| F6.2 | `F6.2__README.md` | `README.md` | Debian (repositório) | /opt/console/app/README.md (substitui) |
| F6.2 | `F6.2__requisitos.md` | `docs/requisitos.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__rastreabilidade.md` | `docs/rastreabilidade.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__infraestrutura.md` | `docs/infraestrutura.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__arquitetura.md` | `docs/arquitetura.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__api.md` | `docs/api.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__manual-operacional.md` | `docs/manual-operacional.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__testes.md` | `docs/testes.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__implantacao.md` | `docs/implantacao.md` | Debian (repositório) | /opt/console/app/docs/ |
| F6.2 | `F6.2__0001-comunicacao-remota.md` | `docs/adr/0001-comunicacao-remota.md` | Debian (repositório) | /opt/console/app/docs/adr/ |
| F6.2 | `F6.2__0002-dns.md` | `docs/adr/0002-dns.md` | Debian (repositório) | /opt/console/app/docs/adr/ |
| F6.2 | `F6.2__0003-dhcp.md` | `docs/adr/0003-dhcp.md` | Debian (repositório) | /opt/console/app/docs/adr/ |
| F6.2 | `F6.2__0004-provisionamento.md` | `docs/adr/0004-provisionamento.md` | Debian (repositório) | /opt/console/app/docs/adr/ |
| F6.2 | `F6.2__0005-rabbitmq.md` | `docs/adr/0005-rabbitmq.md` | Debian (repositório) | /opt/console/app/docs/adr/ |
| F6.3 | `F6.3__tests_final.py` | `painel/tests_final.py` | Debian | /opt/console/app/painel/tests_final.py |
