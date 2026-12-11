"""RF04 (redes), RF20 (hora planeada), RF21 (paragens de uma linha) e RF26 (veículos e previsões por linha)."""
import json
import time

import fakeredis
import pytest
from fastapi.testclient import TestClient

from app import config, gtfs_estatico, main
from app.main import app, get_redis

CHAVE = {"X-API-Key": "dev-key-simmap"}


@pytest.fixture
def gtfs(tmp_path, monkeypatch):
    """Rede 'teste': linha R1 (003) serve A → B, linha R2 (004) serve B → C."""
    pasta = tmp_path / "teste"
    pasta.mkdir()
    ficheiros = {
        "agency.txt": "agency_name,agency_url,agency_timezone\nTransportes Teste,https://x.pt,Europe/Lisbon\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nA,Paragem A,41.44,-8.29\nB,Paragem B,41.45,-8.30\n"
                     "C,Paragem C,41.46,-8.31\n",
        "routes.txt": "route_id,route_short_name,route_long_name,route_color\nR1,003,Linha Cidade,339933\n"
                      "R2,004,Linha Norte,0055AA\n",
        "trips.txt": "route_id,trip_id,trip_headsign\nR1,T1,Centro\nR2,T2,Norte\n",
        "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                          "T1,08:05:00,08:05:00,B,2\nT1,08:00:00,08:00:00,A,1\n"
                          "T2,09:00:00,09:00:00,B,1\nT2,09:07:00,09:07:00,C,2\n",
    }
    for nome, conteudo in ficheiros.items():
        (pasta / nome).write_text(conteudo, encoding="utf-8")
    (tmp_path / "redes.json").write_text(json.dumps({"teste": {"nome": "Rede Teste", "municipio": "Braga"}}),
                                         encoding="utf-8")
    (tmp_path / "nao-e-rede").mkdir()
    monkeypatch.setattr(config, "GTFS_DIR", str(tmp_path))
    gtfs_estatico.rede.cache_clear()
    yield
    gtfs_estatico.rede.cache_clear()


@pytest.fixture
def r():
    servidor = fakeredis.FakeRedis(decode_responses=True)
    agora = int(time.time())
    servidor.set("ciclo:teste", agora)
    for veiculo, linha, viagem, atraso in (("V1", "R1", "T1", 120), ("V2", "R2", "T2", 0)):
        servidor.hset("estado:teste", veiculo, json.dumps({
            "rede": "teste", "veiculo": veiculo, "linha": linha, "viagem": viagem, "latitude": 41.44,
            "longitude": -8.29, "instante": agora, "atraso": atraso, "origem": "simulado", "previsoes": []}))
    servidor.hset("previsoes:teste:B", "V1", json.dumps(
        {"veiculo": "V1", "linha": "R1", "viagem": "T1", "chegadaPrevista": agora + 300, "atraso": 120,
         "instante": agora}))
    servidor.hset("previsoes:teste:B", "V2", json.dumps(
        {"veiculo": "V2", "linha": "R2", "viagem": "T2", "chegadaPrevista": agora + 60, "atraso": 0,
         "instante": agora}))
    app.dependency_overrides[get_redis] = lambda: servidor
    yield agora
    app.dependency_overrides.pop(get_redis, None)


@pytest.fixture
def cliente(gtfs, r):
    return TestClient(app)


def test_paragens_por_linha(cliente):
    base = gtfs_estatico.rede("teste")
    assert base.paragens_linha == {"R1": ["A", "B"], "R2": ["B", "C"]}
    assert base.operador == "Transportes Teste"
    r = cliente.get("/api/redes/teste/paragens?linha=003", headers=CHAVE).json()
    assert [p["id"] for p in r["paragens"]] == ["A", "B"]
    assert cliente.get("/api/redes/teste/paragens?linha=X9", headers=CHAVE).status_code == 404


def test_veiculos_de_uma_linha_por_id_ou_nome_curto(cliente):
    for chave in ("R1", "003"):
        r = cliente.get(f"/api/redes/teste/linhas/{chave}/veiculos", headers=CHAVE).json()
        assert [v["veiculo"] for v in r["veiculos"]] == ["V1"]
        assert r["linha"]["nomeCurto"] == "003"
    assert cliente.get("/api/redes/teste/linhas/999/veiculos", headers=CHAVE).status_code == 404
    assert cliente.get("/api/redes/teste/linhas/003/veiculos").status_code == 401


def test_previsoes_de_uma_linha(cliente, r):
    res = cliente.get("/api/redes/teste/linhas/004/previsoes", headers=CHAVE).json()
    [p] = res["previsoes"]
    assert (p["paragem"], p["nomeParagem"], p["veiculo"], p["destino"]) == ("B", "Paragem B", "V2", "Norte")
    assert p["chegadaPlaneada"] == p["chegadaPrevista"] == r + 60


def test_previsoes_da_paragem_com_hora_planeada(cliente, r):
    lista = cliente.get("/api/paragens/B/previsoes?rede=teste", headers=CHAVE).json()["previsoes"]
    v1 = next(p for p in lista if p["veiculo"] == "V1")
    assert v1["chegadaPrevista"] == r + 300
    assert v1["chegadaPlaneada"] == r + 180       # 2 min de atraso


def test_lista_de_redes(cliente, monkeypatch):
    monkeypatch.setattr(main, "_redes_importadas", lambda: {"teste": "2026-12-11T15:52:00+00:00"})
    [rede] = cliente.get("/api/redes", headers=CHAVE).json()["redes"]
    assert rede == {"id": "teste", "nome": "Rede Teste", "municipio": "Braga", "operador": "Transportes Teste",
                    "importadaEm": "2026-12-11T15:52:00+00:00", "linhas": 2, "paragens": 3}
    assert cliente.get("/api/redes").status_code == 401


def test_lista_de_redes_sem_base_de_dados(cliente, monkeypatch):
    monkeypatch.setattr(main, "_redes_importadas", dict)
    [rede] = cliente.get("/api/redes", headers=CHAVE).json()["redes"]
    assert rede["importadaEm"] is None and rede["linhas"] == 2
