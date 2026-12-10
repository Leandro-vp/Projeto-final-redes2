<!-- F6.2 - docs/infraestrutura.md. Preencha com os valores REAIS (VBoxManage showvminfo, ip -br addr). -->
# Infraestrutura

## Hipervisor e host
- Host físico: leand, Windows 11, CPU <modelo, threads>, RAM <GiB>, disco livre <GiB>
- VirtualBox <versão> (`VBoxManage --version`)

## Máquinas virtuais
| VM | SO | vCPU | RAM | Disco | Adaptador 1 | Adaptador 2 | Adaptador 3 |
|---|---|---|---|---|---|---|---|
| lab (Debian) | Debian 13 | <n> | <MiB> | <GiB> | NAT | intnet `lab` 192.168.100.10 (enp0s8) | host-only 192.168.56.10 (enp0s9) |
| lab 2 (Ubuntu) | Ubuntu <versão> | <n> | <MiB> | <GiB> | intnet `lab` DHCP, reserva 192.168.100.20 | — | — |
| BASE-LINUX-v1 | Debian 13 + XFCE + xrdp | 1 | 1536 | 12 GiB | intnet `lab` (NAT só durante a preparação) | — | — |
| LAB-* (clones) | clone ligado do snapshot v1 | 1–2 | 1536–2560 | diferencial | intnet `lab` DHCP | — | — |

## Redes e portas
| Rede | Endereçamento | Uso |
|---|---|---|
| `lab` (rede interna) | 192.168.100.0/24, DHCP Kea .100–.150 | Serviços, clientes, desktops do laboratório |
| host-only | 192.168.56.0/24, host .1, Debian .10, sem DHCP | Só backend ↔ agente (porta 8765) |
| NAT | do VirtualBox | Atualizações do Debian |

Portas no Debian: 22 (SSH), 53 (DNS), 67/udp (DHCP), 80 (Apache), 21 (FTP), 25/143 (e-mail), 8443 (console), 5672 (AMQP, só `lab`), 15672 (só 127.0.0.1).

## Diagrama de topologia
<insira imagem ou diagrama ASCII>

## Mudanças desde a N1
- DNS interno no Debian; Ubuntu sem entradas de teste no /etc/hosts (cópia em ~/hosts.antes-dns).
- Ubuntu migrado de IP estático para DHCP com reserva; reversão: `sudo bash ubuntu_reverter_estatico.sh "<conexão>"`.
- Terceiro adaptador host-only no Debian para o agente.
- RabbitMQ instalado no Debian.

## MACs
| Máquina | Interface | MAC |
|---|---|---|
| lab 2 (Ubuntu) | enp0s3 (rede lab) | <ip link show> |
