# Roteiro da demonstração (até 10 minutos)

**Projeto:** Console integrado e serviços de rede · Redes de Computadores II · N2
**Versão demonstrada:** tag `entrega-final-n2` · commit `65429bcfe47c166677db110d333ac1aaf22b6cb5`
**Repositório:** https://github.com/Leandro-vp/Projeto-final-redes2

## Antes de começar (fora do tempo)
1. No host Windows: conferir que a Tarefa Agendada `AgenteVBoxConsoleN2` está em execução (`Get-ScheduledTask AgenteVBoxConsoleN2`).
2. Ligar as VMs `lab` (Debian) e `lab2` (Ubuntu). **Nunca ligar a `BASE-LINUX-v1`.**
3. No Debian: `sudo systemctl status console console-executor named kea-dhcp4-server rabbitmq-server --no-pager` (todos ativos).
4. No Ubuntu, abrir:
   - navegador em `http://192.168.100.10:8000`, uma janela logada como `admin` e outra (privativa) como `operador1`;
   - um terminal em `~/mq` com o consumidor rodando: `python3 -u consumidor.py`;
   - um segundo terminal livre para `dig`, `ip` e `nmcli`.
5. Ter aberto: este roteiro, os slides (`docs/entrega/slides-apresentacao.pdf`) e o GitHub na tag.
6. Conferir que não há desktop LAB ativo (Laboratório → Minhas instâncias vazio), para a cota não recusar o pedido da demonstração.
7. Nenhuma senha aparece na tela, nos slides ou no repositório.

## Linha do tempo

| Tempo | Parte (seção 13) | Ação | O que falar |
|---|---|---|---|
| 0:00–0:30 | Preparo | Janela `operador1` → Laboratório → solicitar o perfil **pequeno**. | "Vou pedir um desktop agora; a criação leva cerca de 70 s e corre enquanto apresento." |
| 0:30–1:30 | Problema, arquitetura, campus (1 min) | Slides 2 e 3. | Problema dos comandos manuais; navegador → Django → executor → gateway/agente/RabbitMQ; autorização no backend; aplicação no Campus Acopiara (desktops sob demanda para estações leves, protótipo). |
| 1:30–2:40 | DNS (1 min) | `admin` → DNS → criar `demo` A `192.168.100.40` → aplicar. Mostrar o serial novo. No Ubuntu: `dig @192.168.100.10 demo.empresa.test +noall +answer` e `dig inexistente.empresa.test \| grep status` (NXDOMAIN). Remover `demo`. | O banco é a fonte; o console gera a zona, valida com `named-checkzone`, recarrega e confere o serial. Entrada inválida não troca a zona ativa. |
| 2:40–3:30 | DHCP (1 min) | DHCP → concessão do Ubuntu (.20, origem reserva). No Ubuntu: `ip -br addr` e `nmcli device show enp0s3 \| grep IP4`. | Kea só na rede interna; faixa .100–.150; reserva ≠ concessão; o tcpdump do T-DHCP-02 mostra o ACK vindo do .10. |
| 3:30–6:30 | Laboratório (3 min) | Voltar à janela `operador1`: estados solicitada → em criação → iniciando → disponível; perfil, IP e UUID. No Ubuntu, abrir o Remmina (RDP) para o IP mostrado; no desktop: `hostnamectl; nproc; free -m`. Pedir um 2º desktop → **recusa por cota**. Excluir a instância. | Admissão serializada (cota 1 por usuário, capacidade 2 vCPU/1536 MiB); prontidão só com sinal do primeiro boot + IP + porta 3389; clone ligado do snapshot v1; exclusão remove o disco. |
| 6:30–8:30 | Serviço exclusivo (2 min) | Mensageria → publicar uma mensagem em `pedidos.ex` → mostrar o consumidor recebendo no terminal. Mostrar `pedidos.dlq` e as filas. Abrir o experimento de carga (gráfico). | Opção 20: fila quorum durável com DLQ; consumidor idempotente; T-EXT-01 (kill -9 sem perda) e T-EXT-02 (revogar/recriar usuário). Carga: 509 → 55 → 17 → 12 msg/s, 0 perdidas em 10.000. |
| 8:30–9:30 | Autorização, auditoria, recuperação (1 min) | Auditoria filtrada por resultado "recusado" (leitor 403, bloqueio de login, cota, capacidade). Abrir uma tarefa e mostrar a correlação. | Auditoria imutável (gatilhos no SQLite); operador só vê as próprias ações; SSH parado pelo painel volta em 90 s por timer local. |
| 9:30–10:00 | Repositório e limites (1 min) | GitHub: tag `entrega-final-n2`, `docs/`, `evidencias/`, `docs/entrega/documento-final.pdf`. Slide 6. | Concluído vs limitações: HTTP 8000 (HTTPS previsto), um host, um nó RabbitMQ, RDP sem captura, T-VDI-03 parcial. |

## Plano B
- **Desktop demora ou falha:** mostrar o estado real da tarefa e o detalhe de erro; abrir a Auditoria filtrada por `lab.` com a trilha de LAB-operador1-2 e LAB-operador1-3 (08/12) e a Figura 15/16 do documento.
- **RDP não abre:** mostrar que a prontidão conferiu a porta 3389 (detalhe da tarefa) e seguir.
- **Consumidor não recebe:** `systemctl status rabbitmq-server` no Debian; mostrar as capturas da Fase 5 no documento (Figuras 18–22).
- **Rede do Ubuntu:** `nmcli connection up` na conexão da enp0s3; reversão documentada em `infra/ubuntu/`.

## Perguntas prováveis
- **Como o painel religa um SSH parado?** O wrapper arma `console-ssh-recupera.timer` antes de parar; em 90 s o systemd religa o SSH sem depender do painel.
- **Por que não é um painel pronto?** Backend, regras de acesso, wrappers, agente e fluxos são próprios; nenhum painel de terceiros é embutido.
- **Reserva e concessão são a mesma coisa?** Não: reserva é a regra MAC → IP; concessão é o empréstimo ativo.
- **VM ligada já é desktop disponível?** Não: só após o sinal do primeiro boot, o IP e a porta 3389 respondendo.
- **E se dois pedidos chegarem juntos?** A admissão roda em transação serializada e cada pedido tem identificador de operação: não há clone duplicado nem reserva acima do limite.
