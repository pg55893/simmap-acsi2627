"""API do SimMAP (P5 Publicação e integração).

- Feed GTFS-Realtime aberto: /gtfs-rt/{rede}/vehicle-positions e /gtfs-rt/{rede}/trip-updates
- API REST/JSON com chave (cabeçalho X-API-Key, 401 se inválida): /api/...
"""
import time
from functools import lru_cache

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from google.protobuf import text_format
from redis import Redis

from . import config, estado, gtfs_rt

app = FastAPI(title="SimMAP API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["X-API-Key"],
)

PROTOBUF = "application/x-protobuf"


@lru_cache
def _redis() -> Redis:
    return Redis.from_url(config.REDIS_URL, decode_responses=True)


def get_redis() -> Redis:
    return _redis()


def exigir_chave(x_api_key: str | None = Header(default=None)) -> str:
    if not x_api_key or x_api_key not in config.API_KEYS:
        raise HTTPException(status_code=401, detail="Chave de API inválida ou em falta")
    return x_api_key


@app.get("/health")
def health(r: Redis = Depends(get_redis)):
    try:
        r.ping()
        return {"estado": "ok", "redis": "ok"}
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=503, detail="Redis indisponível")


def _feed(conteudo, debug: bool) -> Response:
    if debug:
        return Response(text_format.MessageToString(conteudo), media_type="text/plain; charset=utf-8")
    return Response(conteudo.SerializeToString(), media_type=PROTOBUF)


@app.get("/gtfs-rt/{rede}/vehicle-positions")
def vehicle_positions(rede: str, debug: bool = False, r: Redis = Depends(get_redis)):
    estados = estado.veiculos(r, rede)
    instante = estado.ultimo_ciclo(r, rede) or int(time.time())
    return _feed(gtfs_rt.vehicle_positions(estados, instante), debug)


@app.get("/gtfs-rt/{rede}/trip-updates")
def trip_updates(rede: str, debug: bool = False, r: Redis = Depends(get_redis)):
    estados = estado.veiculos(r, rede)
    instante = estado.ultimo_ciclo(r, rede) or int(time.time())
    return _feed(gtfs_rt.trip_updates(estados, instante), debug)


@app.get("/api/redes/{rede}/veiculos", dependencies=[Depends(exigir_chave)])
def listar_veiculos(rede: str, r: Redis = Depends(get_redis)):
    return {"rede": rede, "ultimoCiclo": estado.ultimo_ciclo(r, rede), "veiculos": estado.veiculos(r, rede)}


@app.get("/api/redes/{rede}/indicadores", dependencies=[Depends(exigir_chave)])
def indicadores_rede(rede: str, r: Redis = Depends(get_redis)):
    """Pontualidade e atraso médio por linha nos últimos 5 min (calculador de indicadores)."""
    dados = estado.indicadores(r, rede)
    if dados is None:
        raise HTTPException(status_code=404, detail="Ainda não há indicadores para esta rede")
    return dados


@app.get("/api/paragens/{paragem}/previsoes", dependencies=[Depends(exigir_chave)])
def previsoes_paragem(paragem: str, rede: str = "guimabus", r: Redis = Depends(get_redis)):
    return {
        "rede": rede,
        "paragem": paragem,
        "previsoes": estado.previsoes(r, rede, paragem, int(time.time())),
    }
