"""Leitura do último estado publicado pelo pipeline em Redis (DC03). Chaves em docs/contratos.md."""
import json
from typing import Any

from redis import Redis


def veiculos(r: Redis, rede: str) -> list[dict[str, Any]]:
    dados = r.hgetall(f"estado:{rede}")
    return sorted((json.loads(v) for v in dados.values()), key=lambda e: e["veiculo"])


def ultimo_ciclo(r: Redis, rede: str) -> int | None:
    v = r.get(f"ciclo:{rede}")
    return int(v) if v is not None else None


def previsoes(r: Redis, rede: str, paragem: str, agora: int) -> list[dict[str, Any]]:
    dados = r.hgetall(f"previsoes:{rede}:{paragem}")
    lista = [json.loads(v) for v in dados.values()]
    return sorted((p for p in lista if p["chegadaPrevista"] >= agora), key=lambda p: p["chegadaPrevista"])
