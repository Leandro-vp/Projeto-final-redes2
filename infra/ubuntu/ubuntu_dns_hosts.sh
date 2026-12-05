#!/bin/bash
# F2.1 - Executar NO UBUNTU (pelo console da VM ou por SSH): passa a resolver nomes pelo DNS do Debian.
# Uso: sudo bash ubuntu_dns_hosts.sh "<nome da conexão>"      (veja o nome com: nmcli con show)
set -eu
CON="${1:?informe o nome da conexão (nmcli con show)}"
cp -p /etc/hosts "$HOME/hosts.antes-dns.$(date +%Y%m%d%H%M%S)"     # cópia para restauração
nmcli con show "$CON" > "$HOME/rede-antes-dns.txt"
sed -i.bak '/empresa\.test/d' /etc/hosts                            # remove só as entradas de teste
nmcli con mod "$CON" ipv4.dns 192.168.100.10 ipv4.dns-search empresa.test ipv4.ignore-auto-dns yes
nmcli con up "$CON"
resolvectl flush-caches 2>/dev/null || true
echo "--- resolvedor atual"; resolvectl status | grep -E 'DNS Servers|DNS Domain' || cat /etc/resolv.conf
echo "--- testes"
getent hosts site.empresa.test || echo "FALHOU getent"
curl -s -o /dev/null -w 'HTTP %{http_code}\n' --max-time 5 http://site.empresa.test/ || echo "FALHOU curl"
