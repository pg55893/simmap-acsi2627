"""Registo de cada simulação (RNF18, M13): erros e recuperações observados no estado publicado.

Corre em segundo plano na API, a cada REGISTO_INTERVALO_S, e escreve em registo_simulacao quando algo muda:
- o pipeline deixa de publicar ciclos (último ciclo com mais de PARADO_S) e quando volta;
- o circuito do conector do feed externo abre ou fecha (fonte:circuito:{rede}) e os alertas (fonte:alerta:{rede}).
O início e o fim de cada simulação (ativação de cenários) e as trocas de fonte são registados pela gestão (gestao.py).
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from redis import Redis

from . import gtfs_estatico

log = logging.getLogger(__name__)
PARADO_S = 45


class Registador:
    def __init__(self, redis: Redis, registar: Callable[[str, str, str], None], tem_inicio: Callable[[str], bool],
                 redes: Callable[[], list[str]] = gtfs_estatico.nomes, relogio: Callable[[], float] = time.time):
        self.redis = redis
        self.registar = registar          # (rede, tipo, detalhe)
        self.tem_inicio = tem_inicio
        self.redes = redes
        self.relogio = relogio
        self.anterior: dict[str, dict] = {}

    def observar(self) -> None:
        for rede in self.redes():
            ciclo, circuito, alerta = self.redis.mget(f"ciclo:{rede}", f"fonte:circuito:{rede}", f"fonte:alerta:{rede}")
            agora = self.relogio()
            atual = {"parado": ciclo is None or agora - int(ciclo) > PARADO_S, "circuito": circuito, "alerta": alerta}
            antes = self.anterior.get(rede)
            self.anterior[rede] = atual
            if antes is None:
                if not self.tem_inicio(rede):
                    self.registar(rede, "inicio", "estado inicial no arranque da API")
                continue
            if atual["parado"] and not antes["parado"]:
                self.registar(rede, "erro", f"pipeline sem ciclos publicados há mais de {PARADO_S} s")
            elif antes["parado"] and not atual["parado"]:
                self.registar(rede, "recuperacao", "pipeline voltou a publicar ciclos")
            if circuito != antes["circuito"] and circuito:
                if circuito == "OPEN":
                    self.registar(rede, "erro", "feed externo indisponível: circuito aberto")
                elif circuito == "CLOSED" and antes["circuito"] in ("OPEN", "HALF_OPEN"):
                    self.registar(rede, "recuperacao", "feed externo responde: circuito fechado")
            if alerta and alerta != antes["alerta"]:
                self.registar(rede, "erro", f"alerta da fonte: {alerta}")


def iniciar(registador: Registador, intervalo_s: float) -> threading.Event:
    parar = threading.Event()

    def ciclo() -> None:
        while not parar.is_set():
            try:
                registador.observar()
            except Exception as e:  # noqa: BLE001  (Redis ou PostgreSQL em baixo: tenta no ciclo seguinte)
                log.warning("Registo da simulação: %s", e)
            parar.wait(intervalo_s)

    threading.Thread(target=ciclo, name="registo-simulacao", daemon=True).start()
    return parar
