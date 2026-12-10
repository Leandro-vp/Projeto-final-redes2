# Infraestrutura

## Hipervisor e host
- Host físico: leand, Windows 11 Home Single Language, CPU Intel Core i5-10210U (4 núcleos, 8 threads), RAM 7,8 GiB, disco livre ~2 GiB (10/12/2026)
- VirtualBox 7.2.16r174877 (`VBoxManage --version`)

## Máquinas virtuais
| VM | SO | vCPU | RAM | Disco | Adaptador 1 | Adaptador 2 | Adaptador 3 |
|---|---|---|---|---|---|---|---|
| lab (Debian) | Debian 13 | 1 | 2048 | 10 GiB | NAT | intnet `lab` 192.168.100.10 (enp0s8) | host-only 192.168.56.10 (enp0s9) |
| lab 2 (Ubuntu) | Ubuntu 26.04 LTS | 2 | 3038 | 25 GiB | intnet `lab` DHCP, reserva 192.168.100.20 | — | — |
| BASE-LINUX-v1 | Debian 13 + XFCE + xrdp | 1 | 1536 | 12 GiB | intnet `lab` (NAT só durante a preparação) | — | — |
| LAB-* (clones) | clone ligado do snapshot v1 | 1–2 | 1536–2560 | diferencial | intnet `lab` DHCP | — | — |

## Redes e portas
| Rede | Endereçamento | Uso |
|---|---|---|
| `lab` (rede interna) | 192.168.100.0/24, DHCP Kea .100–.150 | Serviços, clientes, desktops do laboratório |
| host-only | 192.168.56.0/24, host .1, Debian .10, sem DHCP | Backend ↔ agente (porta 8765) e acesso do navegador do Windows ao console (192.168.56.10:8000) |
| NAT | do VirtualBox | Atualizações do Debian |

Portas no Debian: 22 (SSH), 53 (DNS), 67/udp (DHCP), 80 (Apache), 21 (FTP), 25/143 (e-mail), 8000 (console, HTTP via gunicorn, em 192.168.100.10 e 192.168.56.10), 5672 (AMQP, só `lab`), 15672 (só 127.0.0.1).

### Acesso ao console pelo Windows (10/12/2026)
O host Windows não alcança a rede interna `lab`. Para abrir o painel no navegador do Windows, o gunicorn escuta também no endereço host-only do Debian:
- `/etc/systemd/system/console.service`: `--bind 192.168.100.10:8000 --bind 192.168.56.10:8000`
- `/etc/console/console.env`: `192.168.56.10` acrescentado em `CONSOLE_ALLOWED_HOSTS`
- URL no Windows: `http://192.168.56.10:8000`. A rede host-only só liga o host e o Debian; nenhuma outra rede passa a enxergar a porta 8000.
- Conferência: `ss -ltn | grep 8000` no Debian e `Test-NetConnection 192.168.56.10 -Port 8000` no Windows.

## Diagrama de topologia
```
                Host Windows 11 (VirtualBox 7.2.16)
   192.168.56.1:8765  agente_vbox.py  --VBoxManage-->  BASE-LINUX-v1 / LAB-*
        |  host-only 192.168.56.0/24
        |
  +-----+---------------------------+          rede interna `lab` 192.168.100.0/24
  | lab (Debian 13)                 |------------------------------+-------------------+
  | enp0s9 192.168.56.10            |  enp0s8 192.168.100.10       |                   |
  | console :8000, BIND, Kea,       |                    lab2 (Ubuntu 26.04)    LAB-* (XFCE+xrdp)
  | Apache, FTP, e-mail, SSH,       |                    192.168.100.20         DHCP .100-.150
  | RabbitMQ :5672 (+15672 local)   |                    (reserva Kea)
  | enp0s3 NAT (atualizacoes)       |
  +---------------------------------+
```

## Mudanças desde a N1
- DNS interno no Debian; Ubuntu sem entradas de teste no /etc/hosts (cópia em ~/hosts.antes-dns).
- Ubuntu migrado de IP estático para DHCP com reserva; reversão: `sudo bash ubuntu_reverter_estatico.sh "<conexão>"`.
- Terceiro adaptador host-only no Debian para o agente.
- RabbitMQ instalado no Debian.

## MACs
| Máquina | Interface | MAC |
|---|---|---|
| lab 2 (Ubuntu) | enp0s3 (rede lab) | 08:00:27:01:54:39 |
