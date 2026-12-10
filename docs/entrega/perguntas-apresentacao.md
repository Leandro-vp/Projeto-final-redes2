# Perguntas prováveis na apresentação (com respostas curtas)

## Arquitetura
1. **Por que o painel não executa comandos direto no servidor?** O backend roda sem privilégio (usuário `console`). Operações privilegiadas passam por SSH com chave para a conta `consolesvc`, cujo ForceCommand é o `console-gateway`; ele aceita só operações nomeadas e chama wrappers root por `sudo -n`. Argumentos são validados no backend, no gateway e no wrapper (ADR 0001).
2. **Para que serve o executor separado?** O gunicorn só registra a tarefa (com chave de idempotência); o `console-executor` executa, mede a duração, confere o resultado e reconcilia na partida. Assim uma requisição HTTP nunca fica presa esperando um serviço.
3. **O que acontece se a operação der timeout?** A tarefa vira "resultado desconhecido" e o estado real é consultado antes de qualquer nova tentativa, para não repetir uma ação que talvez já tenha ocorrido.
4. **E se o usuário clicar duas vezes?** A chave de idempotência é única no banco e um recurso não aceita duas tarefas concorrentes; o segundo clique devolve a mesma tarefa.
5. **Por que SQLite?** Um único servidor com 1 vCPU e 2 GiB, poucos usuários; SQLite dispensa outro serviço e permite gatilhos para a auditoria imutável. Para muitos usuários simultâneos, PostgreSQL seria o próximo passo.
6. **O que é seu e o que é pronto?** Backend, regras de acesso, gateway, wrappers, agente do VirtualBox, clientes do RabbitMQ e telas são próprios. Django, BIND, Kea, VirtualBox e RabbitMQ são as bases; nenhum painel de terceiros foi embutido.

## Segurança e auditoria
7. **Esconder o botão basta para o leitor?** Não. Toda rota verifica o perfil no backend; o T-SEG-01 mandou um POST direto como leitor e recebeu 403, registrado como `acesso.recusado`.
8. **Como funciona o bloqueio de login?** 5 falhas em 15 min bloqueiam por 15 min, contando na própria auditoria. O teste automatizado achou e corrigiu um defeito: a tela escondia a mensagem de bloqueio.
9. **A auditoria é realmente imutável?** O modelo recusa update e delete, e gatilhos no SQLite (`auditoria_sem_update`, `auditoria_sem_delete`) barram até SQL direto (T-AUD-02). Limite declarado: o root do servidor ainda pode trocar o arquivo do banco.
10. **Onde ficam as senhas e tokens?** Em `/etc/console/console.env` (root:console 640) e no `agente.env` do host, fora do Git. Senha do desktop cifrada com Fernet; senhas do RabbitMQ mostradas uma vez e não gravadas; a auditoria remove campos sensíveis.
11. **Se o painel parar o SSH, como ele volta?** Antes de parar, o wrapper arma um timer local de 90 s que religa o SSH sem depender do painel (T-SEG-03). Contingência: console da VM.
12. **Por que HTTP e não HTTPS?** Limitação declarada: o gunicorn serve HTTP na 8000, só na rede interna `lab`. Há CSRF e cookie HttpOnly/SameSite, mas sem TLS. O HTTPS na 8443 com proxy e certificado da CA interna é o próximo passo.

## DNS (BIND 9)
13. **Como uma alteração vira zona ativa?** O banco é a fonte; o console gera a zona inteira com serial AAAAMMDDnn, o wrapper valida com `named-checkzone`, faz backup, instala e roda `rndc reload`; o executor confere o serial com `dig`.
14. **E se a zona for inválida?** Nada é substituído; o banco é ressincronizado com a última versão aplicada (teste automatizado `zona_recusada_ressincroniza_banco`).
15. **Como provou que o Ubuntu usa o DNS e não o /etc/hosts?** Removi as entradas (cópia em `~/hosts.antes-dns`); `grep -c empresa.test /etc/hosts` dá 0 e `getent`, `dig` (A, MX, PTR) e `curl http://site.empresa.test` funcionam.
16. **O BIND é resolvedor aberto?** Não: escuta só em 127.0.0.1 e 192.168.100.10, recursão só para a rede `lab`, sem transferência de zona.
17. **Por que BIND e não dnsmasq?** Ferramentas de validação (`named-checkzone`), zona reversa e controle por `rndc` (ADR 0002).

