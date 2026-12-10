#!/bin/bash
# F4.3 - Executar DENTRO da BASE-LINUX-v1, como root, IMEDIATAMENTE antes de desligar e congelar:
#   sudo bash finalizar_base.sh
# Remove identidade e segredos para que cada clone gere os seus.
set -eu
rm -f /var/lib/lab-firstboot.done
truncate -s 0 /etc/machine-id
rm -f /var/lib/dbus/machine-id && ln -s /etc/machine-id /var/lib/dbus/machine-id
rm -f /etc/ssh/ssh_host_*
apt-get clean
rm -rf /tmp/* /var/tmp/* /root/.bash_history /home/*/.bash_history
journalctl --rotate && journalctl --vacuum-time=1s
echo "Base limpa. Agora: poweroff, e no host: VBoxManage snapshot BASE-LINUX-v1 take v1"
poweroff
