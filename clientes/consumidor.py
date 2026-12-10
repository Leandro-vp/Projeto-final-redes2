#!/usr/bin/env python3
"""F5.4 - Consumidor IDEMPOTENTE de pedidos (roda no UBUNTU).  Requer: sudo apt install python3-pika

 - ack manual DEPOIS de processar (se cair antes do ack, o broker reentrega);
 - guarda os message_id processados em SQLite: mensagem repetida é reconhecida sem reprocessar;
 - reconecta sozinho se o broker reiniciar;
 - --falhar-a-cada N simula erro de processamento (nack sem requeue -> após o limite vai para pedidos.dlq).
Uso:
  export MQ_USUARIO=consumidor MQ_SENHA='<senha mostrada pelo console>'
  python3 consumidor.py --prefetch 10
"""
import argparse
import json
import os
import sqlite3
import time

import pika
from pika.exceptions import AMQPChannelError, AMQPConnectionError, ProbableAccessDeniedError


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("MQ_HOST", "192.168.100.10"))
    ap.add_argument("--vhost", default="empresa")
    ap.add_argument("--fila", default="pedidos")
    ap.add_argument("--prefetch", type=int, default=10)
    ap.add_argument("--banco", default=os.path.expanduser("~/mq/processados.sqlite3"))
    ap.add_argument("--falhar-a-cada", type=int, default=0)
    ap.add_argument("--demora", type=float, default=0.0, help="segundos de 'processamento' por mensagem")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.banco), exist_ok=True)
    db = sqlite3.connect(a.banco)
    db.execute("CREATE TABLE IF NOT EXISTS processados (message_id TEXT PRIMARY KEY, em REAL)")
    cont = {"novas": 0, "repetidas": 0, "falhas": 0}
    cred = pika.PlainCredentials(os.environ.get("MQ_USUARIO", "consumidor"), os.environ["MQ_SENHA"])
    params = pika.ConnectionParameters(a.host, 5672, a.vhost, cred, heartbeat=30)

    def ao_receber(ch, metodo, props, body):
        mid = props.message_id or "(sem id)"
        t0 = (props.headers or {}).get("t_envio")
        lat = f"{(time.time_ns() - int(t0)) / 1e6:.1f} ms" if t0 else "?"
        if db.execute("SELECT 1 FROM processados WHERE message_id=?", (mid,)).fetchone():
            cont["repetidas"] += 1
            print(f"REPETIDA (já processada, só confirma): {mid} redelivered={metodo.redelivered}")
            ch.basic_ack(metodo.delivery_tag)
            return
        if a.falhar_a_cada and (cont["novas"] + cont["falhas"] + 1) % a.falhar_a_cada == 0:
            cont["falhas"] += 1
            print(f"FALHA simulada: {mid} -> nack (vai para reentrega/DLQ)")
            ch.basic_nack(metodo.delivery_tag, requeue=False)
            return
        time.sleep(a.demora)
        try:
            dados = json.loads(body)
        except ValueError:
            dados = body.decode(errors="replace")[:80]
        db.execute("INSERT INTO processados VALUES (?, ?)", (mid, time.time()))
        db.commit()  # registra ANTES do ack: se cair entre os dois, a reentrega é detectada como repetida
        ch.basic_ack(metodo.delivery_tag)
        cont["novas"] += 1
        print(f"processada: {mid} latência {lat} redelivered={metodo.redelivered} -> {dados} | {cont}")

    while True:
        try:
            con = pika.BlockingConnection(params)
            ch = con.channel()
            ch.basic_qos(prefetch_count=a.prefetch)
            ch.basic_consume(a.fila, ao_receber, auto_ack=False)
            print(f"consumindo {a.fila} em {a.host} (prefetch {a.prefetch}); Ctrl+C para sair")
            ch.start_consuming()
        except ProbableAccessDeniedError:
            print("ACCESS_REFUSED: usuário revogado ou sem permissão. Tentando de novo em 5 s...")
            time.sleep(5)
        except (AMQPConnectionError, AMQPChannelError) as e:
            print(f"conexão perdida ({e.__class__.__name__}); reconectando em 3 s...")
            time.sleep(3)
        except KeyboardInterrupt:
            print("encerrado:", cont)
            break


if __name__ == "__main__":
    main()
