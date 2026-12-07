"""API do SimMAP (P5 Publicação e integração).

- Feed GTFS-Realtime aberto: /gtfs-rt/{rede}/vehicle-positions e /gtfs-rt/{rede}/trip-updates
- API REST/JSON com chave (cabeçalho X-API-Key, 401 se inválida): /api/...
"""
import logging
import time
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from google.protobuf import text_format
from redis import Redis

from . import chaves, config, estado, gtfs_estatico, gtfs_rt

log = logging.getLogger(__name__)


@asynccontextmanager
async def arranque(_app: FastAPI):
    # Chaves de desenvolvimento (API_KEYS_INICIAIS). Sem PostgreSQL, a API arranca na mesma.
    try:
        novas = chaves.semear(get_validador().repositorio, config.API_KEYS_INICIAIS)
        if novas:
            log.info("%d chave(s) inicial(is) inserida(s) em chave_api", novas)
    except chaves.ChavesIndisponiveis as e:
        log.warning("Não foi possível semear as chaves iniciais: %s", e)
    yield


app = FastAPI(title="SimMAP API", version="0.1.0", lifespan=arranque)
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


@lru_cache
def get_validador() -> chaves.ValidadorChaves:
    return chaves.ValidadorChaves(chaves.RepositorioPostgres.de_config(), config.CHAVES_CACHE_S)


def exigir_chave(
    x_api_key: str | None = Header(default=None),
    validador: chaves.ValidadorChaves = Depends(get_validador),
) -> str:
    """M05: chave no cabeçalho X-API-Key, validada pelo hash na tabela chave_api."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Chave de API inválida ou em falta")
    try:
        valida = validador.valida(x_api_key)
    except chaves.ChavesIndisponiveis:
        raise HTTPException(status_code=503, detail="Não foi possível validar a chave de API") from None
    if not valida:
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


def _rede_estatica(rede: str) -> gtfs_estatico.Rede:
    try:
        return gtfs_estatico.rede(rede)
    except gtfs_estatico.RedeDesconhecida:
        raise HTTPException(status_code=404, detail="Rede desconhecida") from None


def _linha_json(linha: gtfs_estatico.Linha) -> dict:
    return {"id": linha.id, "nomeCurto": linha.nome_curto, "nome": linha.nome, "cor": linha.cor}


@app.get("/api/redes/{rede}/paragens", dependencies=[Depends(exigir_chave)])
def paragens_rede(rede: str):
    """Paragens servidas por alguma viagem da rede (GTFS), para o mapa da app de demonstração."""
    return {"rede": rede, "paragens": _rede_estatica(rede).paragens}


@app.get("/api/redes/{rede}/linhas", dependencies=[Depends(exigir_chave)])
def linhas_rede(rede: str):
    """Linhas da rede (route_id → nome curto, nome e cor), para mostrar "003" em vez de "GUI1"."""
    return {"rede": rede, "linhas": [_linha_json(l) for l in _rede_estatica(rede).linhas.values()]}


@app.get("/api/paragens/{paragem}/previsoes", dependencies=[Depends(exigir_chave)])
def previsoes_paragem(paragem: str, rede: str = "guimabus", r: Redis = Depends(get_redis)):
    """Próximas chegadas à paragem, com o nome curto, a cor da linha e o destino da viagem."""
    lista = estado.previsoes(r, rede, paragem, int(time.time()))
    try:
        base = gtfs_estatico.rede(rede)
    except gtfs_estatico.RedeDesconhecida:
        base = None
    if base is not None:
        for p in lista:
            linha = base.linhas.get(p.get("linha"))
            p["nomeCurto"] = linha.nome_curto if linha else p.get("linha")
            p["cor"] = linha.cor if linha else None
            p["destino"] = base.destinos.get(p.get("viagem"), "")
    return {"rede": rede, "paragem": paragem, "previsoes": lista}
