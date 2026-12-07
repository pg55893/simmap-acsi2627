import json
import time

import fakeredis
import pytest
from fastapi.testclient import TestClient

from app import config, gtfs_estatico
from app.main import app, get_redis

CHAVE = {"X-API-Key": "dev-key-simmap"}


@pytest.fixture
def gtfs(tmp_path, monkeypatch):
    """Rede 'teste' com 3 paragens, das quais só 2 servidas por viagens, e uma estação (location_type 1)."""
    pasta = tmp_path / "teste"
    pasta.mkdir()
    (pasta / "stops.txt").write_text(
        "stop_id,stop_name,stop_lat,stop_lon,location_type\n"
        "A,Paragem A,41.44,-8.29,0\nB,\"Paragem B, Norte\",41.45,-8.30,\nC,Paragem sem viagens,41.46,-8.31,0\n"
        "E,Estação,41.44,-8.29,1\n", encoding="utf-8")
    (pasta / "stop_times.txt").write_text(
        "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nT1,08:00:00,08:00:00,A,1\nT1,08:05:00,08:05:00,B,2\n"
        "T1,08:06:00,08:06:00,E,3\n", encoding="utf-8")
    (pasta / "routes.txt").write_text(
        "route_id,route_short_name,route_long_name,route_color\nR1,003,Linha Cidade,339933\n", encoding="utf-8")
    (pasta / "trips.txt").write_text("route_id,trip_id,trip_headsign\nR1,T1,ALAMEDA\n", encoding="utf-8")
    monkeypatch.setattr(config, "GTFS_DIR", str(tmp_path))
    gtfs_estatico.rede.cache_clear()
    yield
    gtfs_estatico.rede.cache_clear()


@pytest.fixture
def r():
    servidor = fakeredis.FakeRedis(decode_responses=True)
    app.dependency_overrides[get_redis] = lambda: servidor
    yield servidor
    app.dependency_overrides.pop(get_redis, None)


@pytest.fixture
def cliente(gtfs, r):
    return TestClient(app)


def test_paragens_so_as_servidas_e_sem_estacoes(cliente):
    assert cliente.get("/api/redes/teste/paragens").status_code == 401
    res = cliente.get("/api/redes/teste/paragens", headers=CHAVE)
    assert res.status_code == 200
    paragens = res.json()["paragens"]
    assert [p["id"] for p in paragens] == ["A", "B"]
    assert paragens[1] == {"id": "B", "nome": "Paragem B, Norte", "latitude": 41.45, "longitude": -8.30}


def test_rede_desconhecida_404(cliente):
    assert cliente.get("/api/redes/nao-existe/paragens", headers=CHAVE).status_code == 404
    assert cliente.get("/api/redes/..%2Fetc/paragens", headers=CHAVE).status_code == 404


def test_linhas_com_nome_curto_e_cor(cliente):
    linhas = cliente.get("/api/redes/teste/linhas", headers=CHAVE).json()["linhas"]
    assert linhas == [{"id": "R1", "nomeCurto": "003", "nome": "Linha Cidade", "cor": "339933"}]


def test_previsoes_com_linha_destino_e_sem_antigas(cliente, r):
    agora = int(time.time())
    r.set("ciclo:teste", agora)
    r.hset("previsoes:teste:B", "V001", json.dumps(
        {"veiculo": "V001", "linha": "R1", "viagem": "T1", "chegadaPrevista": agora + 240, "atraso": 60,
         "instante": agora}))
    r.hset("previsoes:teste:B", "V002", json.dumps(
        {"veiculo": "V002", "linha": "R1", "viagem": "T1", "chegadaPrevista": agora + 120, "atraso": 0,
         "instante": agora - 600}))   # veículo que já mudou de viagem: previsão antiga
    r.hset("previsoes:teste:B", "V003", json.dumps(
        {"veiculo": "V003", "linha": "R1", "viagem": "T1", "chegadaPrevista": agora - 5, "atraso": 0,
         "instante": agora}))         # já passou
    res = cliente.get("/api/paragens/B/previsoes", params={"rede": "teste"}, headers=CHAVE)
    previsoes = res.json()["previsoes"]
    assert [p["veiculo"] for p in previsoes] == ["V001"]
    assert previsoes[0]["nomeCurto"] == "003"
    assert previsoes[0]["cor"] == "339933"
    assert previsoes[0]["destino"] == "ALAMEDA"
