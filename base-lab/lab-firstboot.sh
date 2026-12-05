#!/bin/bash
# F4.3 - /usr/local/sbin/lab-firstboot  (dentro da imagem-base; roda UMA vez em cada clone)
# Lê as propriedades de convidado gravadas pelo agente e personaliza a instância:
# hostname, machine-id, chaves SSH do host e o usuário do dono com senha própria.
set -eu
P=/usr/bin/VBoxControl
ler() { $P --nologo guestproperty get "$1" 2>/dev/null | sed -n 's/^Value: //p'; }
for i in $(seq 1 30); do                       # espera o serviço de convidado responder
  nome=$(ler /lab/hostname); [ -n "$nome" ] && break; sleep 2
done
dono=$(ler /lab/usuario); senha=$(ler /lab/senha)
[[ "${nome:-}" =~ ^lab-[a-z0-9-]{1,40}$ ]] || { echo "hostname ausente/inválido"; exit 1; }
[[ "${dono:-}" =~ ^[a-z][a-z0-9_]{0,30}$ ]] || { echo "usuário inválido"; exit 1; }
[[ "${senha:-}" =~ ^[A-Za-z0-9]{12,64}$ ]] || { echo "senha inválida"; exit 1; }

hostnamectl set-hostname "$nome"
sed -i "s/^127\.0\.1\.1.*/127.0.1.1\t$nome/" /etc/hosts
[ -s /etc/machine-id ] || systemd-machine-id-setup
rm -f /etc/ssh/ssh_host_* && ssh-keygen -A >/dev/null 2>&1 || true
id "$dono" >/dev/null 2>&1 || useradd -m -s /bin/bash "$dono"
printf '%s:%s\n' "$dono" "$senha" | chpasswd
$P guestproperty delete /lab/senha
systemctl restart xrdp
$P guestproperty set /lab/pronto 1
touch /var/lib/lab-firstboot.done
echo "instância $nome personalizada para $dono"