## DHCP (Kea)
18. **Qual a diferença entre reserva e concessão?** Reserva é a regra MAC → IP; concessão é o empréstimo ativo com prazo (3600 s). Remover a reserva não revoga a concessão até a renovação.
19. **Como garantiu que não havia dois servidores DHCP?** Removi o DHCP do VirtualBox na rede `lab` antes de ligar o Kea, que escuta só na enp0s8. O tcpdump do T-DHCP-02 mostra o ACK vindo de 192.168.100.10.
20. **Por que não entrega gateway?** O Debian não roteia a rede `lab` para fora; os clientes só precisam dos serviços internos.
21. **Por que o console gera o arquivo inteiro do Kea?** O hook `host_cmds` não é livre no Kea 2.6; o console gera `kea-dhcp4.conf`, valida com `kea-dhcp4 -t` e recarrega pelo socket. Concessões são lidas pelo `lease_cmds` (ADR 0003).
22. **E se a migração do Ubuntu para DHCP desse errado?** Foi feita com o console da VM aberto, a configuração estática ficou registrada e há script de reversão.

## Laboratório virtual
23. **Como o Debian cria VMs no Windows?** Por um agente Python no host (192.168.56.1:8765, rede host-only), que só aceita o IP do Debian com token e só mexe em VMs `LAB-*` marcadas como gerenciadas (ADR 0004).
24. **Por que clones ligados?** Criam em segundos e gastam pouco disco, a partir do snapshot `v1` da `BASE-LINUX-v1`, que nunca é ligada de novo.
25. **Quando o desktop é considerado pronto?** Só quando o primeiro boot sinaliza `/lab/pronto=1`, o IP é conhecido e a porta 3389 responde a partir do Debian. Tempos medidos: 67,4 s (pequeno), 72,7 s (médio).
26. **Como evita estourar a máquina?** Cota de 1 desktop por usuário e capacidade de 2 vCPU / 1536 MiB, reservadas numa transação serializada antes de clonar. A auditoria mostra as duas recusas (T-VDI-02).
27. **Cada clone é único?** Sim: o serviço de primeiro boot troca hostname, machine-id, chaves SSH e cria o usuário do dono; o MAC é novo e o IP vem do Kea.
28. **E se o agente cair no meio de uma criação? (T-VDI-03)** Parcial: houve uma falha real do VBoxManage (502) em LAB-operador1-1; a tarefa ficou em falha, a instância parcial foi excluída e duas reconciliações não acharam órfãs. Não fiz uma interrupção planejada no meio da clonagem.
29. **E o acesso RDP?** A prontidão confere a porta 3389, mas não há captura de uma sessão gráfica aberta pelo Ubuntu; na demonstração abro pelo Remmina.
30. **Isso serve para o Campus Acopiara?** Como protótipo: o modelo (catálogo, cota, capacidade, desktops descartáveis) escala com um servidor mais forte; aqui foi um host de 7,8 GiB, um desktop pequeno por vez.

## Mensageria (RabbitMQ, Opção 20)
31. **Que problema a fila resolve?** Pedidos trocados por chamada direta se perdem quando o destino cai; a fila durável guarda até o consumidor voltar (T-EXT-01: 10 mensagens retidas e entregues ao religar).
32. **Por que fila quorum?** Durável e com `x-delivery-limit`; com um só nó não há réplicas (limitação), mas o comportamento e o custo do protocolo foram medidos.
33. **Para que a DLQ?** Mensagens rejeitadas ou que estouram 3 entregas vão para `pedidos.dlq` em vez de travar a fila: 2 de 6 no teste.
34. **E se o consumidor morrer no meio?** No `kill -9`, 4 mensagens em voo voltaram com `redelivered=True`; 50 de 50 processadas, nenhuma perdida, e o consumidor é idempotente por `message_id`.
35. **O que o teste de falha controlada mostrou? (T-EXT-02)** Revogar o usuário causou "PLAIN login refused" no log do broker; recriar pelo painel restaurou o consumo; reiniciar o broker pelo painel fez o consumidor reconectar sozinho.
36. **O que concluiu do experimento de carga?** Hipótese confirmada: 509 msg/s (A, transitória), 54,8 (B, durável), 17,4 (C, quorum), 12,2 (C1, prefetch 1), com 0 perdidas e 0 repetidas em 10.000. Durabilidade custa vazão, mas não perde mensagem confirmada.
37. **Por que não Kafka?** JVM e partições são pesadas para uma VM de 2 GiB e Kafka não tem ack individual por mensagem nem DLQ nativa (ADR 0005).

## Testes, entrega e limitações
38. **Como os testes estão organizados?** 17 testes automatizados (validação, autorização, idempotência, adaptadores) e 19 roteiros contra os serviços reais, com evidência por arquivo e captura: 18 aprovados, 1 parcial (T-VDI-03).
39. **Outra pessoa consegue implantar?** `docs/implantacao.md`; o T-DEP-01 clonou a tag em pasta limpa, migrou um banco novo e passou os 17 testes. A reinstalação de wrappers e systemd não foi repetida numa VM nova.
40. **Qual versão está sendo avaliada?** Tag `entrega-final-n2` (commit `65429bc` no GitHub), documentos em `docs/` e `docs/entrega/`.
41. **O que faria a seguir?** HTTPS na 8443, captura e teste da sessão RDP, interrupção planejada do agente, RabbitMQ com 3 nós e mais capacidade de host para o laboratório.
