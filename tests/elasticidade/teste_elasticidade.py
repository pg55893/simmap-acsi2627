#!/usr/bin/env python3
"""Teste de elasticidade (guião M3 §7, princípio Elástico do Reactive Manifesto).

Mede o débito do filtro calculador-previsoes com 1 e com 3 réplicas no mesmo grupo de consumidores.
Para cada número de réplicas:
  1. põe o serviço calculador com R réplicas (docker compose --scale) e espera que o grupo estabilize;
  2. publica de rajada N posições válidas em posicoes.normalizadas (cópias de posições reais do tópico,
     com idMensagem novo e instante atual; chave rede/veículo, por isso repartem-se pelas 3 partições);
  3. mede o tempo até o grupo calculador ter consumido tudo (lag 0) e quantas mensagens tratou cada réplica.

Débito = N / tempo. Capacidade = débito x 15 s (veículos por ciclo que o calculador aguenta).
Alvo de referência: RNF13 (300 veículos por ciclo de 15 s = 20 msg/s) e 5x esse volume (100 msg/s).

Só precisa de Docker e Python 3 (as ferramentas do Kafka correm dentro do contentor kafka).
"""
import argparse
import json
import random
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

BROKER = "kafka:9092"
TOPICO = "posicoes.normalizadas"
GRUPO = "calculador"
KAFKA_BIN = "/opt/kafka/bin"


def sh(*args, entrada=None, verificar=True):
    r = subprocess.run(list(args), input=entrada, capture_output=True, text=True)
    if verificar and r.returncode != 0:
        raise SystemExit(f"Falhou: {' '.join(args)}\n{r.stderr[-2000:]}")
    return r.stdout


def kafka(ferramenta, *args, entrada=None):
    return sh("docker", "compose", "exec", "-T", "kafka", f"{KAFKA_BIN}/{ferramenta}", *args, entrada=entrada)


def descrever():
    """Linhas do grupo calculador em posicoes.normalizadas: partição, offset, fim, lag, consumidor."""
    saida = kafka("kafka-consumer-groups.sh", "--bootstrap-server", BROKER, "--describe", "--group", GRUPO)
    linhas = []
    for l in saida.splitlines():
        c = l.split()
        if len(c) >= 7 and c[0] == GRUPO and c[1] == TOPICO:
            def num(x):
                return int(x) if x.isdigit() else 0
            linhas.append({"particao": int(c[2]), "offset": num(c[3]), "fim": num(c[4]), "lag": num(c[5]),
                           "consumidor": c[6] if c[6] != "-" else None, "host": c[7] if len(c) > 7 else None})
    return linhas


def amostra(n=300):
    saida = kafka("kafka-console-consumer.sh", "--bootstrap-server", BROKER, "--topic", TOPICO,
                  "--from-beginning", "--max-messages", str(n), "--timeout-ms", "30000")
    estados = []
    for l in saida.splitlines():
        try:
            e = json.loads(l)
        except ValueError:
            continue
        if e.get("viagem") and e.get("veiculo"):
            estados.append(e)
    if not estados:
        raise SystemExit("Sem posições em posicoes.normalizadas: o pipeline está a correr?")
    return estados


def escalar(r, espera_max=180):
    sh("docker", "compose", "up", "-d", "--no-recreate", "--scale", f"calculador={r}", "calculador")
    inicio = time.time()
    while time.time() - inicio < espera_max:
        time.sleep(5)
        d = descrever()
        consumidores = {x["consumidor"] for x in d if x["consumidor"]}
        if len(consumidores) == r and all(x["consumidor"] for x in d) and sum(x["lag"] for x in d) == 0:
            time.sleep(5)
            return descrever()
    raise SystemExit(f"O grupo não estabilizou com {r} réplicas em {espera_max} s")


def rajada(base, n):
    agora = int(time.time())
    linhas = []
    for i in range(n):
        e = dict(random.choice(base))
        e["esquema"], e["versao"] = "EstadoVeiculo", 1
        e["idMensagem"] = str(uuid.uuid4())
        e["instante"] = agora
        e["previsoes"] = []
        linhas.append(f"{e['rede']}/{e['veiculo']}|{json.dumps(e, separators=(',', ':'))}")
    return "\n".join(linhas) + "\n"


