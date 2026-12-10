# Matriz de rastreabilidade

| Requisito | Componente | Teste | Evidência | Commit / tag |
|---|---|---|---|---|
| RF-01 | painel/tarefas.py, executor.py, console-executor.service | tests_final.CicloDeVida | evidencias/T-AUD-01.txt | b5bf3b9 |
| RF-02 | ciclo_vida.py, console-servico, operar.html | T-BASE, tests_final.CicloDeVida | evidencias/T-AUD-01.txt (iniciar/parar apache2) | b5bf3b9 |
| RF-03 | console-config, ciclo_vida.py | tests_final.CicloDeVida | tests_final (AUTO) | b5bf3b9 |
| RF-04 | console-servico (systemd-run) | manual com console da VM aberto | evidencias/T-SEG-03.txt | b5bf3b9 |
| RF-05 | auditoria.py, permissoes.py, seguranca.py | tests_final.AutorizacaoEAuditoria, T-AUD | evidencias/T-AUD-01.txt, T-AUD-02.txt | fc498e0 (Parte 1), b5bf3b9 |
| RF-06 | seguranca.py | tests_final.AutorizacaoEAuditoria, T-SEG | evidencias/T-SEG-01.txt, T-SEG-02.txt, T-SEG-03.txt | b5bf3b9 |
| RF-10 | dns.py, console-dns, dns.html | tests_final.DNS, T-DNS-01, T-DNS-02 | evidencias/T-DNS-01.txt, T-DNS-02.txt | c1bc8a1, 664de15 |
| RF-20 | dhcp.py, console-dhcp, dhcp.html | tests_final.DHCP, T-DHCP-01, T-DHCP-02 | evidencias/T-DHCP-01.txt, T-DHCP-02-tcpdump.txt | 1825864, 44932fa, 5698d8b |
| RF-30/31 | laboratorio.py, agente_vbox.py, base-lab/ | tests_final.Laboratorio, T-VDI-01..04 | evidencias/medicoes-lab.txt, T-VDI-02.txt, T-VDI-04.txt, auditoria-laboratorio.txt | 5b28bdb |
| RF-40..42 | mensageria.py, mq_carga.py, clientes/ | T-EXT-01, T-EXT-02, carga | evidencias/T-EXT-01.txt, T-EXT-02.txt, carga.txt | 4ddcf3e, 6fa9f59, entrega-final-n2 |

| RNF-05 | docs/implantacao.md | T-DEP-01 | evidencias/T-DEP-01.txt | entrega-final-n2 |

## Pendências
- T-VDI-02 (cota/capacidade): evidencias/T-VDI-02.txt. T-VDI-03 (falha do agente): parcial, evidencias/auditoria-laboratorio.txt. Sessão RDP gráfica sem captura (a prontidão confere a porta 3389).
- T-DEP-01: executado em cópia isolada da tag no Debian (evidencias/T-DEP-01.txt); reinstalação de wrappers/systemd não repetida em VM nova.
- HTTPS na 8443: o console roda em HTTP na 8000 (gunicorn), só na rede `lab`.
- Memória por cenário no experimento de carga não foi medida (n/d).
