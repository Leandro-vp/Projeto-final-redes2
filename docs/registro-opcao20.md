<!-- F5.0 - Texto para enviar ao professor (copie no e-mail ou no formulário). Troque <...>. -->
Assunto: Registro do serviço exclusivo — Opção 20 (Mensageria) — <seu nome>

Professor, solicito o registro da Opção 20 para o Incremento 4 do projeto final.

- Responsável: <seu nome>
- Categoria: 20 — Mensageria em rede
- Software: RabbitMQ 4.0.5 (pacote do Debian 13), plugin de gerenciamento, cliente Python pika
- Problema: sistemas da empresa trocam pedidos por chamadas diretas; se o destino cai, o pedido se perde. Uma fila durável desacopla produtor e consumidor e garante a entrega quando o consumidor volta.
- Operações no console: estado e ciclo de vida do broker; criar, listar, esvaziar e remover filas; criar e revogar usuários de aplicação e permissões; publicar e inspecionar mensagem de teste; fila de mensagens mortas; backup e restauração das definições; executar e comparar testes de carga.
- Recursos: Debian existente (+512 MiB de RAM), Ubuntu como cliente; portas 5672 (AMQP, só rede lab) e 15672 (gerenciamento, só 127.0.0.1).
- Testes: T-EXT-01 (publicar no painel e consumir no Ubuntu), T-EXT-02 (falha controlada e recuperação), experimento de carga com 4 cenários (A, B, C, C1).
- Reserva caso seja recusada: Opção 22 (streaming com MediaMTX).

Atenciosamente,
<seu nome>
