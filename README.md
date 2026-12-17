# Console N2 — Console integrado de serviços (Redes II, projeto final)

**Responsável:** Leandro Vital Pinho · **Versão entregue:** tag `entrega-final-n2` · **Disciplina:** Redes de Computadores II (IFCE)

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
Navegador --HTTP 8000--> gunicorn/Django (Debian 192.168.100.10) --> SQLite
                                   |  tarefas no banco
                           console-executor --SSH (ForceCommand)--> console-gateway --sudo--> wrappers root
                                   |-- HTTP + token --> agente_vbox.py (host 192.168.56.1:8765) --> VBoxManage
                                   '-- HTTP 127.0.0.1:15672 --> RabbitMQ (AMQP 192.168.100.10:5672 <- Ubuntu)
```
Detalhes em [docs/arquitetura.md](docs/arquitetura.md).

## Execução rápida
Implantação completa em [docs/implantacao.md](docs/implantacao.md). Resumo, no Debian:
```bash
cd /opt/console/app && git pull
sudo -u console /opt/console/app/bin/manage migrate
sudo -u console /opt/console/app/bin/manage criar_perfis
sudo systemctl restart console console-executor
```
Acesse `http://192.168.100.10:8000/` a partir da rede `lab` (o HTTPS na 8443 ficou previsto, mas não foi ativado nesta entrega).

## Documento final e apresentação
- [docs/entrega/documento-final.pdf](docs/entrega/documento-final.pdf): todas as etapas, arquitetura, rede e todos os testes com capturas
- [docs/entrega/slides-apresentacao.pdf](docs/entrega/slides-apresentacao.pdf) e [docs/entrega/roteiro-demonstracao.md](docs/entrega/roteiro-demonstracao.md): apresentação de 10 minutos
- [evidencias/capturas/](evidencias/capturas/): capturas numeradas (sem senhas)

## Testes
`sudo -u console /opt/console/app/bin/manage test painel.tests_final` e o plano em [docs/testes.md](docs/testes.md).

## Limitações conhecidas
- RabbitMQ com um único nó: a fila quorum não tem réplicas.
- Kea 2.6 sem `host_cmds` livre: reservas aplicadas por recarga da configuração gerada.
- Laboratório limitado pela RAM do host (host com 7,8 GiB de RAM: uma instância pequena de 768 MiB por vez), um host só.
- Console servido por gunicorn em HTTP na porta 8000 (só rede `lab`), sem TLS.
- Debian com 1 vCPU e 2 GiB: o cenário C1 (quorum, prefetch 1) do experimento de carga é lento e o `rabbitmqctl` demora sob carga.
- T-VDI-03 (falha do agente) parcial e sessão RDP gráfica sem captura; T-DEP-01 feito em cópia isolada (ver docs/testes.md).

## Autoria

Projeto desenvolvido por Leandro Vital Pinho.
