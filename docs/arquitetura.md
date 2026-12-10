# Arquitetura

## Componentes
| Componente | Onde roda | Responsabilidade |
|---|---|---|
| Frontend (templates + nucleo.js) | navegador | Telas, confirmação, polling de tarefas |
| Django/gunicorn (`console.service`) | Debian, usuário `console` | Autenticação, autorização, validação, criação de tarefas, auditoria |
| Executor (`console-executor.service`) | Debian, usuário `console` | Executa tarefas, reconcilia, tarefas periódicas |
| console-gateway + wrappers | Debian, `consolesvc` → root via sudo | Única porta para operações privilegiadas |
| Agente (`agente_vbox.py`) | host físico, usuário dono das VMs | VBoxManage restrito a VMs `LAB-*` gerenciadas |
| RabbitMQ API | Debian 127.0.0.1:15672 | Topologia, usuários, publicação |

## Fronteiras de confiança
1. Navegador → backend: HTTP na porta 8000 só na rede `lab` (HTTPS previsto, não ativado), sessão, CSRF, perfil verificado no backend.
2. Backend → root: SSH com chave e ForceCommand; argumentos validados no backend, no gateway e no wrapper.
3. Backend → host físico: rede host-only, token Bearer, IP de origem fixo.
4. Ubuntu → RabbitMQ: usuários de aplicação com permissões mínimas.

## Modelo de dados
Tarefa, EventoAuditoria (imutável: save/delete recusados e triggers no SQLite), VersaoConfig, RegistroDNS, ReservaDHCP,
ImagemLab, PerfilLab, InstanciaLab, FilaMQ, UsuarioMQ, ExperimentoCarga. 

```
User 1--* Tarefa 1--* EventoAuditoria (correlacao)      VersaoConfig (servico, conteudo)
RegistroDNS   ReservaDHCP (mac, ip)                     ImagemLab 1--* PerfilLab
User 1--* InstanciaLab *--1 PerfilLab                   FilaMQ   UsuarioMQ (papel, ativo)
User 1--* ExperimentoCarga (cenario, resultado JSON)
```

## Matriz de permissões
| Ação | administrador | operador | leitor |
|---|---|---|---|
| Consultar estados, logs, DNS, DHCP, filas | sim | sim | sim |
| Iniciar/parar/reiniciar serviços | sim | sim | não |
| Alterar configuração básica | sim | não | não |
| Alterar DNS / DHCP | sim | não | não |
| Usar laboratório (próprias instâncias) | sim | sim | não |
| Administrar laboratório (todas, reconciliar) | sim | não | não |
| Publicar/espiar mensagens | sim | sim | não |
| Criar/remover filas, usuários MQ, restaurar | sim | não | não |
| Auditoria | tudo | só as próprias ações | não |

## Segredos
Ficam em `/etc/console/console.env` (root:console 640) e `agente.env` no host. A senha de acesso ao desktop é cifrada com Fernet no banco. Senhas de usuários MQ são mostradas uma vez e não são gravadas. A auditoria remove campos sensíveis.
