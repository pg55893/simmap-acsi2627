"""Teste de carga do pipeline: RNF13 (300 veículos a cada 15 s) e RNF14 (feed atualizado ≤ 2 s após o ciclo).

Corre dentro da rede do docker compose (ver scripts/teste_carga_pipeline.sh):
  - lê `posicoes.brutas` para saber quando começou cada ciclo e quantos veículos tem;
  - lê o feed GTFS-RT a cada 100 ms para saber quando o ciclo ficou completo no feed.
No fim grava, numa pasta nova em /saida: ciclos.csv, resumo.json, resumo.md e latencia.png.
"""
import argparse
import csv
import json
import threading
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import requests
from confluent_kafka import Consumer
from google.transit import gtfs_realtime_pb2 as rt

from analise import ciclos_medidos, resumo


def argumentos():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--kafka", default="kafka:9092")
    a.add_argument("--api", default="http://api:8000")
    a.add_argument("--rede", default="guimabus")
    a.add_argument("--minutos", type=float, default=30)
    a.add_argument("--ciclo-s", type=float, default=15)
    a.add_argument("--alvo-veiculos", type=int, default=300)
    a.add_argument("--limite-s", type=float, default=2.0)
    a.add_argument("--aquecimento", type=int, default=2, help="ciclos iniciais ignorados")
    a.add_argument("--intervalo-feed-ms", type=int, default=100)
    a.add_argument("--saida", default="/saida")
    return a.parse_args()


class LeitorKafka(threading.Thread):
    """Regista, por ciclo (instante), o timestamp do primeiro registo e o número de veículos."""

    def __init__(self, servidores: str, rede: str):
        super().__init__(daemon=True)
        self.rede = rede
        self.inicios: dict[int, list[int]] = {}
        self.trinco = threading.Lock()
        self.parar = threading.Event()
        self.pronto = threading.Event()
        self.consumidor = Consumer({
            "bootstrap.servers": servidores,
            "group.id": f"medidor-carga-{uuid.uuid4()}",
            "auto.offset.reset": "latest",
            "enable.auto.commit": False,
        })

    def run(self):
        self.consumidor.subscribe(["posicoes.brutas"], on_assign=lambda c, p: self.pronto.set())
        while not self.parar.is_set():
            msg = self.consumidor.poll(0.5)
            if msg is None or msg.error():
                continue
            try:
                e = json.loads(msg.value())
            except ValueError:
                continue
            if e.get("rede") != self.rede or e.get("origem") != "simulado":
                continue
            ts = msg.timestamp()[1]
            with self.trinco:
                atual = self.inicios.setdefault(int(e["instante"]), [ts, 0])
                atual[0] = min(atual[0], ts)
                atual[1] += 1
        self.consumidor.close()

    def fotografia(self) -> dict[int, tuple[int, int]]:
        with self.trinco:
            return {k: (v[0], v[1]) for k, v in self.inicios.items()}


def ler_feed(sessao: requests.Session, url: str) -> Counter:
    feed = rt.FeedMessage()
    feed.ParseFromString(sessao.get(url, timeout=5).content)
    return Counter(ent.vehicle.timestamp for ent in feed.entity if ent.HasField("vehicle"))


def main():
    a = argumentos()
    url_feed = f"{a.api}/gtfs-rt/{a.rede}/vehicle-positions"
    kafka = LeitorKafka(a.kafka, a.rede)
    kafka.start()
    if not kafka.pronto.wait(60):
        raise SystemExit("Não foi possível ligar ao Kafka (posicoes.brutas)")

    observacoes: dict[int, list[tuple[int, int]]] = defaultdict(list)
    sessao = requests.Session()
    erros_feed = 0
    fim = time.time() + a.minutos * 60
    ultimo_mostrado = None
    print(f"A medir {a.minutos:g} min na rede {a.rede} (alvo: {a.alvo_veiculos} veículos, feed ≤ {a.limite_s:g} s)",
          flush=True)
    while time.time() < fim:
        t_ms = int(time.time() * 1000)
        try:
            contagens = ler_feed(sessao, url_feed)
        except Exception:  # noqa: BLE001 - uma leitura falhada conta mas não pára o teste
            erros_feed += 1
            contagens = Counter()
        for instante, n in contagens.items():
            lista = observacoes[instante]
            if not lista or lista[-1][1] != n:
                lista.append((t_ms, n))

        inicios = kafka.fotografia()
        completos = [c for c in ciclos_medidos(inicios, observacoes) if c.fim_ms is not None]
        if completos and completos[-1].instante != ultimo_mostrado:
            c = completos[-1]
            ultimo_mostrado = c.instante
            hora = datetime.fromtimestamp(c.instante).strftime("%H:%M:%S")
            print(f"ciclo {hora} · {c.veiculos} veículos · feed completo em {c.latencia_s:.2f} s", flush=True)
        time.sleep(a.intervalo_feed_ms / 1000)

    kafka.parar.set()
    kafka.join(5)
    # O último ciclo pode ainda estar a meio: fica de fora
    inicios = kafka.fotografia()
    if inicios:
        inicios.pop(max(inicios))
    ciclos = ciclos_medidos(inicios, observacoes, a.aquecimento)
    r = resumo(ciclos, a.ciclo_s, a.alvo_veiculos, a.limite_s)
    r["erros_leitura_feed"] = erros_feed
    r["minutos"] = a.minutos
    r["rede"] = a.rede
    gravar(Path(a.saida), ciclos, r)


