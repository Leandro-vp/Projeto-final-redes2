#!/bin/bash
# F4.3 - Executar DENTRO da VM BASE-LINUX-v1 (Debian 13 recém-instalado), como root:
#   sudo bash preparar_base.sh
# Instala desktop XFCE + xrdp, Guest Additions (para as propriedades de convidado) e o first-boot.
# Antes: no VirtualBox, menu Dispositivos > Inserir imagem de CD dos Adicionais para Convidado.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y xfce4 xfce4-terminal xrdp dbus-x11 firefox-esr mousepad \
    build-essential dkms "linux-headers-$(uname -r)" bzip2
adduser xrdp ssl-cert
echo "xfce4-session" > /etc/skel/.xsession
systemctl enable xrdp

# Guest Additions a partir do CD inserido pelo VirtualBox
mkdir -p /mnt/cdrom
mount /dev/cdrom /mnt/cdrom 2>/dev/null || mount /dev/sr0 /mnt/cdrom
sh /mnt/cdrom/VBoxLinuxAdditions.run --nox11 || true   # retorna 2 se não houver X no momento; é normal
umount /mnt/cdrom || true
command -v VBoxControl >/dev/null || { echo "Guest Additions NÃO instalados"; exit 1; }

# First-boot: personaliza cada clone uma única vez
install -m 755 lab-firstboot.sh /usr/local/sbin/lab-firstboot
install -m 644 lab-firstboot.service /etc/systemd/system/lab-firstboot.service
systemctl daemon-reload
systemctl enable lab-firstboot.service
echo "Base preparada. Teste o RDP e depois rode finalizar_base.sh"
