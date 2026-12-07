import json
import time

import fakeredis
import pytest
from fastapi.testclient import TestClient
from google.transit import gtfs_realtime_pb2 as rt

from app.main import app, get_redis

CHAVE = {"X-API-Key": "dev-key-simmap"}


@pytest.fixture
def r():
    servidor = fakeredis.FakeRedis(decode_responses=True)
    agora = int(time.time())
    e = {
        "rede": "guimabus", "veiculo": "V001", "viagem": "GUI1-1", "linha": "GUI1",
        "latitude": 41.44, "longitude": -8.29, "instante": agora, "atraso": 45,
        "previsoes": [{"paragem": "GUI543", "sequencia": 2, "chegadaPrevista": agora + 60}],
        "origem": "simulado",
    }
    servidor.hset("estado:guimabus", "V001", json.dumps(e))
    servidor.set("ciclo:guimabus", agora)
    servidor.hset("previsoes:guimabus:GUI543", "V001", json.dumps(
        {"veiculo": "V001", "linha": "GUI1", "viagem": "GUI1-1", "chegadaPrevista": agora + 60, "atraso": 45}))
    servidor.set("indicadores:guimabus", json.dumps({
        "rede": "guimabus", "instante": agora, "janelaS": 300, "pontualMinS": -60, "pontualMaxS": 300,
        "global": {"linha": "*", "nomeCurto": "rede", "cor": None, "observacoes": 4, "veiculos": 3,
                   "atrasoMedioS": 172.5, "pontualidadePct": 75.0},
        "linhas": [{"linha": "GUI1", "nomeCurto": "003", "cor": "339933", "observacoes": 2, "veiculos": 2,
                    "atrasoMedioS": 300.0, "pontualidadePct": 50.0}],
    }))
    app.dependency_overrides[get_redis] = lambda: servidor
    yield servidor
    app.dependency_overrides.clear()


@pytest.fixture
def cliente(r):
    return TestClient(app)


def test_health(cliente):
    assert cliente.get("/health").json()["estado"] == "ok"


def test_api_sem_chave_devolve_401(cliente):
    assert cliente.get("/api/redes/guimabus/veiculos").status_code == 401
    assert cliente.get("/api/redes/guimabus/veiculos", headers={"X-API-Key": "errada"}).status_code == 401


def test_veiculos_com_chave(cliente):
    res = cliente.get("/api/redes/guimabus/veiculos", headers=CHAVE)
    assert res.status_code == 200
    assert res.json()["veiculos"][0]["veiculo"] == "V001"


def test_previsoes_paragem(cliente):
    res = cliente.get("/api/paragens/GUI543/previsoes", headers=CHAVE)
    assert res.status_code == 200
    assert res.json()["previsoes"][0]["veiculo"] == "V001"


def test_feed_vehicle_positions_protobuf(cliente):
    res = cliente.get("/gtfs-rt/guimabus/vehicle-positions")
    assert res.headers["content-type"] == "application/x-protobuf"
    feed = rt.FeedMessage()
    feed.ParseFromString(res.content)
    assert feed.header.gtfs_realtime_version == "2.0"
    assert feed.entity[0].vehicle.position.latitude == pytest.approx(41.44)


def test_feed_trip_updates(cliente):
    feed = rt.FeedMessage()
    feed.ParseFromString(cliente.get("/gtfs-rt/guimabus/trip-updates").content)
    tu = feed.entity[0].trip_update
    assert tu.trip.trip_id == "GUI1-1"
    assert tu.delay == 45
    assert tu.stop_time_update[0].stop_id == "GUI543"


def test_veiculo_que_saiu_de_circulacao_nao_aparece(cliente, r):
    antigo = int(time.time()) - 600
    r.hset("estado:guimabus", "V099", json.dumps({
        "rede": "guimabus", "veiculo": "V099", "viagem": "GUI1-1", "linha": "GUI1",
        "latitude": 41.44, "longitude": -8.29, "instante": antigo, "atraso": 0, "previsoes": [], "origem": "simulado"}))
    ids = [v["veiculo"] for v in cliente.get("/api/redes/guimabus/veiculos", headers=CHAVE).json()["veiculos"]]
    assert ids == ["V001"]
    feed = rt.FeedMessage()
    feed.ParseFromString(cliente.get("/gtfs-rt/guimabus/vehicle-positions").content)
    assert [e.id for e in feed.entity] == ["V001"]


def test_indicadores(cliente):
    assert cliente.get("/api/redes/guimabus/indicadores").status_code == 401
    res = cliente.get("/api/redes/guimabus/indicadores", headers=CHAVE)
    assert res.status_code == 200
    assert res.json()["global"]["pontualidadePct"] == 75.0
    assert res.json()["linhas"][0]["nomeCurto"] == "003"
    assert cliente.get("/api/redes/outra/indicadores", headers=CHAVE).status_code == 404


# Regras do GTFS-Realtime Validator (issue #9)
from app import gtfs_rt  # noqa: E402


def _estado(veiculo="V001", instante=1000, previsoes=None):
    return {"rede": "guimabus", "veiculo": veiculo, "viagem": "GUI1-1", "linha": "GUI1",
            "latitude": 41.44, "longitude": -8.29, "instante": instante, "atraso": 30,
            "previsoes": previsoes or [{"paragem": "GUI543", "sequencia": 2, "chegadaPrevista": instante + 60}],
            "origem": "simulado"}


def test_cabecalho_nunca_anterior_as_entidades_e012():
    estados = [_estado(instante=1000), _estado("V002", instante=1015)]
    for feed in (gtfs_rt.vehicle_positions(estados, 1000), gtfs_rt.trip_updates(estados, 1000)):
        assert feed.header.timestamp == 1015
    assert gtfs_rt.vehicle_positions([], 990).header.timestamp == 990


def test_chegadas_estritamente_crescentes_e022():
    previsoes = [{"paragem": "C", "sequencia": 4, "chegadaPrevista": 1120},
                 {"paragem": "A", "sequencia": 2, "chegadaPrevista": 1060},
                 {"paragem": "B", "sequencia": 3, "chegadaPrevista": 1060}]
    stus = gtfs_rt.trip_updates([_estado(previsoes=previsoes)], 1000).entity[0].trip_update.stop_time_update
    assert [s.stop_sequence for s in stus] == [2, 3, 4]
    assert [s.arrival.time for s in stus] == [1060, 1061, 1120]


def test_schedule_relationship_preenchido_w009():
    estados = [_estado()]
    vp = gtfs_rt.vehicle_positions(estados, 1000).entity[0].vehicle
    tu = gtfs_rt.trip_updates(estados, 1000).entity[0].trip_update
    assert vp.trip.HasField("schedule_relationship") and tu.trip.HasField("schedule_relationship")
    assert vp.trip.schedule_relationship == rt.TripDescriptor.SCHEDULED
    assert all(s.HasField("schedule_relationship") for s in tu.stop_time_update)
