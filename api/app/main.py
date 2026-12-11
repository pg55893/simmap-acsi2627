"""API do SimMAP (P5 Publicação e integração).

- Feed GTFS-Realtime aberto: /gtfs-rt/{rede}/vehicle-positions e /gtfs-rt/{rede}/trip-updates
- API REST/JSON com chave (cabeçalho X-API-Key, 401 se inválida): /api/...
"""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from google.protobuf import text_format
from redis import Redis

from . import chaves, config, estado, gestao, gtfs_estatico, gtfs_rt, importador, registador
from .dependencias import exigir_admin, exigir_chave, get_redis, get_validador  # noqa: F401 (usados nos testes)

log = logging.getLogger(__name__)


@asynccontextmanager
async def arranque(_app: FastAPI):
    # Chaves de desenvolvimento (API_KEYS_INICIAIS e ADMIN_KEYS_INICIAIS). Sem PostgreSQL, a API arranca na mesma.
    try:
        repo = get_validador().repositorio
        repo.garantir_esquema()
        novas = chaves.semear(repo, config.API_KEYS_INICIAIS)
        novas += chaves.semear(repo, config.ADMIN_KEYS_INICIAIS, "administração (desenvolvimento)", admin=True)
        if novas:
            log.info("%d chave(s) inicial(is) inserida(s) em chave_api", novas)
    except chaves.ChavesIndisponiveis as e:
        log.warning("Não foi possível semear as chaves iniciais: %s", e)
    # RNF18: registo de cada simulação (tabela registo_simulacao) e observação de erros em segundo plano
    parar = None
    if config.REGISTO_INTERVALO_S > 0:
        repo = gestao._repositorio_cenarios()
        try:
            repo.garantir_esquema()
        except Exception as e:  # noqa: BLE001
            log.warning("Sem tabela registo_simulacao por agora: %s", e)
        parar = registador.iniciar(registador.Registador(
            get_redis(), lambda rede, tipo, detalhe: repo.registar(rede, tipo, None, detalhe), repo.tem_inicio),
            config.REGISTO_INTERVALO_S)
    yield
    if parar:
        parar.set()


app = FastAPI(title="SimMAP API", version="0.1.0", lifespan=arranque)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET", "PUT", "POST", "DELETE"],
    allow_headers=["X-API-Key", "Content-Type"],
)
app.include_router(gestao.router)
app.include_router(importador.router)

PROTOBUF = "application/x-protobuf"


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


@app.get("/api/redes", dependencies=[Depends(exigir_chave)])
def listar_redes():
    """RF04: redes disponíveis, com operador, município, data de importação para o PostGIS e número de linhas e paragens."""
    importadas = _redes_importadas()
    meta = gtfs_estatico.metadados()
    resultado = []
    for nome in gtfs_estatico.nomes():
        base = gtfs_estatico.rede(nome)
        info = meta.get(nome, {})
        resultado.append({
            "id": nome, "nome": info.get("nome") or nome, "municipio": info.get("municipio"),
            "operador": base.operador, "importadaEm": importadas.get(nome),
            "linhas": len(base.linhas), "paragens": len(base.paragens),
        })
    return {"redes": resultado}


def _redes_importadas() -> dict[str, str | None]:
    """Data da última importação de cada rede (tabela rede); vazio se o PostgreSQL não responder."""
    try:
        import psycopg

        with psycopg.connect(importador.PostgresImportacao.de_config().conninfo) as conn:
            return {i: (d.isoformat() if d else None)
                    for i, d in conn.execute("SELECT id, importada_em FROM rede").fetchall()}
    except Exception:  # noqa: BLE001
        log.warning("Sem acesso à tabela rede: a lista de redes segue sem a data de importação")
        return {}


@app.get("/api/redes/{rede}/paragens", dependencies=[Depends(exigir_chave)])
def paragens_rede(rede: str, linha: str | None = None):
    """Paragens servidas por alguma viagem da rede (GTFS), para o mapa; com ?linha=, só as dessa linha (RF21)."""
    base = _rede_estatica(rede)
    if linha is None:
        return {"rede": rede, "paragens": base.paragens}
    servidas = set(base.paragens_linha.get(_linha(base, linha).id, []))
    return {"rede": rede, "linha": linha, "paragens": [p for p in base.paragens if p["id"] in servidas]}


@app.get("/api/redes/{rede}/linhas", dependencies=[Depends(exigir_chave)])
def linhas_rede(rede: str):
    """Linhas da rede (route_id → nome curto, nome e cor), para mostrar "003" em vez de "GUI1"."""
    return {"rede": rede, "linhas": [_linha_json(l) for l in _rede_estatica(rede).linhas.values()]}


def _linha(base: gtfs_estatico.Rede, chave: str) -> gtfs_estatico.Linha:
    linha = base.linha(chave)
    if linha is None:
        raise HTTPException(status_code=404, detail="Linha desconhecida")
    return linha


@app.get("/api/redes/{rede}/linhas/{linha}/veiculos", dependencies=[Depends(exigir_chave)])
def veiculos_linha(rede: str, linha: str, r: Redis = Depends(get_redis)):
    """RF26: último estado dos veículos de uma linha (pelo route_id ou pelo nome curto, p. ex. 003)."""
    l = _linha(_rede_estatica(rede), linha)
    return {"rede": rede, "linha": _linha_json(l), "ultimoCiclo": estado.ultimo_ciclo(r, rede),
            "veiculos": [v for v in estado.veiculos(r, rede) if v.get("linha") == l.id]}


@app.get("/api/redes/{rede}/linhas/{linha}/previsoes", dependencies=[Depends(exigir_chave)])
def previsoes_linha(rede: str, linha: str, r: Redis = Depends(get_redis)):
    """RF26: próximas chegadas dos veículos da linha a cada paragem do percurso, com hora prevista e planeada."""
    base = _rede_estatica(rede)
    l = _linha(base, linha)
    nomes = {p["id"]: p["nome"] for p in base.paragens}
    lista = estado.previsoes_linha(r, rede, l.id, base.paragens_linha.get(l.id, []), int(time.time()))
    for p in lista:
        p["nomeParagem"] = nomes.get(p["paragem"], "")
        p["destino"] = base.destinos.get(p.get("viagem"), "")
    return {"rede": rede, "linha": _linha_json(l), "previsoes": lista}


@app.get("/api/paragens/{paragem}/previsoes", dependencies=[Depends(exigir_chave)])
def previsoes_paragem(paragem: str, rede: str = "guimabus", r: Redis = Depends(get_redis)):
    """Próximas chegadas à paragem, com a hora prevista e a planeada (RF20), o nome curto, a cor da linha e o destino."""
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
