<!-- F6.2 - docs/manual-operacional.md -->
# Manual operacional

## Iniciar, parar, ver estado
```bash
sudo systemctl status console console-executor named kea-dhcp4-server rabbitmq-server --no-pager
sudo systemctl restart console console-executor
```
No host Windows 11 (leand), no PowerShell: `Get-ScheduledTask AgenteVBoxConsoleN2`, `Get-NetTCPConnection -LocalPort 8765 -State Listen` e `Get-Content C:\agente-vbox\agente.log -Tail 20`.

## Logs
```bash
journalctl -u console -u console-executor -n 100 --no-pager
journalctl -u named -n 50 --no-pager
sudo tail -n 50 /var/log/kea/kea-dhcp4.log
journalctl -u rabbitmq-server -n 50 --no-pager
```

## Diagnóstico rápido
| Sintoma | Verificar |
|---|---|
| Tarefa fica "solicitada" | `systemctl status console-executor` |
| Tarefa "desconhecido" | Consulte o serviço; o executor reconcilia na partida |
| DNS recusado | `sudo named-checkzone empresa.test /etc/bind/zonas/db.empresa.test` |
| DHCP não entrega | `sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`; `VBoxManage list dhcpservers` |
| Laboratório "agente indisponível" | do Debian: `curl -s -H "Authorization: Bearer $TOKEN" http://192.168.56.1:8765/saude` |
| Mensageria indisponível | `sudo rabbitmqctl status`; `curl -u console-api http://127.0.0.1:15672/api/overview` |

## Restaurar configurações
Pelo painel (histórico de versões em DNS, DHCP, Mensageria e Operar). Manual: backups em `/var/lib/console-backups/{config,dns,dhcp}/`.

## Recuperar o SSH
Parar o SSH pelo painel arma `console-ssh-recupera.timer` (90 s). Se não voltar: console da VM → `sudo systemctl start ssh`.

## Repetir testes
`sudo -u console /opt/console/app/bin/manage test painel.tests_final` e os roteiros de docs/testes.md.
