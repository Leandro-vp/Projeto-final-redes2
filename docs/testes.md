# Plano e resultados de testes

Ambiente: Debian 13 (console), Ubuntu (cliente), host Windows 11 Home (VirtualBox 7.2.16). Versão: tag `entrega-final-n2`. Capturas de tela: pasta `capturas-projeto` entregue junto do documento final.

| ID | Objetivo | Passos | Resultado esperado | Resultado | Evidência |
|---|---|---|---|---|---|
| T-BASE-01 | Serviços da N1 seguem funcionando | HTTP, FTP com hash, SMTP/IMAP, SSH | Tudo OK | OK: apache2, vsftpd, postfix, dovecot e ssh ativos no painel (Operar) em 10/12/2026 | verificacao.txt (Parte 1) |
| T-SEG-01 | Leitor não altera | leitor tenta POST /api/operar/acao/ | 403 + evento acesso.recusado | OK: HTTP 403 "Seu perfil não permite esta operação" | evidencias/T-SEG-01.txt |
| T-SEG-02 | Limite de login | 5 senhas erradas | 6ª tentativa bloqueada | OK: após 4 falhas o login do leitor1 passou a ser recusado por bloqueio temporário | evidencias/T-SEG-02.txt |
| T-SEG-03 | Recuperação do SSH | parar ssh pelo painel | volta em ≤ 90 s | OK: ssh voltou a `active` | evidencias/T-SEG-03.txt |
| T-AUD-01 | Trilha de auditoria | reiniciar Apache | 2 eventos com mesma correlação | OK: eventos solicitada/sucesso com a mesma correlação | evidencias/T-AUD-01.txt |
| T-AUD-02 | Imutabilidade | `UPDATE` no SQLite | recusado pelo trigger | OK: `IntegrityError: auditoria imutavel` | evidencias/T-AUD-02.txt |
| T-DNS-01 | Registro novo resolve | criar `teste` A .30; `dig`; `getent` no Ubuntu | resposta 192.168.100.30, serial novo | OK: resolve 192.168.100.30, serial 2026120501 | evidencias/T-DNS-01.txt |
| T-DNS-02 | Erro e restauração | consultar `inexistente`; valor inválido; restaurar versão | NXDOMAIN; recusa; versão volta | OK: NXDOMAIN, valor inválido recusado, versão restaurada (serial 2026120505) | evidencias/T-DNS-02.txt |
| T-DHCP-01 | Reserva | criar reserva; `nmcli con up` | IP reservado | OK: Ubuntu (08:00:27:01:54:39) recebe a reserva 192.168.100.20 | evidencias/T-DHCP-01.txt |
| T-DHCP-02 | Entrega correta | tcpdump DORA | IP, máscara, DNS corretos | OK: DORA completo capturado | evidencias/T-DHCP-02-tcpdump.txt |
| T-VDI-01 | Provisionar | solicitar pequeno | disponível em < 10 min | OK: perfil pequeno (768 MiB) pronto em 67,4 s | evidencias/medicoes-lab.txt |
| T-VDI-02 | Acesso | RDP do Ubuntu | desktop XFCE | Sem evidência registrada nesta entrega | — |
| T-VDI-03 | Cota/capacidade | 2º pedido | recusado sem VM | Sem evidência registrada nesta entrega | — |
| T-VDI-04 | Ciclo de vida | desligar, iniciar, excluir; reconciliar | estados coerentes | OK: LAB-operador1-2 running, pronta, IP 192.168.100.100 | evidencias/T-VDI-04.txt |
| T-EXT-01 | Publicar e consumir | painel → consumidor Ubuntu | mensagem recebida + auditoria | OK: 6/6 recebidas; 10 retidas com o consumidor parado e entregues ao religar; 2 de 6 com nack em pedidos.dlq; kill -9 com 50 sem perda (4 reentregues) | evidencias/T-EXT-01.txt; capturas fase-5 01 a 06 |
| T-EXT-02 | Falha controlada | revogar consumidor | ACCESS_REFUSED, diagnóstico, recriar, volta | OK: após revogar, `PLAIN login refused ... invalid credentials`; recriado volta a consumir; parar/iniciar o broker pelo painel e o consumidor reconecta sozinho | evidencias/T-EXT-02.txt; capturas fase-5 07 a 10 |
| T-DEP-01 | Clone limpo | seguir docs/implantacao.md | saúde OK | Não executado (sem VM limpa para o clone) | — |
| AUTO | Testes automatizados | `manage test painel.tests_final` | 17 testes OK | OK: 17/17 testes passaram (Ran 17 tests, OK) em 10/12/2026 | evidencias/AUTO-tests_final.txt |

## Experimento de carga
| Cenário | Vazão fim a fim (msg/s) | p50 / p95 (ms) | Perdidas | Repetidas | Memória (MiB) |
|---|---|---|---|---|---|
| A (classic, durável=não, persistente=não, confirms=não, prefetch=50) | 509.3 (envio 510.1) | 43.74 / 134.84 | 0 de 10000 | 0 (redelivered 0) | n/d |
| B (classic, durável=sim, persistente=sim, confirms=sim, prefetch=50) | 54.8 (envio 54.8) | 6.57 / 32.15 | 0 de 10000 | 0 (redelivered 0) | n/d |
| C (quorum, durável=sim, persistente=sim, confirms=sim, prefetch=50) | 17.4 (envio 17.4) | 45.58 / 126.96 | 0 de 10000 | 0 (redelivered 0) | n/d |
| C1 (quorum, durável=sim, persistente=sim, confirms=sim, prefetch=1) | 12.2 (envio 12.2) | 123.99 / 402.8 | 0 de 10000 | 0 (redelivered 0) | n/d |

Conclusão sobre a hipótese: confirmada. Com 10.000 mensagens de 1 KiB, cada garantia de durabilidade custa vazão: A (clássica, sem persistência nem confirms) é o teto; B (durável, persistente, com confirms) e C (quorum) pagam pelo fsync e pelas confirmações; C1 (quorum com prefetch 1) é o mais lento porque o consumidor só recebe a próxima mensagem depois do ack. Em nenhum cenário houve perda ou duplicação. Memória por cenário não foi registrada (n/d); o broker ficou em ~80 MiB de 790 MiB de limite, sem alarmes. Resultados completos (p99, máximo, instante) em Mensageria > Experimento de carga e em evidencias/carga.txt.
