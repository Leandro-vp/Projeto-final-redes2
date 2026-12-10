#!/bin/bash
# F3.3 - Executar NO UBUNTU, pelo CONSOLE DA VM (não por SSH: o IP vai mudar).
# Troca a interface da rede "lab" de IP estático para DHCP, registrando a configuração anterior.
# Uso: sudo bash ubuntu_migrar_dhcp.sh "<nome da conexão>"
set -eu
CON="${1:?informe o nome da conexão (nmcli con show)}"
DEV=$(nmcli -g GENERAL.DEVICES con show "$CON")
nmcli con show "$CON" > "$HOME/rede-estatica-antes-dhcp.txt"
echo "Configuração anterior salva em $HOME/rede-estatica-antes-dhcp.txt"
echo "MAC desta interface (use na reserva do console): $(cat /sys/class/net/$DEV/address)"
nmcli con mod "$CON" ipv4.method auto ipv4.addresses "" ipv4.gateway "" ipv4.dns "" ipv4.ignore-auto-dns no ipv4.dns-search ""
nmcli con down "$CON" || true
nmcli con up "$CON"
sleep 3
echo "--- endereço recebido"; ip -br addr show "$DEV"
echo "--- rotas";              ip route
echo "--- DNS recebido";       resolvectl status "$DEV" 2>/dev/null | grep -E 'DNS Servers|DNS Domain' || cat /etc/resolv.conf
echo "--- dados DHCP";         nmcli -f DHCP4 device show "$DEV"
getent hosts site.empresa.test && echo "DNS entregue pelo DHCP funcionando"
