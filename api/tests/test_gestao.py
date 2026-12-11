"""Endpoints de gestão: cenário ativo e fonte por rede (issue #17, DC05)."""
import os

import fakeredis
import pytest
from fastapi.testclient import TestClient

from app import gestao
from app.bd import BaseDados, BaseDadosIndisponivel
from app.main import app, get_redis

ADMIN = {"X-API-Key": "dev-admin-simmap"}        # semeada em conftest.py
CONSUMIDOR = {"X-API-Key": "dev-key-simmap"}


class CenariosMemoria:
    def __init__(self):
        self.em_baixo = False
        self.lista = {"guimabus": [
            {"nome": "normal", "descricao": "Dia útil", "parametros": {"veiculos": 30}, "ativo": True},
            {"nome": "hora-de-ponta", "descricao": "Mais veículos", "parametros": {"veiculos": 60}, "ativo": False},
        ]}

    def _verificar(self):
        if self.em_baixo:
            raise BaseDadosIndisponivel("PostgreSQL em baixo (simulado)")

    def listar(self, rede):
        self._verificar()
        return [dict(c) for c in self.lista.get(rede, [])]

    def registar(self, rede, tipo, cenario, detalhe):
        self._verificar()

    def ativar(self, rede, nome):
        self._verificar()
        cenarios = self.lista.get(rede, [])
        if not any(c["nome"] == nome for c in cenarios):
            return False
        for c in cenarios:
            c["ativo"] = c["nome"] == nome
        return True


@pytest.fixture
def redis():
    return fakeredis.FakeRedis(decode_responses=True)


@pytest.fixture
def cenarios():
    return CenariosMemoria()


@pytest.fixture
def cliente(redis, cenarios):
    app.dependency_overrides[get_redis] = lambda: redis
    app.dependency_overrides[gestao.get_repositorio_cenarios] = lambda: cenarios
    yield TestClient(app)
    app.dependency_overrides.pop(get_redis, None)
    app.dependency_overrides.pop(gestao.get_repositorio_cenarios, None)


URL_CENARIO = "/admin/redes/guimabus/cenario"
URL_FONTE = "/admin/redes/guimabus/fonte"


def test_so_administradores(cliente):
    assert cliente.get(URL_CENARIO).status_code == 401
    assert cliente.get(URL_CENARIO, headers={"X-API-Key": "errada"}).status_code == 401
    assert cliente.get(URL_CENARIO, headers=CONSUMIDOR).status_code == 403
    assert cliente.put(URL_FONTE, json={"fonte": "real"}, headers=CONSUMIDOR).status_code == 403
    assert cliente.get(URL_CENARIO, headers=ADMIN).status_code == 200


def test_ler_e_mudar_cenario(cliente, cenarios):
    res = cliente.get(URL_CENARIO, headers=ADMIN).json()
    assert res["ativo"] == "normal"
    assert [c["nome"] for c in res["cenarios"]] == ["normal", "hora-de-ponta"]

    res = cliente.put(URL_CENARIO, json={"nome": "hora-de-ponta"}, headers=ADMIN)
    assert res.status_code == 200 and res.json() == {"rede": "guimabus", "ativo": "hora-de-ponta"}
    assert cliente.get(URL_CENARIO, headers=ADMIN).json()["ativo"] == "hora-de-ponta"


def test_cenario_ou_rede_inexistente_404(cliente):
    assert cliente.put(URL_CENARIO, json={"nome": "nao-existe"}, headers=ADMIN).status_code == 404
    assert cliente.get("/admin/redes/outra/cenario", headers=ADMIN).status_code == 404
    assert cliente.put("/admin/redes/outra/fonte", json={"fonte": "real"}, headers=ADMIN).status_code == 404


def test_base_de_dados_em_baixo_503(cliente, cenarios):
    cenarios.em_baixo = True
    assert cliente.get(URL_CENARIO, headers=ADMIN).status_code == 503
    assert cliente.put(URL_CENARIO, json={"nome": "normal"}, headers=ADMIN).status_code == 503
    assert cliente.get(URL_FONTE, headers=ADMIN).status_code == 200      # a fonte está no Redis


def test_fonte_por_omissao_simulada_e_troca(cliente, redis):
    assert cliente.get(URL_FONTE, headers=ADMIN).json() == {
        "rede": "guimabus", "fonte": "simulado", "circuito": None, "alerta": None}

    res = cliente.put(URL_FONTE, json={"fonte": "real"}, headers=ADMIN)
    assert res.status_code == 200 and res.json()["fonte"] == "real"
    assert redis.get("fonte:guimabus") == "real"       # chave que o motor e o conector leem (#11)

    redis.set("fonte:circuito:guimabus", "OPEN")
    redis.set("fonte:alerta:guimabus", "Fonte real indisponível: IOException")
    estado = cliente.get(URL_FONTE, headers=ADMIN).json()
    assert estado["circuito"] == "OPEN" and estado["alerta"].startswith("Fonte real indisponível")

    assert cliente.put(URL_FONTE, json={"fonte": "simulado"}, headers=ADMIN).json()["fonte"] == "simulado"


def test_fonte_invalida_422(cliente):
    assert cliente.put(URL_FONTE, json={"fonte": "outra"}, headers=ADMIN).status_code == 422
    assert cliente.put(URL_CENARIO, json={}, headers=ADMIN).status_code == 422


@pytest.mark.skipif(not os.getenv("DB_HOST"), reason="sem PostgreSQL (DB_HOST): corre na CI")
def test_postgres_ativar_cenario():
    """Com os cenários de exemplo do init.sql: ativar outro e repor o 'normal'."""
    repo = gestao.RepositorioCenariosPostgres(BaseDados.de_config())
    try:
        assert repo.ativar("guimabus", "hora-de-ponta")
        ativos = [c["nome"] for c in repo.listar("guimabus") if c["ativo"]]
        assert ativos == ["hora-de-ponta"]
        assert isinstance(repo.listar("guimabus")[0]["parametros"], dict)
        assert not repo.ativar("guimabus", "nao-existe")
        assert [c["nome"] for c in repo.listar("guimabus") if c["ativo"]] == ["hora-de-ponta"]
    finally:
        repo.ativar("guimabus", "normal")