def medir(r, base, n):
    antes = escalar(r)
    fim_antes = sum(x["fim"] for x in antes)
    offsets_antes = {x["particao"]: x["offset"] for x in antes}
    dados = rajada(base, n)

    t0 = time.time()
    kafka("kafka-console-producer.sh", "--bootstrap-server", BROKER, "--topic", TOPICO,
          "--property", "parse.key=true", "--property", "key.separator=|",
          "--producer-property", "linger.ms=10", "--producer-property", "batch.size=131072", entrada=dados)
    t_publicado = time.time()

    while True:
        d = descrever()
        if sum(x["fim"] for x in d) >= fim_antes + n and sum(x["lag"] for x in d) == 0:
            t1 = time.time()
            break
        if time.time() - t0 > 900:
            raise SystemExit("O calculador não drenou a rajada em 15 min")
        time.sleep(0.5)

    por_consumidor = {}
    for x in d:
        chave = x["host"] or x["consumidor"]
        por_consumidor[chave] = por_consumidor.get(chave, 0) + x["offset"] - offsets_antes.get(x["particao"], 0)
    duracao = t1 - t0
    return {
        "replicas": r,
        "mensagens": n,
        "publicacao_s": round(t_publicado - t0, 2),
        "drenagem_s": round(duracao, 2),
        "debito_msg_s": round(n / duracao, 1),
        "capacidade_veiculos_por_ciclo_15s": int(n / duracao * 15),
        "mensagens_por_replica": por_consumidor,
        "particoes": [{k: x[k] for k in ("particao", "consumidor", "host")} for x in d],
    }


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--mensagens", type=int, default=60000)
    a.add_argument("--replicas", default="1,3")
    a.add_argument("--saida", default=None)
    a = a.parse_args()

    saida = Path(a.saida or f"docs/evidencias/{datetime.now():%Y%m%d-%H%M}-elasticidade")
    saida.mkdir(parents=True, exist_ok=True)
    base = amostra()
    print(f"Amostra: {len(base)} posições reais de {len({e['veiculo'] for e in base})} veículos")

    resultados = []
    for r in [int(x) for x in a.replicas.split(",")]:
        print(f"\n== {r} réplica(s): {a.mensagens} mensagens ==", flush=True)
        res = medir(r, base, a.mensagens)
        print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
        resultados.append(res)
    escalar(3)

    (saida / "resultados.json").write_text(json.dumps(resultados, indent=2, ensure_ascii=False))
    alvo5x = 100.0
    md = ["# Teste de elasticidade do calculador (guião M3 §7)", "",
          f"Data: {datetime.now():%Y-%m-%d %H:%M}. Rajada de {a.mensagens} posições em `{TOPICO}` "
          "(cópias de posições reais, idMensagem novo, chave rede/veículo, 3 partições).", "",
          "| Réplicas | Drenagem (s) | Débito (msg/s) | Capacidade (veículos por ciclo de 15 s) | Mensagens por réplica | 5x RNF13 (100 msg/s) |",
          "|---|---|---|---|---|---|"]
    for res in resultados:
        reparticao = " / ".join(str(v) for v in sorted(res["mensagens_por_replica"].values(), reverse=True))
        md.append(f"| {res['replicas']} | {res['drenagem_s']} | {res['debito_msg_s']} | "
                  f"{res['capacidade_veiculos_por_ciclo_15s']} | {reparticao} | "
                  f"{'cumpre' if res['debito_msg_s'] >= alvo5x else 'não cumpre'} |")
    if len(resultados) >= 2:
        g = resultados[-1]["debito_msg_s"] / resultados[0]["debito_msg_s"]
        md += ["", f"Ganho de {resultados[0]['replicas']} para {resultados[-1]['replicas']} réplicas: x{g:.2f}."]
    md += ["", "O tempo de drenagem conta desde o início da publicação da rajada até o grupo `calculador` ter lag 0 "
           "em todas as partições; inclui o arranque da ferramenta de publicação (coluna publicacao_s em resultados.json)."]
    (saida / "resumo.md").write_text("\n".join(md) + "\n")
    print("\n" + "\n".join(md))
    print(f"\nResultados em {saida}/")


if __name__ == "__main__":
    sys.exit(main())
