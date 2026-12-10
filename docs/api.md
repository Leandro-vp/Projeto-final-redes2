<!-- F6.2 - docs/api.md -->
# Contrato da API

Todas as rotas exigem sessão autenticada; POST exige CSRF. Respostas JSON. Erros: `{"erro": "<mensagem>", "codigo": "<codigo>"}`.
Códigos: 400 validação, 401 sem sessão, 403 sem permissão, 404 inexistente, 409 conflito (tarefa ativa no mesmo recurso), 502 serviço remoto indisponível.
Operações que alteram algo devolvem **202** com `{"tarefa": {...}}`; acompanhe em `GET /api/tarefas/<id>/`. Envie `chave` (idempotência): repetir a mesma chave devolve a mesma tarefa.

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | /api/tarefas/ , /api/tarefas/<id>/ | autenticado | Lista e detalhe de tarefas |
| GET | /api/auditoria/?usuario=&acao=&recurso=&de=&ate=&pagina= | ver auditoria | Eventos paginados |
| GET | /api/operar/estados/ | autenticado | Estado dos serviços operáveis |
| POST | /api/operar/acao/ `{servico, acao, chave}` | operar_servicos | start/stop/restart |
| GET/POST | /api/config/<servico>/ , /definir/ `{valor}`, /restaurar/ | alterar_config | Configuração básica |
| GET | /api/dns/estado/, /registros/, /versoes/, /consultar/?nome=&tipo= | autenticado | DNS |
| POST | /api/dns/salvar/, /remover/, /restaurar/ | alterar_dns | Alterações DNS |
| GET | /api/dhcp/estado/, /concessoes/, /reservas/, /versoes/ | autenticado | DHCP |
| POST | /api/dhcp/salvar/, /remover/, /restaurar/ | alterar_dhcp | Reservas |
| GET | /api/lab/catalogo/, /instancias/, /indicadores/ | usar_laboratorio | Laboratório |
| POST | /api/lab/solicitar/, /iniciar/, /desligar/, /excluir/ | usar_laboratorio (dono) | Instâncias |
| POST | /api/lab/reconciliar/ | administrar_laboratorio | Reconciliação |
| GET | /api/mq/estado/, /usuarios/, /versoes/, /experimentos/ | autenticado | Mensageria |
| POST | /api/mq/publicar/, /espiar/ | operar_mq | Mensagens de teste |
| POST | /api/mq/topologia/, /filas/criar/, /filas/remover/, /filas/esvaziar/, /usuarios/criar/, /usuarios/revogar/, /restaurar/, /carga/ | administrar_mq | Administração |

## Contrato do gateway SSH (conta consolesvc)
`identificar` · `hostname-ler` · `hostname-definir NOME` · `servico start|stop|restart UNIDADE` · `config-ler SERVICO` ·
`config-definir SERVICO VALOR` · `config-restaurar SERVICO` · `dns-aplicar ZONA` (stdin) · `dhcp-aplicar` (stdin) · `dhcp-concessoes` · `dhcp-estado`.
Saída `chave=valor` ou JSON; código ≠ 0 em erro; timeout de 30 s no backend (estado `desconhecido`).

## Contrato do agente (host, 192.168.56.1:8765, `Authorization: Bearer <token>`, origem 192.168.56.10)
| Método | Rota | Corpo / resposta |
|---|---|---|
| GET | /saude | `{"ok": true}` |
| GET | /inventario | CPU, RAM, VMs do host |
| GET | /instancias , /instancias/<nome> | estado, IP, `/lab/pronto` |
| POST | /instancias | `{nome, perfil, dono, senha, operacao}`; idempotente por `operacao` |
| POST | /instancias/<nome>/iniciar , /desligar `{forcar}` | |
| DELETE | /instancias/<nome> (cabeçalho X-Lab-Dono) | só VMs `lab/gerenciada=1` |
