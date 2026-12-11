"""Importador GTFS → PostGIS (issue #7, DC10): filtros, validação (RF02), serviço e endpoints."""
import os
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import importador
from app.main import app

ADMIN = {"X-API-Key": "dev-admin-simmap"}        # semeada em conftest.py
CONSUMIDOR = {"X-API-Key": "dev-key-simmap"}
GTFS_REAL = Path(__file__).resolve().parents[2] / "data" / "gtfs"

MINIMO = {
    "agency.txt": "agency_id,agency_name,agency_url,agency_timezone\nA,Rede Teste,https://x.pt,Europe/Lisbon\n",
    "stops.txt": "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\n"
                 "P1,Paragem 1,41.44,-8.29,0,\nP2,Paragem 2,41.45,-8.30,0,\nP3,Paragem 3,41.46,-8.31,0,\n",
    "routes.txt": "route_id,route_short_name,route_long_name,route_color\nL1,001,Linha 1,339933\nL2,002,Linha 2,\n",
    "trips.txt": "route_id,service_id,trip_id,direction_id,shape_id,trip_headsign\n"
                 "L1,S1,V1,0,F1,Centro\nL1,S1,V2,1,F1,Centro\nL2,S1,V3,0,,Norte\n",
    "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                      "V1,07:00:00,07:00:00,P1,1\nV1,07:05:00,07:05:00,P2,2\n"
                      "V2,25:10:00,25:10:00,P2,1\nV2,25:15:00,25:15:00,P3,2\n"
                      "V3,08:00:00,08:00:00,P1,1\nV3,08:09:00,08:09:00,P3,2\n",
    "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                    "S1,1,1,1,1,1,0,0,20260101,20261231\n",
    "shapes.txt": "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\nF1,41.45,-8.30,2\nF1,41.44,-8.29,1\n",
}


def gtfs(pasta: Path, nome: str = "teste", **alteracoes) -> Path:
    destino = pasta / nome
    destino.mkdir(parents=True)
    for ficheiro, conteudo in {**MINIMO, **alteracoes}.items():
        if conteudo is not None:
            (destino / ficheiro).write_text(conteudo, encoding="utf-8")
    return destino


def processar(origem: Path, rede: str = "teste") -> importador.Contexto:
    ctx = importador.Contexto(rede, origem)
    return importador.executar(ctx, [importador.ler, importador.validar, importador.transformar])


def regras(lista):
    return {p["regra"]: p for p in lista}


# ---------------------------------------------------------------- filtros

def test_gtfs_valido_gera_os_registos_de_cada_tabela(tmp_path):
    ctx = processar(gtfs(tmp_path))
    assert ctx.relatorio.erros == []
    # a viagem V3 (linha L2) não traz traçado: recebe um aproximado (RF03)
    assert ctx.contagens == {"paragem": 3, "linha": 2, "forma": 2, "viagem": 3, "passagem": 6}
    assert ctx.nome_rede == "Rede Teste"
    assert ctx.registos["paragem"][0] == ("teste", "P1", "Paragem 1", "SRID=4326;POINT(-8.29 41.44)")
    # pontos do traçado ordenados por shape_pt_sequence
    assert ctx.registos["forma"][0][2:] == ("SRID=4326;LINESTRING(-8.29 41.44,-8.3 41.45)", False)
    # horas depois da meia-noite (25:10:00) são válidas no GTFS
    assert ("teste", "V2", 1, "P2", 25 * 3600 + 600, 25 * 3600 + 600) in ctx.registos["passagem"]
    assert [f["fase"] for f in ctx.fases] == ["ler", "validar", "transformar"]


def test_tracado_aproximado_a_partir_das_paragens(tmp_path):
    trips = MINIMO["trips.txt"] + "L2,S1,V4,1,,Sul\n"
    stop_times = MINIMO["stop_times.txt"] + "V4,09:00:00,09:00:00,P1,1\nV4,09:09:00,09:09:00,P3,2\n"
    ctx = processar(gtfs(tmp_path, **{"trips.txt": trips, "stop_times.txt": stop_times}))
    aprox = [fm for fm in ctx.registos["forma"] if fm[3]]
    assert aprox == [("teste", "aprox-L2-1", "SRID=4326;LINESTRING(-8.29 41.44,-8.31 41.46)", True)]
    viagens = {v[1]: v[5] for v in ctx.registos["viagem"]}
    assert viagens["V3"] == viagens["V4"] == "aprox-L2-1"        # mesma sequência P1 → P3: um só traçado
    assert viagens["V1"] == "F1"
    aviso = regras(ctx.relatorio.avisos)["traçado aproximado gerado a partir das paragens"]
    assert aviso["exemplos"] == ["1 traçados para as linhas L2"]


