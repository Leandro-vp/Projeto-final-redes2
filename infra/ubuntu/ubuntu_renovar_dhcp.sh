#!/bin/bash
# F3.3 - Executar NO UBUNTU: pede nova concessão (renovação) pelo NetworkManager e mostra o resultado.
# Uso: sudo bash ubuntu_renovar_dhcp.sh "<nome da conexão>"
set -eu
CON="${1:?informe o nome da conexão}"
DEV=$(nmcli -g GENERAL.DEVICES con show "$CON")
nmcli con down "$CON" || true
nmcli con up "$CON"
sleep 3
ip -br addr show "$DEV"
nmcli -f DHCP4 device show "$DEV" | grep -E 'ip_address|domain_name_servers|dhcp_server_identifier|dhcp_lease_time'
