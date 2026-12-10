<!-- F6.2 - docs/requisitos.md. Situação: Implementado | Parcial | Pendente -->
# Requisitos

## Requisitos funcionais
| ID | Requisito | Prioridade | Critério de aceitação | Situação |
|---|---|---|---|---|
| RF-01 | Operações privilegiadas viram tarefas persistidas com estado, duração e erro | Alta | Tarefa aparece em /tarefas/ com estado final após reiniciar o backend | Implementado |
| RF-02 | Iniciar, parar e reiniciar os serviços base, DNS, DHCP e RabbitMQ | Alta | Ação pelo painel muda o estado consultado em seguida | |
| RF-03 | Uma configuração validada por serviço base, com restauração | Alta | Valor fora da faixa recusado; restaurar volta o valor anterior | |
| RF-04 | Recuperação armada do SSH ao parar o serviço | Alta | SSH volta sozinho em até 90 s | |
| RF-05 | Auditoria de login, logout, recusa, consulta e alteração | Alta | Evento visível em /auditoria/ e impossível de editar | |
| RF-06 | Limite de tentativas de login e expiração da sessão | Alta | 5 falhas bloqueiam 15 min; 15 min parado expira | |
| RF-10 | DNS: criar, alterar, remover e restaurar registros A, CNAME, MX, TXT | Alta | T-DNS-01 e T-DNS-02 | |
| RF-20 | DHCP: listar concessões e gerenciar reservas | Alta | T-DHCP-01 e T-DHCP-02 | |
| RF-30 | Laboratório: solicitar, acompanhar, acessar, desligar e excluir desktop | Alta | T-VDI-01 a T-VDI-04 | |
| RF-31 | Cota por usuário e capacidade do host | Alta | Pedido acima da cota recusado sem criar VM | |
| RF-40 | Mensageria: filas, usuários de aplicação, publicar e espiar | Alta | T-EXT-01 | |
| RF-41 | Falha controlada da mensageria com diagnóstico | Alta | T-EXT-02 | |
| RF-42 | Experimento de carga com comparação de cenários | Média | Tabela e gráfico preenchidos | |

## Requisitos não funcionais
| ID | Requisito | Critério | Situação |
|---|---|---|---|
| RNF-01 | Nenhum shell ou comando livre a partir do painel | Gateway só aceita operações nomeadas | |
| RNF-02 | Segredos fora do Git | `git grep` sem senhas e tokens | |
| RNF-03 | Atualização de estado em até 5 s | Polling medido | |
| RNF-04 | Tarefas idempotentes | Clique repetido não duplica | |
| RNF-05 | Implantação reproduzível a partir de clone limpo | T-DEP | |

## Casos de uso
- **UC-01 Operar serviço:** operador escolhe serviço e ação, confirma, acompanha a tarefa, vê o novo estado.
- **UC-02 Alterar DNS:** administrador cria registro, o console gera a zona, valida, aplica e confere o serial.
- **UC-03 Reservar IP:** administrador cria reserva, o console gera a configuração do Kea e recarrega.
- **UC-04 Usar desktop:** usuário solicita, espera ficar disponível, conecta por RDP do Ubuntu, desliga e exclui.
- **UC-05 Publicar mensagem:** operador publica no painel e o consumidor no Ubuntu recebe.
- **UC-06 Auditar:** administrador filtra eventos por usuário, ação e período.
- **UC-07 Recuperar:** após falha (SSH parado, zona recusada, broker parado), o console mostra o diagnóstico e o caminho de volta.
