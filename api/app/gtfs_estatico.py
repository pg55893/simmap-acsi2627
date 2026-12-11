"""Dados de base da rede lidos dos ficheiros GTFS (data/gtfs/<rede>), para a app de demonstração (P1, P4).

Protótipo: a API lê os ficheiros, tal como o pipeline; o importador (issue #7) carrega os mesmos ficheiros no PostGIS.
O município e o nome de cada rede, que o GTFS não tem, ficam em data/gtfs/redes.json (RF04).
"""
import csv
import json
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
    paragens_linha: dict[str, list[str]]   # route_id → paragens servidas, pela ordem das viagens (RF21, RF26)
    operador: str = ""            # agency_name

    def linha(self, chave: str) -> "Linha | None":
        """Linha pelo route_id (GUI1) ou pelo nome curto que o público conhece (003)."""
        if chave in self.linhas:
            return self.linhas[chave]
        return next((l for l in self.linhas.values() if l.nome_curto == chave), None)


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

    horarios: dict[str, list[tuple[int, str]]] = {}
    for r in _ler(pasta / "stop_times.txt"):
        horarios.setdefault(r["trip_id"], []).append((int(r["stop_sequence"]), r["stop_id"]))
    servidas = {paragem for lista in horarios.values() for _, paragem in lista}
    paragens = []
    for r in _ler(pasta / "stops.txt"):
        if r["stop_id"] not in servidas or (r.get("location_type") or "0") not in ("0", ""):
            continue
        paragens.append({"id": r["stop_id"], "nome": r["stop_name"],
                         "latitude": float(r["stop_lat"]), "longitude": float(r["stop_lon"])})

    linhas = {r["route_id"]: Linha(r["route_id"], r.get("route_short_name") or r["route_id"],
                                   r.get("route_long_name") or "", r.get("route_color") or None)
              for r in _ler(pasta / "routes.txt")}
    destinos, paragens_linha = {}, {}
    for r in _ler(pasta / "trips.txt"):
        destinos[r["trip_id"]] = r.get("trip_headsign") or ""
        ordem = paragens_linha.setdefault(r["route_id"], {})
        for _, paragem in sorted(horarios.get(r["trip_id"], [])):
            ordem.setdefault(paragem, None)
    agencias = list(_ler(pasta / "agency.txt")) if (pasta / "agency.txt").is_file() else []
    return Rede(sorted(paragens, key=lambda p: p["id"]), linhas, destinos,
                {linha: list(ordem) for linha, ordem in paragens_linha.items()},
                agencias[0].get("agency_name", "") if agencias else "")


def metadados() -> dict[str, dict]:
    """data/gtfs/redes.json: nome e município de cada rede (o GTFS não os tem)."""
    try:
        with open(Path(config.GTFS_DIR) / "redes.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def nomes() -> list[str]:
    """Redes com GTFS em data/gtfs (uma pasta por rede)."""
    base = Path(config.GTFS_DIR)
    return sorted(p.name for p in base.iterdir() if (p / "stops.txt").is_file()) if base.is_dir() else []
