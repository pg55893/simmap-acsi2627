"""Chaves de API em PostgreSQL (issue #8, M05, DC11)."""
import io
import os
import uuid

import fakeredis
import pytest
from fastapi.testclient import TestClient

from app import chaves
from app.main import app, get_redis, get_validador

CHAVE_DEV = "dev-key-simmap"   # semeada em conftest.py
URL = "/api/redes/guimabus/veiculos"


@pytest.fixture
def cliente():
    app.dependency_overrides[get_redis] = lambda: fakeredis.FakeRedis(decode_responses=True)
    yield TestClient(app)
    app.dependency_overrides.pop(get_redis, None)


def pedir(cliente, chave):
    return cliente.get(URL, headers={"X-API-Key": chave}).status_code


def criar(repo, consumidor="teste"):
    saida = io.StringIO()
    assert chaves.main(["criar", consumidor], repositorio=repo, saida=saida) == 0
    chave = saida.getvalue().splitlines()[1]
    return chave, chaves.hash_chave(chave)


def test_so_o_hash_fica_guardado(repo_chaves):
    chave, h = criar(repo_chaves, "app-demo")
    assert h == chaves.hash_chave(chave) and len(h) == 64
    assert chave not in repo_chaves.linhas
    assert all(chave not in str(linha) for linha in repo_chaves.linhas.values())


def test_chave_valida_200(cliente, repo_chaves):
    chave, _ = criar(repo_chaves)
    assert pedir(cliente, chave) == 200
    assert pedir(cliente, CHAVE_DEV) == 200


def test_chave_invalida_401(cliente):
    assert pedir(cliente, "smp_nao-existe") == 401
    assert cliente.get(URL).status_code == 401


def test_chave_revogada_401(cliente, repo_chaves, validador):
    chave, h = criar(repo_chaves)
    assert pedir(cliente, chave) == 200
    saida = io.StringIO()
    assert chaves.main(["revogar", h[:12]], repositorio=repo_chaves, saida=saida) == 0
    assert "revogada" in saida.getvalue()
    validador.limpar_cache()
    assert pedir(cliente, chave) == 401


def test_revogacao_vale_quando_a_cache_expira(cliente, repo_chaves, relogio):
    chave, h = criar(repo_chaves)
    assert pedir(cliente, chave) == 200
    repo_chaves.revogar(h[:12])
    relogio.agora += 29
    assert pedir(cliente, chave) == 200      # ainda em cache
    relogio.agora += 2
    assert pedir(cliente, chave) == 401


def test_cache_evita_ir_a_base_de_dados(cliente, repo_chaves):
    for _ in range(5):
        assert pedir(cliente, CHAVE_DEV) == 200
        assert pedir(cliente, "errada") == 401
    assert repo_chaves.consultas == 2


def test_base_de_dados_em_baixo(cliente, repo_chaves, relogio):
    assert pedir(cliente, CHAVE_DEV) == 200
    repo_chaves.em_baixo = True
    relogio.agora += 60
    assert pedir(cliente, CHAVE_DEV) == 200          # último resultado conhecido
    assert pedir(cliente, "nunca-vista") == 503
    assert cliente.get("/gtfs-rt/guimabus/vehicle-positions").status_code == 200   # feed aberto não depende


def test_semear_nao_reativa_chave_revogada(repo_chaves):
    h = chaves.hash_chave(CHAVE_DEV)
    repo_chaves.revogar(h[:12])
    assert chaves.semear(repo_chaves, [CHAVE_DEV]) == 0
    assert repo_chaves.linhas[h]["ativa"] is False


def test_revogar_com_prefixo_curto_ou_inexistente(repo_chaves):
    assert chaves.main(["revogar", "abc"], repositorio=repo_chaves, saida=io.StringIO()) == 2
    assert chaves.main(["revogar", "ffffffffffff"], repositorio=repo_chaves, saida=io.StringIO()) == 2


def test_listar_nao_mostra_chaves(repo_chaves):
    chave, h = criar(repo_chaves, "operador-x")
    saida = io.StringIO()
    assert chaves.main(["listar"], repositorio=repo_chaves, saida=saida) == 0
    assert h[:12] in saida.getvalue() and "operador-x" in saida.getvalue()
    assert chave not in saida.getvalue() and h not in saida.getvalue()


@pytest.mark.skipif(not os.getenv("DB_HOST"), reason="sem PostgreSQL (DB_HOST): corre na CI")
def test_postgres_criar_validar_revogar(cliente):
    repo = chaves.RepositorioPostgres.de_config()
    v = chaves.ValidadorChaves(repo, ttl_s=30)
    app.dependency_overrides[get_validador] = lambda: v
    h = None
    try:
        chave, h = criar(repo, f"teste-ci-{uuid.uuid4().hex[:8]}")
        assert pedir(cliente, chave) == 200
        assert pedir(cliente, "smp_" + uuid.uuid4().hex) == 401
        assert repo.revogar(h[:12])["hash"] == h
        v.limpar_cache()
        assert pedir(cliente, chave) == 401
        assert chaves.semear(repo, [chave]) == 0
        assert not repo.ativa(h)
    finally:
        if h:
            repo._executar("DELETE FROM chave_api WHERE hash = %s", (h,))
        repo.fechar()
