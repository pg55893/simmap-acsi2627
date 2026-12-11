"""Leitura do último estado publicado pelo pipeline em Redis (DC03). Chaves em docs/contratos.md."""
import json
from typing import Any

from redis import Redis

from . import config


def veiculos(r: Redis, rede: str) -> list[dict[str, Any]]:
    """Último estado de cada veículo, sem os que deixaram de ser publicados.

    Um veículo que sai de circulação (cenário com menos veículos ou linha suspensa) fica no hash do Redis;
    só se devolvem os que têm estado com menos de ESTADO_IDADE_MAX_S em relação ao último ciclo.
    """
    dados = [json.loads(v) for v in r.hgetall(f"estado:{rede}").values()]
    if not dados:
        return []
    referencia = ultimo_ciclo(r, rede) or max(e["instante"] for e in dados)
    limite = referencia - config.ESTADO_IDADE_MAX_S
    return sorted((e for e in dados if e["instante"] >= limite), key=lambda e: e["veiculo"])


def ultimo_ciclo(r: Redis, rede: str) -> int | None:
    v = r.get(f"ciclo:{rede}")
    return int(v) if v is not None else None


def previsoes(r: Redis, rede: str, paragem: str, agora: int) -> list[dict[str, Any]]:
    """Próximas chegadas à paragem, sem previsões antigas.

    O hash previsoes:{rede}:{paragem} guarda a última previsão de cada veículo que passou por lá. Um veículo que
    mudou de viagem ou saiu de circulação deixa lá a previsão antiga: só contam as escritas até
    PREVISAO_IDADE_MAX_S antes do último ciclo.
    """
    dados = r.hgetall(f"previsoes:{rede}:{paragem}")
    lista = [json.loads(v) for v in dados.values()]
    referencia = ultimo_ciclo(r, rede)
    limite = (referencia - config.PREVISAO_IDADE_MAX_S) if referencia else None
    validas = (p for p in lista
               if p["chegadaPrevista"] >= agora and (limite is None or p.get("instante", referencia) >= limite))
    return sorted((com_planeada(p) for p in validas), key=lambda p: p["chegadaPrevista"])


def com_planeada(p: dict[str, Any]) -> dict[str, Any]:
    """RF20: hora planeada = hora prevista sem o atraso do veículo, no relógio da simulação."""
    p["chegadaPlaneada"] = p["chegadaPrevista"] - int(p.get("atraso") or 0)
    return p


def previsoes_linha(r: Redis, rede: str, linha: str, paragens: list[str], agora: int) -> list[dict[str, Any]]:
    """Próximas chegadas da linha a cada paragem que ela serve (RF26), pela ordem do percurso."""
    canal = r.pipeline()
    for paragem in paragens:
        canal.hgetall(f"previsoes:{rede}:{paragem}")
    respostas = canal.execute()
    referencia = ultimo_ciclo(r, rede)
    limite = (referencia - config.PREVISAO_IDADE_MAX_S) if referencia else None
    resultado = []
    for paragem, dados in zip(paragens, respostas):
        for v in dados.values():
            p = json.loads(v)
            if p.get("linha") != linha or p["chegadaPrevista"] < agora:
                continue
            if limite is not None and p.get("instante", referencia) < limite:
                continue
            resultado.append({"paragem": paragem, **com_planeada(p)})
    return resultado


def indicadores(r: Redis, rede: str) -> dict[str, Any] | None:
    v = r.get(f"indicadores:{rede}")
    return json.loads(v) if v is not None else None
