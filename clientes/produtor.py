#!/usr/bin/env python3
"""F5.4 - Produtor de pedidos (roda no UBUNTU).  Requer: sudo apt install python3-pika

Publica no exchange pedidos.ex com publisher confirms, mensagem persistente e message_id único.
Uso:
  export MQ_USUARIO=produtor MQ_SENHA='<senha mostrada pelo console>'
  python3 produtor.py --quantidade 5 --texto "pedido do Ubuntu"
"""
import argparse
import json
import os
import time
import uuid

import pika
from pika.exceptions import AMQPConnectionError, NackError, UnroutableError


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("MQ_HOST", "192.168.100.10"))
    ap.add_argument("--vhost", default="empresa")
    ap.add_argument("--quantidade", type=int, default=1)
    ap.add_argument("--texto", default="pedido de teste")
    ap.add_argument("--intervalo", type=float, default=0.0, help="segundos entre mensagens")
    a = ap.parse_args()
    cred = pika.PlainCredentials(os.environ.get("MQ_USUARIO", "produtor"), os.environ["MQ_SENHA"])
    params = pika.ConnectionParameters(a.host, 5672, a.vhost, cred, heartbeat=30)
    try:
        con = pika.BlockingConnection(params)
    except AMQPConnectionError as e:
        raise SystemExit(f"Não conectou ao RabbitMQ ({e.__class__.__name__}). Usuário revogado ou broker parado?")
    ch = con.channel()
    ch.confirm_delivery()
    for i in range(1, a.quantidade + 1):
        mid = uuid.uuid4().hex
        corpo = json.dumps({"numero": i, "texto": a.texto, "enviado_em": time.strftime("%H:%M:%S")})
        props = pika.BasicProperties(message_id=mid, delivery_mode=2, content_type="application/json",
                                     headers={"t_envio": time.time_ns(), "origem": "ubuntu"})
        try:
            ch.basic_publish("pedidos.ex", "pedidos", corpo.encode(), props, mandatory=True)
            print(f"confirmada pelo broker: {mid} ({corpo})")
        except UnroutableError:
            print(f"NÃO roteada (sem fila ligada): {mid}")
        except NackError:
            print(f"recusada pelo broker (nack): {mid}")
        time.sleep(a.intervalo)
    con.close()


if __name__ == "__main__":
    main()