def test_avisos_linha_sem_tracado_e_viagem_sem_horario(tmp_path):
    trips = MINIMO["trips.txt"] + "L2,S1,V4,0,,Sul\n"
    ctx = processar(gtfs(tmp_path, **{"trips.txt": trips}))
    avisos = regras(ctx.relatorio.avisos)
    assert ctx.relatorio.erros == []
    assert avisos["linha sem traçado"]["exemplos"] == ["L2"]
    assert avisos["viagem sem horário"]["exemplos"] == ["V4"]


def test_gtfs_em_zip(tmp_path):
    pasta = gtfs(tmp_path, "origem")
    zip_ = tmp_path / "teste.zip"
    with zipfile.ZipFile(zip_, "w") as z:
        for f in pasta.iterdir():
            z.write(f, f"gtfs/{f.name}")
    assert importador.origem_da_rede("teste", tmp_path) == zip_
    assert processar(zip_).contagens["passagem"] == 6


@pytest.mark.parametrize("alteracao, regra", [
    ({"stops.txt": None}, "ficheiro obrigatório em falta"),
    ({"calendar.txt": None}, "ficheiro obrigatório em falta"),
    ({"routes.txt": "route_short_name\n001\n"}, "coluna obrigatória em falta"),
    ({"stops.txt": MINIMO["stops.txt"] + "P1,Repetida,41.4,-8.2,0,\n"}, "stop_id repetido"),
    ({"stops.txt": MINIMO["stops.txt"] + "P4,Sem coordenadas,,,0,\n"}, "paragem sem coordenadas válidas"),
    ({"trips.txt": MINIMO["trips.txt"] + "L9,S1,V5,0,,X\n"}, "viagem de uma linha inexistente"),
    ({"stop_times.txt": MINIMO["stop_times.txt"] + "V1,07:09:00,07:09:00,P9,3\n"}, "horário numa paragem inexistente"),
    ({"stop_times.txt": MINIMO["stop_times.txt"] + "V9,07:09:00,07:09:00,P1,1\n"}, "horário de uma viagem inexistente"),
    ({"stop_times.txt": MINIMO["stop_times.txt"] + "V1,7h09,7h09,P3,3\n"}, "hora mal formada"),
])
def test_erros_de_validacao_param_a_importacao(tmp_path, alteracao, regra):
    with pytest.raises(importador.ImportacaoInvalida):
        processar(gtfs(tmp_path, **alteracao))


def test_relatorio_agrupa_por_regra_e_limita_exemplos():
    rel = importador.Relatorio()
    for i in range(25):
        rel.erro("hora mal formada", "stop_times.txt", f"V{i}")
    [p] = rel.erros
    assert p["quantidade"] == 25 and len(p["exemplos"]) == importador.EXEMPLOS_MAX


def test_nome_de_rede_invalido_ou_sem_gtfs(tmp_path):
    for nome in ("../etc", "Rede", "nao-existe"):
        with pytest.raises(importador.RedeDesconhecida):
            importador.origem_da_rede(nome, tmp_path)


def test_rede_guimabus_valida_sem_erros():
    ctx = processar(GTFS_REAL / "guimabus", "guimabus")
    assert ctx.relatorio.erros == []
    assert ctx.contagens["passagem"] > 80_000 and ctx.contagens["viagem"] > 2_000


# ---------------------------------------------------------------- serviço e endpoints

class Memoria:
    """Registo das importações e carregador em memória."""

    def __init__(self, falhar_carga=False):
        self.importacoes: dict[int, dict] = {}
        self.carregado: dict[str, dict] = {}
        self.falhar_carga = falhar_carga

    def criar(self, rede, origem):
        if any(i["rede"] == rede and i["estado"] == "em_curso" for i in self.importacoes.values()):
            return None
        id_ = len(self.importacoes) + 1
        self.importacoes[id_] = {"id": id_, "rede": rede, "origem": origem, "estado": "em_curso"}
        return id_

    def terminar(self, id_, estado, fases, erros, avisos, contagens):
        self.importacoes[id_].update(estado=estado, fases=fases, erros=erros, avisos=avisos, contagens=contagens)

    def ler(self, id_):
        return self.importacoes.get(id_)

    def substituir(self, rede, nome, registos):
        if self.falhar_carga:
            raise RuntimeError("ligação perdida")
        self.carregado[rede] = {t: len(r) for t, r in registos.items()}


