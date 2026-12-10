<!-- F6.2 - README.md (raiz do repositório). Troque os trechos entre <...>. -->
# Console N2 — Console integrado de serviços (Redes II, projeto final)

**Responsável:** <seu nome> · **Versão entregue:** tag `entrega-final-n2` · **Disciplina:** Redes de Computadores II (IFCE)

## Problema
Uma empresa pequena administra Apache, FTP, e-mail e SSH em um servidor Debian, e agora também DNS, DHCP,
desktops virtuais sob demanda e uma fila de mensagens. O console centraliza a operação desses serviços em
um painel web com perfis, tarefas rastreáveis e auditoria, sem dar shell ao usuário do painel.

## Funcionalidades
| Módulo | O que o console faz |
|---|---|
| Base (Parte 1) | Login, perfis, métricas, HTTP, FTP, e-mail, hostname por SSH |
| Fundação | Tarefas persistidas com executor separado, auditoria imutável, iniciar/parar/reiniciar serviços, 1 configuração validada por serviço com restauração, recuperação armada do SSH, limite de login e expiração de sessão |
| DNS (Incremento 1) | BIND 9: zona `empresa.test` e reversa geradas a partir do banco, validação, serial, versões e restauração |
| DHCP (Incremento 2) | Kea DHCPv4: faixa .100–.150, concessões, reservas com validação, versões e restauração |
| Laboratório (Incremento 3) | Desktops XFCE + RDP clonados de `BASE-LINUX-v1` por um agente no host, com cota, capacidade e reconciliação |
| Mensageria (Incremento 4, Opção 20) | RabbitMQ: filas, DLQ, usuários de aplicação, publicar/espiar, backup das definições e experimento de carga |

## Arquitetura resumida
```
Navegador --HTTPS 8443--> gunicorn/Django (Debian 192.168.100.10) --> SQLite
                                   |  tarefas no banco
                           console-executor --SSH (ForceCommand)--> console-gateway --sudo--> wrappers root
                                   |-- HTTP + token --> agente_vbox.py (host 192.168.56.1:8765) --> VBoxManage
                                   '-- HTTP 127.0.0.1:15672 --> RabbitMQ (AMQP 192.168.100.10:5672 <- Ubuntu)
```
Detalhes em [docs/arquitetura.md](docs/arquitetura.md).

## Estrutura do repositório
| Pasta | Conteúdo | Onde é instalado |
|---|---|---|
| `painel/` | App Django: models, views, integrações, templates, estáticos, comandos e testes | Debian, `/opt/console/app/painel/` |
| `console/` | Trecho a acrescentar ao `settings.py` | Debian |
| `config/` | Modelo do `console.env` (só placeholders) e unidade systemd do executor | Debian, `/etc/console/` e `/etc/systemd/system/` |
| `deploy/` | Wrappers root e sudoers | Debian, `/usr/local/sbin/` e `/etc/sudoers.d/` |
| `infra/` | BIND, Kea, RabbitMQ, rede e scripts do Ubuntu | Debian / Ubuntu |
| `base-lab/` | Preparação da imagem `BASE-LINUX-v1` | VM base |
| `agente/` | Agente VirtualBox do host Windows | Host, `C:\agente-vbox\` |
| `clientes/` | Produtor, consumidor e teste de carga AMQP | Ubuntu, `~/mq/` |
| `docs/` | Requisitos, arquitetura, ADRs, API, testes, implantação, manual e mapa de arquivos por seção | — |
| `evidencias/` | Evidências dos testes | — |

Segredos (`config/console.env`, `agente/agente.env`) **não** são versionados: copie os modelos e preencha localmente.

## Execução rápida
Implantação completa em [docs/implantacao.md](docs/implantacao.md). Resumo, no Debian:
```bash
cd /opt/console/app && git pull
sudo -u console /opt/console/app/bin/manage migrate
sudo -u console /opt/console/app/bin/manage criar_perfis
sudo systemctl restart console console-executor
```
Acesse `https://192.168.100.10:8443/`.

## Testes
`sudo -u console /opt/console/app/bin/manage test painel.tests_final` e o plano em [docs/testes.md](docs/testes.md).

## Limitações conhecidas
- RabbitMQ com um único nó: a fila quorum não tem réplicas.
- Kea 2.6 sem `host_cmds` livre: reservas aplicadas por recarga da configuração gerada.
- Laboratório limitado pela RAM do host (<capacidade real>), um host só.
- <outras limitações observadas>
