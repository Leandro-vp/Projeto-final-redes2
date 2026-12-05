#!/bin/bash
# F3.3 - REVERSÃO: volta o Ubuntu para o IP estático 192.168.100.20 (pelo console da VM).
# Uso: sudo bash ubuntu_reverter_estatico.sh "<nome da conexão>"
set -eu
CON="${1:?informe o nome da conexão}"
nmcli con mod "$CON" ipv4.method manual ipv4.addresses 192.168.100.20/24 ipv4.gateway "" \
      ipv4.dns 192.168.100.10 ipv4.dns-search empresa.test ipv4.ignore-auto-dns yes
nmcli con down "$CON" || true
nmcli con up "$CON"
ip -br addr