@pytest.fixture
def memoria():
    return Memoria()


@pytest.fixture
def cliente(tmp_path, memoria):
    gtfs(tmp_path)
    gtfs(tmp_path, "invalida", **{"stops.txt": None})
    pendentes = []
    servico = importador.ServicoImportacao(memoria, memoria, executor=pendentes.append, pasta_gtfs=str(tmp_path))
    app.dependency_overrides[importador.get_servico_importacao] = lambda: servico
    yield TestClient(app), pendentes
    app.dependency_overrides.pop(importador.get_servico_importacao, None)


def test_so_administradores_importam(cliente):
    c, _ = cliente
    assert c.post("/admin/redes/teste/importacoes").status_code == 401
    assert c.post("/admin/redes/teste/importacoes", headers=CONSUMIDOR).status_code == 403
    assert c.get("/admin/importacoes/1", headers=CONSUMIDOR).status_code == 403


def test_importacao_em_segundo_plano(cliente, memoria):
    c, pendentes = cliente
    r = c.post("/admin/redes/teste/importacoes", headers=ADMIN)
    assert r.status_code == 202 and r.headers["location"] == "/admin/importacoes/1"
    assert r.json() == {"id": 1, "rede": "teste", "estado": "em_curso"}
    assert c.get("/admin/importacoes/1", headers=ADMIN).json()["estado"] == "em_curso"
    # uma segunda importação da mesma rede enquanto a primeira corre
    assert c.post("/admin/redes/teste/importacoes", headers=ADMIN).status_code == 409

    pendentes.pop()()        # o trabalho em segundo plano corre
    imp = c.get("/admin/importacoes/1", headers=ADMIN).json()
    assert imp["estado"] == "concluida"
    assert [f["fase"] for f in imp["fases"]] == ["ler", "validar", "transformar", "carregar"]
    assert imp["contagens"]["passagem"] == 6
    assert memoria.carregado["teste"]["viagem"] == 3


def test_gtfs_invalido_nao_toca_na_base_de_dados(cliente, memoria):
    c, pendentes = cliente
    c.post("/admin/redes/invalida/importacoes", headers=ADMIN)
    pendentes.pop()()
    imp = c.get("/admin/importacoes/1", headers=ADMIN).json()
    assert imp["estado"] == "invalida"
    assert regras(imp["erros"])["ficheiro obrigatório em falta"]["exemplos"] == ["stops.txt"]
    assert memoria.carregado == {}


def test_falha_na_carga_fica_registada(tmp_path):
    gtfs(tmp_path)
    mem = Memoria(falhar_carga=True)
    servico = importador.ServicoImportacao(mem, mem, executor=lambda t: t(), pasta_gtfs=str(tmp_path))
    servico.iniciar("teste")
    imp = mem.ler(1)
    assert imp["estado"] == "falhou" and imp["erros"][0]["regra"] == "erro inesperado"


def test_rede_ou_importacao_desconhecida(cliente):
    c, _ = cliente
    assert c.post("/admin/redes/nao-existe/importacoes", headers=ADMIN).status_code == 404
    assert c.get("/admin/importacoes/99", headers=ADMIN).status_code == 404


# ---------------------------------------------------------------- PostgreSQL/PostGIS real

@pytest.mark.skipif(not os.getenv("DB_HOST"), reason="sem PostgreSQL (DB_HOST): corre na CI")
def test_importa_a_guimabus_para_o_postgis():
    pg = importador.PostgresImportacao.de_config()
    pg.garantir_esquema()
    servico = importador.ServicoImportacao(pg, pg, executor=lambda t: t(), pasta_gtfs=str(GTFS_REAL))
    for _ in range(2):    # a segunda importação substitui a primeira, sem duplicar
        imp = pg.ler(servico.iniciar("guimabus"))
        assert imp["estado"] == "concluida", imp["erros"]
        assert imp["duracao_s"] < 120      # RNF16
    import psycopg

    with psycopg.connect(pg.conninfo) as conn:
        n_passagens, = conn.execute("SELECT count(*) FROM passagem WHERE rede = 'guimabus'").fetchone()
        validos, = conn.execute("SELECT bool_and(ST_IsValid(tracado)) FROM forma WHERE rede = 'guimabus'").fetchone()
        dentro, = conn.execute(
            "SELECT count(*) FROM paragem WHERE rede = 'guimabus' "
            "AND ST_Within(posicao, ST_MakeEnvelope(-8.6, 41.2, -8.0, 41.7, 4326))").fetchone()
    assert n_passagens == imp["contagens"]["passagem"]
    assert validos and dentro > 1000
