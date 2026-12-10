<!-- F6.2 - docs/rastreabilidade.md. Preencha commit/tag ao fechar cada fase. -->
# Matriz de rastreabilidade

| Requisito | Componente | Teste | Evidência | Commit / tag |
|---|---|---|---|---|
| RF-01 | painel/tarefas.py, executor.py, console-executor.service | tests_final.CicloDeVida | evidencias/T-AUD-01.txt | |
| RF-02 | ciclo_vida.py, console-servico, operar.html | T-BASE, tests_final.CicloDeVida | evidencias/T-BASE-*.txt | |
| RF-03 | console-config, ciclo_vida.py | tests_final.CicloDeVida | | |
| RF-04 | console-servico (systemd-run) | manual com console da VM aberto | evidencias/T-SEG-ssh.txt | |
| RF-05 | auditoria.py, permissoes.py, seguranca.py | tests_final.AutorizacaoEAuditoria, T-AUD | | |
| RF-06 | seguranca.py | tests_final.AutorizacaoEAuditoria, T-SEG | | |
| RF-10 | dns.py, console-dns, dns.html | tests_final.DNS, T-DNS-01, T-DNS-02 | | |
| RF-20 | dhcp.py, console-dhcp, dhcp.html | tests_final.DHCP, T-DHCP-01, T-DHCP-02 | | |
| RF-30/31 | laboratorio.py, agente_vbox.py, base-lab/ | tests_final.Laboratorio, T-VDI-01..04 | | |
| RF-40..42 | mensageria.py, mq_carga.py, clientes/ | T-EXT-01, T-EXT-02, carga | | |

## Pendências
- <liste aqui o que ficou parcial e por quê>
