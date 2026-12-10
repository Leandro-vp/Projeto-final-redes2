<!-- F6.2 - docs/adr/0001-comunicacao-remota.md -->
# ADR 0001 — Operações privilegiadas por SSH com ForceCommand e wrappers

**Situação:** aceita · **Data:** <data>

## Contexto
O backend roda sem privilégios (usuário `console`) e precisa reiniciar serviços, trocar configurações e aplicar zonas DNS e configuração DHCP.

## Decisão
Manter o desenho da Parte 1: conta técnica `consolesvc` com chave SSH e `ForceCommand /usr/local/sbin/console-gateway`. O gateway aceita só operações nomeadas com número fixo de argumentos e chama, por `sudo -n`, um wrapper root por domínio (`console-servico`, `console-config`, `console-dns`, `console-dhcp`), que valida de novo. Conteúdos grandes (zona, JSON do Kea) vão pelo stdin, nunca por caminho informado pelo usuário. Toda operação vira tarefa do executor.

## Alternativas
- Dar sudo ao usuário `console`: superfície grande, sem fronteira de rede. Recusada.
- Agente HTTP próprio no Debian: mais código para autenticar e manter. Recusada.
- Ansible: pesado para o escopo e ainda exigiria privilégio amplo.

## Consequências
Cada novo módulo exige uma operação no gateway, um wrapper e uma linha no sudoers; em troca, o painel nunca executa comando livre e cada passo é auditável.
