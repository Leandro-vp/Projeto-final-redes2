<!-- F6.2 - docs/testes.md. Preencha Resultado e Evidência a cada execução. -->
# Plano e resultados de testes

Ambiente: Debian 13 (console), Ubuntu (cliente), host <SO>. Versão: <commit>.

| ID | Objetivo | Passos | Resultado esperado | Resultado | Evidência |
|---|---|---|---|---|---|
| T-BASE-01 | Serviços da N1 seguem funcionando | HTTP, FTP com hash, SMTP/IMAP, SSH | Tudo OK | | evidencias/T-BASE-01.txt |
| T-SEG-01 | Leitor não altera | leitor tenta POST /api/operar/acao/ | 403 + evento acesso.recusado | | |
| T-SEG-02 | Limite de login | 5 senhas erradas | 6ª tentativa bloqueada | | |
| T-SEG-03 | Recuperação do SSH | parar ssh pelo painel | volta em ≤ 90 s | | |
| T-AUD-01 | Trilha de auditoria | reiniciar Apache | 2 eventos com mesma correlação | | |
| T-AUD-02 | Imutabilidade | `UPDATE` no SQLite | recusado pelo trigger | | |
| T-DNS-01 | Registro novo resolve | criar `teste` A .30; `dig`; `getent` no Ubuntu | resposta 192.168.100.30, serial novo | | |
| T-DNS-02 | Erro e restauração | consultar `inexistente`; valor inválido; restaurar versão | NXDOMAIN; recusa; versão volta | | |
| T-DHCP-01 | Reserva | criar reserva; `nmcli con up` | IP reservado | | |
| T-DHCP-02 | Entrega correta | tcpdump DORA | IP, máscara, DNS corretos | | |
| T-VDI-01 | Provisionar | solicitar pequeno | disponível em < 10 min | | |
| T-VDI-02 | Acesso | RDP do Ubuntu | desktop XFCE | | |
| T-VDI-03 | Cota/capacidade | 2º pedido | recusado sem VM | | |
| T-VDI-04 | Ciclo de vida | desligar, iniciar, excluir; reconciliar | estados coerentes | | |
| T-EXT-01 | Publicar e consumir | painel → consumidor Ubuntu | mensagem recebida + auditoria | | |
| T-EXT-02 | Falha controlada | revogar consumidor | ACCESS_REFUSED, diagnóstico, recriar, volta | | |
| T-DEP-01 | Clone limpo | seguir docs/implantacao.md | saúde OK | | |
| AUTO | Testes automatizados | `manage test painel.tests_final` | 17 testes OK | | |

## Experimento de carga
| Cenário | Vazão (msg/s) | p50 / p95 (ms) | Perdidas | Repetidas | Memória (MiB) |
|---|---|---|---|---|---|
| A | | | | | |
| B | | | | | |
| C | | | | | |
| C1 | | | | | |

Conclusão sobre a hipótese: <...>
