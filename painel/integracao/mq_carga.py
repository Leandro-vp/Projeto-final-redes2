#!/usr/bin/env python3
"""F5.5 - Teste de carga do RabbitMQ: vazão, latência, perdas e repetições.

Mesmo arquivo em dois lugares:
  - Debian:  /opt/console/app/painel/integracao/mq_carga.py  (o console roda os cenários como tarefa)
  - Ubuntu:  ~/mq/mq_carga.py                                 (linha de comando, visão do cliente)
Requer: pika (Debian/Ubuntu: sudo apt install python3-pika; no venv do console: pip install pika)

Produtor e consumidor rodam no MESMO processo (duas conexões, duas threads), então o relógio
usado para a latência é o mesmo. Cada mensagem leva message_id (UUID) e o cabeçalho t_envio (ns).

Cenários (hipótese da seção F5.5):
  A  fila classic NÃO durável, mensagem transitória, sem publisher confirms, prefetch 50
  B  fila classic durável, mensagem persistente, com confirms, prefetch 50
  C  fila quorum, mensagem persistente, com confirms, prefetch 50
  C1 igual a C, prefetch 1

Exemplo no Ubuntu:
  MQ_SENHA='...' python3 mq_carga.py --host 192.168.100.10 --usuario console-api --cenario C --n 10000 --repeticoes 3
Para medir perdas/repetições: durante a execução reinicie o RabbitMQ pelo painel (ou mate o consumidor).
"""
import argparse
import json
import os
import statistics
import threading
import time
import uuid

import pika
from pika.exceptions import AMQPChannelError, AMQPConnectionError, NackError, UnroutableError

CENARIOS = {
    "A": {"tipo": "classic", "duravel": False, "persistente": False, "confirms": False, "prefetch": 50},
    "B": {"tipo": "classic", "duravel": True, "persistente": True, "confirms": True, "prefetch": 50},
    "C": {"tipo": "quorum", "duravel": True, "persistente": True, "confirms": True, "prefetch": 50},
    "C1": {"tipo": "quorum", "duravel": True, "persistente": True, "confirms": True, "prefetch": 1},
}


def _parametros(host, porta, usuario, senha, vhost):
    return pika.ConnectionParameters(
        host=host, port=porta, virtual_host=vhost, credentials=pika.PlainCredentials(usuario, senha),
        heartbeat=30, blocked_connection_timeout=30, connection_attempts=1, socket_timeout=5,
    )


def _conectar(params, limite_s=60):
    inicio = time.monotonic()
    while True:
        try:
            return pika.BlockingConnection(params)
        except AMQPConnectionError:
            if time.monotonic() - inicio > limite_s:
                raise
            time.sleep(1)


def _declarar(ch, fila, c):
    ch.queue_declare(queue=fila, durable=c["duravel"], auto_delete=False,
                     arguments={"x-queue-type": c["tipo"]})


def _pct(valores, p):
    if not valores:
        return None
    v = sorted(valores)
    k = max(0, min(len(v) - 1, int(round(p / 100 * (len(v) - 1)))))
    return round(v[k], 2)


