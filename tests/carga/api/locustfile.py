"""Consumidores da API do SimMAP (RNF15): cada utilizador Locust é um consumidor que, em ciclo, lê o feed
GTFS-RT, o estado dos veículos, as previsões de uma paragem e os indicadores.

Configuração por variáveis de ambiente (definidas por medir.py): SIMMAP_REDE, SIMMAP_CHAVE,
SIMMAP_ESPERA_MIN_S e SIMMAP_ESPERA_MAX_S (pausa entre pedidos de cada consumidor).
"""
import os
import random

from locust import between, events, task
from locust.contrib.fasthttp import FastHttpUser

REDE = os.getenv("SIMMAP_REDE", "guimabus")
CHAVE = {"X-API-Key": os.getenv("SIMMAP_CHAVE", "dev-key-simmap")}
PARAGENS: list[str] = []


@events.test_start.add_listener
def carregar_paragens(environment, **_):
    """Paragens da rede, lidas uma vez, para cada consumidor pedir previsões de paragens diferentes."""
    import json
    import urllib.request

    pedido = urllib.request.Request(f"{environment.host}/api/redes/{REDE}/paragens", headers=CHAVE)
    with urllib.request.urlopen(pedido, timeout=10) as r:
        PARAGENS[:] = [p["id"] for p in json.load(r)["paragens"]]
    if not PARAGENS:
        raise RuntimeError("A rede não tem paragens: o GTFS foi carregado?")


class Consumidor(FastHttpUser):
    wait_time = between(float(os.getenv("SIMMAP_ESPERA_MIN_S", "0.5")), float(os.getenv("SIMMAP_ESPERA_MAX_S", "1.5")))

    @task(3)
    def vehicle_positions(self):
        self.client.get(f"/gtfs-rt/{REDE}/vehicle-positions", name="GTFS-RT vehicle-positions")

    @task(3)
    def trip_updates(self):
        self.client.get(f"/gtfs-rt/{REDE}/trip-updates", name="GTFS-RT trip-updates")

    @task(2)
    def veiculos(self):
        self.client.get(f"/api/redes/{REDE}/veiculos", headers=CHAVE, name="REST veiculos")

    @task(3)
    def previsoes(self):
        paragem = random.choice(PARAGENS)
        self.client.get(f"/api/paragens/{paragem}/previsoes?rede={REDE}", headers=CHAVE, name="REST previsoes")

    @task(1)
    def indicadores(self):
        # 404 enquanto o calculador ainda não tem uma janela completa: resposta válida, não é erro.
        with self.client.get(f"/api/redes/{REDE}/indicadores", headers=CHAVE, name="REST indicadores",
                             catch_response=True) as r:
            if r.status_code in (200, 404):
                r.success()
