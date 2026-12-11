"""Dados de base da rede lidos dos ficheiros GTFS (data/gtfs/<rede>), para a app de demonstração (P1, P4).

Protótipo: a API lê os ficheiros, tal como o pipeline. Quando o importador GTFS → PostGIS (issue #7) estiver
pronto, estas funções passam a ler as tabelas paragem e linha.
"""
import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import config


@dataclass(frozen=True)
class Linha:
    id: str
    nome_curto: str
    nome: str
    cor: str | None


@dataclass(frozen=True)
class Rede:
    paragens: list[dict]          # só as paragens servidas por alguma viagem
    linhas: dict[str, Linha]      # route_id → linha
    destinos: dict[str, str]      # trip_id → trip_headsign


class RedeDesconhecida(Exception):
    pass


def _ler(ficheiro: Path):
    with open(ficheiro, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


@lru_cache(maxsize=8)
def rede(nome: str) -> Rede:
    pasta = Path(config.GTFS_DIR) / nome
    if not nome.replace("-", "").replace("_", "").isalnum() or not (pasta / "stops.txt").is_file():
        raise RedeDesconhecida(nome)

    servidas = {r["stop_id"] for r in _ler(pasta / "stop_times.txt")}
    paragens = []
    for r in _ler(pasta / "stops.txt"):
        if r["stop_id"] not in servidas or (r.get("location_type") or "0") not in ("0", ""):
            continue
        paragens.append({"id": r["stop_id"], "nome": r["stop_name"],
                         "latitude": float(r["stop_lat"]), "longitude": float(r["stop_lon"])})

    linhas = {r["route_id"]: Linha(r["route_id"], r.get("route_short_name") or r["route_id"],
                                   r.get("route_long_name") or "", r.get("route_color") or None)
              for r in _ler(pasta / "routes.txt")}
    destinos = {r["trip_id"]: r.get("trip_headsign") or "" for r in _ler(pasta / "trips.txt")}
    return Rede(sorted(paragens, key=lambda p: p["id"]), linhas, destinos)
