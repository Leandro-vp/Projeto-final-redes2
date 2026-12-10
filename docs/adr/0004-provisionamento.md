# ADR 0004 — Provisionamento: agente HTTP no host com clones ligados

**Situação:** aceita · **Data:** 2026-12-08

## Contexto
O Incremento 3 pede desktops sob demanda. As VMs são criadas pelo VirtualBox do computador físico, fora do alcance do Debian.

## Decisão
Um agente Python (só biblioteca padrão) no host, escutando em 192.168.56.1:8765 na rede host-only, aceita apenas o IP 192.168.56.10 com token Bearer e executa `VBoxManage` com argumentos separados, só em VMs `LAB-*` marcadas `lab/gerenciada=1`. As instâncias são clones ligados do snapshot `v1` da `BASE-LINUX-v1`, personalizadas no primeiro boot por propriedades de convidado, com XFCE + xrdp e IP do Kea. O console decide cota (1 por usuário), capacidade (4 vCPU / 5 GiB, `CONSOLE_LAB_CAP_VCPU` e `CONSOLE_LAB_CAP_RAM_MB`) e dono, com admissão serializada no SQLite.

## Alternativas
- SSH do Debian para o host: exige servidor SSH no host (Windows) e shell amplo.
- vboxwebsrv (SOAP): pesado e expõe a API inteira.
- Clones completos: lentos e consomem disco.
- Proxmox/libvirt: exigiria trocar o hipervisor.

## Consequências
Provisionamento em minutos com pouco disco; a base não pode ser alterada sem nova versão; o host precisa manter o agente rodando.