def executar_cenario(host, porta, usuario, senha, vhost, nome_cenario, n=10000, tamanho=1024,
                     espera_final_s=20, progresso=None):
    c = CENARIOS[nome_cenario]
    params = _parametros(host, porta, usuario, senha, vhost)
    fila = f"carga.{nome_cenario.lower()}.{uuid.uuid4().hex[:6]}"
    corpo = b"x" * tamanho
    estado = {"recebidas": 0, "ids": set(), "redelivered": 0, "lat": [], "t_ultima": None,
              "parar": False, "reconexoes_consumidor": 0}
    trava = threading.Lock()

    con = _conectar(params)
    ch = con.channel()
    _declarar(ch, fila, c)

    def consumidor():
        conc = None
        while not estado["parar"]:
            try:
                conc = _conectar(params)
                chc = conc.channel()
                _declarar(chc, fila, c)  # se o broker reiniciou e a fila não era durável, ela volta vazia
                chc.basic_qos(prefetch_count=c["prefetch"])

                def ao_receber(canal, metodo, props, body):
                    agora = time.time_ns()
                    t0 = (props.headers or {}).get("t_envio")
                    with trava:
                        estado["recebidas"] += 1
                        estado["ids"].add(props.message_id)
                        estado["redelivered"] += int(metodo.redelivered)
                        if t0:
                            estado["lat"].append((agora - int(t0)) / 1e6)
                        estado["t_ultima"] = time.monotonic()
                    canal.basic_ack(metodo.delivery_tag)

                chc.basic_consume(queue=fila, on_message_callback=ao_receber, auto_ack=False)
                while not estado["parar"]:
                    conc.process_data_events(time_limit=0.5)
            except (AMQPConnectionError, AMQPChannelError):
                estado["reconexoes_consumidor"] += 1
                time.sleep(1)
        try:
            if conc and conc.is_open:
                conc.close()
        except Exception:
            pass

    th = threading.Thread(target=consumidor, daemon=True)
    th.start()
    time.sleep(0.5)

    if c["confirms"]:
        ch.confirm_delivery()
    enviadas = confirmadas = reenvios = reconexoes_produtor = 0
    t_inicio = time.monotonic()
    i = 0
    while i < n:
        props = pika.BasicProperties(
            message_id=uuid.uuid4().hex,
            delivery_mode=2 if c["persistente"] else 1,
            headers={"t_envio": time.time_ns()},
        )
        mid = props.message_id
        while True:
            try:
                ch.basic_publish(exchange="", routing_key=fila, body=corpo, properties=props)
                enviadas += 1
                if c["confirms"]:
                    confirmadas += 1
                break
            except (UnroutableError, NackError):
                reenvios += 1  # broker recusou: reenvia a MESMA mensagem (mesmo message_id)
            except (AMQPConnectionError, AMQPChannelError):
                reconexoes_produtor += 1
                reenvios += 1
                con = _conectar(params)
                ch = con.channel()
                _declarar(ch, fila, c)
                if c["confirms"]:
                    ch.confirm_delivery()
                props = pika.BasicProperties(message_id=mid, delivery_mode=props.delivery_mode,
                                             headers={"t_envio": time.time_ns()})
        i += 1
        if progresso and i % 1000 == 0:
            progresso(i, n)
    t_fim_envio = time.monotonic()

    # espera o consumidor: termina quando recebeu tudo ou fica espera_final_s sem nada novo
    while True:
        with trava:
            unicas = len(estado["ids"])
            ultima = estado["t_ultima"] or t_fim_envio
        if unicas >= n or time.monotonic() - max(ultima, t_fim_envio) > espera_final_s:
            break
        time.sleep(0.2)
    estado["parar"] = True
    th.join(timeout=5)
    try:
        ch.queue_delete(queue=fila)
        con.close()
    except Exception:
        pass

    unicas = len(estado["ids"])
    t_ultima = estado["t_ultima"] or t_fim_envio
    lat = estado["lat"]
    base_perda = confirmadas if c["confirms"] else enviadas
    return {
        "cenario": nome_cenario, **c, "n": n, "tamanho_bytes": tamanho, "fila": fila,
        "enviadas": enviadas, "confirmadas": confirmadas if c["confirms"] else None,
        "recebidas_total": estado["recebidas"], "recebidas_unicas": unicas,
        "duplicadas": estado["recebidas"] - unicas, "redelivered": estado["redelivered"],
        "perdidas": max(0, base_perda - unicas), "reenvios_produtor": reenvios,
        "reconexoes_produtor": reconexoes_produtor, "reconexoes_consumidor": estado["reconexoes_consumidor"],
        "duracao_envio_s": round(t_fim_envio - t_inicio, 2),
        "vazao_envio_msg_s": round(enviadas / max(t_fim_envio - t_inicio, 1e-6), 1),
        "vazao_fim_a_fim_msg_s": round(unicas / max(t_ultima - t_inicio, 1e-6), 1),
        "latencia_ms": {"p50": _pct(lat, 50), "p95": _pct(lat, 95), "p99": _pct(lat, 99),
                        "max": round(max(lat), 2) if lat else None},
        "instante": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


def mediana(resultados):
    def med(campo, sub=None):
        vals = [(r[campo][sub] if sub else r[campo]) for r in resultados]
        vals = [v for v in vals if v is not None]
        return round(statistics.median(vals), 2) if vals else None

    return {
        "cenario": resultados[0]["cenario"], "repeticoes": len(resultados),
        "vazao_fim_a_fim_msg_s": med("vazao_fim_a_fim_msg_s"), "vazao_envio_msg_s": med("vazao_envio_msg_s"),
        "latencia_p50_ms": med("latencia_ms", "p50"), "latencia_p95_ms": med("latencia_ms", "p95"),
        "perdidas_total": sum(r["perdidas"] for r in resultados),
        "duplicadas_total": sum(r["duplicadas"] for r in resultados),
    }


def main():
    ap = argparse.ArgumentParser(description="Teste de carga do RabbitMQ (Console N2, F5.5)")
    ap.add_argument("--host", default="192.168.100.10")
    ap.add_argument("--porta", type=int, default=5672)
    ap.add_argument("--usuario", default="console-api")
    ap.add_argument("--vhost", default="empresa")
    ap.add_argument("--cenario", choices=sorted(CENARIOS), required=True)
    ap.add_argument("--n", type=int, default=10000)
    ap.add_argument("--tamanho", type=int, default=1024)
    ap.add_argument("--repeticoes", type=int, default=3)
    ap.add_argument("--saida", help="arquivo .jsonl para acrescentar os resultados")
    a = ap.parse_args()
    senha = os.environ.get("MQ_SENHA")
    if not senha:
        raise SystemExit("Defina a senha em MQ_SENHA (não passe senha na linha de comando).")
    resultados = []
    for rep in range(1, a.repeticoes + 1):
        print(f"--- cenário {a.cenario}, repetição {rep}/{a.repeticoes}", flush=True)
        r = executar_cenario(a.host, a.porta, a.usuario, senha, a.vhost, a.cenario, a.n, a.tamanho,
                             progresso=lambda i, n: print(f"  enviadas {i}/{n}", flush=True))
        r["repeticao"] = rep
        print(json.dumps(r, ensure_ascii=False), flush=True)
        resultados.append(r)
        if a.saida:
            with open(a.saida, "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("=== mediana:", json.dumps(mediana(resultados), ensure_ascii=False))


if __name__ == "__main__":
    main()
