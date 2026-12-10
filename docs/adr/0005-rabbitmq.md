<!-- F6.2 - docs/adr/0005-rabbitmq.md -->
# ADR 0005 — Serviço exclusivo: mensageria com RabbitMQ (Opção 20)

**Situação:** aceita após validação do professor em <data> · **Data:** <data>

## Contexto
Sistemas da empresa trocam pedidos por chamadas diretas; se o destino cai, o pedido se perde.

## Decisão
RabbitMQ 4.0.5 do Debian 13 com plugin de gerenciamento só em 127.0.0.1, AMQP só em 192.168.100.10, vhost `empresa`, fila quorum `pedidos` com DLX `pedidos.dlx` → `pedidos.dlq` e `x-delivery-limit` 3, usuários de aplicação `produtor` e `consumidor` com permissões mínimas, consumidor idempotente por `message_id`. O console usa a API HTTP de gerenciamento.

## Alternativas
- Kafka: log distribuído, pesado para uma VM (JVM, partições) e sem filas com ack individual.
- NATS (JetStream): leve, mas menos ferramentas de gerenciamento no Debian.
- Mosquitto (MQTT): foco em IoT, sem DLQ nem filas duráveis com confirmação de publicação.

## Consequências
Um único nó: a fila quorum não tem réplicas (precisaria de 3 nós). O experimento de carga mede o custo da durabilidade (cenários A, B, C, C1).