def gravar(saida: Path, ciclos, r: dict):
    pasta = saida / f"{datetime.now():%Y%m%d-%H%M}-carga-pipeline"
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / "ciclos.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["instante", "hora", "veiculos", "inicio_ms", "fim_ms", "latencia_s"])
        for c in ciclos:
            w.writerow([c.instante, datetime.fromtimestamp(c.instante).strftime("%H:%M:%S"), c.veiculos,
                        c.inicio_ms, c.fim_ms or "", "" if c.latencia_s is None else f"{c.latencia_s:.3f}"])
    (pasta / "resumo.json").write_text(json.dumps(r, indent=2, ensure_ascii=False))
    (pasta / "resumo.md").write_text(markdown(r))
    grafico(pasta / "latencia.png", ciclos, r)
    print("\n" + markdown(r))
    print(f"Resultados em docs/evidencias/{pasta.name}/")


def markdown(r: dict) -> str:
    def s(v, suf=""):
        return "—" if v is None else f"{v:g}{suf}".replace(".", ",")

    def ok(b):
        return "cumpre" if b else "**não cumpre**"

    return f"""# Teste de carga do pipeline ({r['rede']}, {s(r['minutos'])} min)

| Indicador | Medido | Alvo |
|---|---|---|
| Ciclos medidos | {r['ciclos']} | |
| Veículos por ciclo (mínimo / média) | {r['veiculos_min']} / {s(r['veiculos_media'])} | ≥ {r['alvo_veiculos']} |
| Intervalo médio entre ciclos | {s(r['intervalo_medio_s'], ' s')} | {s(r['ciclo_s'], ' s')} |
| Ciclos em falta (maior sequência) | {r['ciclos_em_falta']} ({r['maior_sequencia_em_falta']}) | 0 |
| Ciclos nunca completos no feed | {r['ciclos_incompletos_no_feed']} | 0 |
| Latência até ao feed: p50 / p95 / máx. | {s(r['latencia_p50_s'], ' s')} / {s(r['latencia_p95_s'], ' s')} / {s(r['latencia_max_s'], ' s')} | p95 ≤ {s(r['limite_s'], ' s')} |
| Ciclos com o feed dentro do limite | {s(r['pct_dentro_do_limite'], ' %')} | |
| Leituras do feed falhadas | {r.get('erros_leitura_feed', 0)} | |

- **RNF13** (300 veículos a cada 15 s): {ok(r['rnf13_cumpre'])}
- **RNF14** (feed atualizado ≤ 2 s após cada ciclo): {ok(r['rnf14_cumpre'])}

Latência = desde o primeiro registo do ciclo em `posicoes.brutas` até o feed GTFS-RT mostrar todos os veículos desse ciclo (leitura do feed a cada 100 ms).
"""


def grafico(caminho: Path, ciclos, r: dict):
    import matplotlib
    import matplotlib.dates
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    horas = [datetime.fromtimestamp(c.instante) for c in ciclos]
    lat = [c.latencia_s if c.latencia_s is not None else float("nan") for c in ciclos]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    a1.plot(horas, lat, marker="o", markersize=3, linewidth=1, color="#1F4E79", label="latência do ciclo")
    a1.axhline(r["limite_s"], color="#C0392B", linestyle="--", linewidth=1, label=f"limite RNF14 ({r['limite_s']:g} s)")
    if r["latencia_p95_s"] is not None:
        a1.axhline(r["latencia_p95_s"], color="#E67E22", linestyle=":", linewidth=1, label=f"p95 ({r['latencia_p95_s']:.2f} s)")
    a1.set_ylabel("segundos até ao feed")
    a1.set_ylim(bottom=0)
    a1.legend(loc="upper right", fontsize=8)
    vmax = max((c.veiculos for c in ciclos), default=0)
    faixa = f"{vmax}" if vmax == r["veiculos_min"] else f"{r['veiculos_min']}–{vmax}"
    a1.set_title(f"Teste de carga do pipeline: {faixa} veículos por ciclo, {r['ciclos']} ciclos")
    a2.bar(horas, [c.veiculos for c in ciclos], width=0.00012, color="#5D6D7E")
    a2.axhline(r["alvo_veiculos"], color="#C0392B", linestyle="--", linewidth=1)
    a2.set_ylabel("veículos")
    for a in (a1, a2):
        a.grid(alpha=0.3)
    a2.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M"))
    fig.tight_layout()
    fig.savefig(caminho, dpi=150)


if __name__ == "__main__":
    main()
