from datetime import datetime, timezone

import pytest

from app import chaves
from app.main import app, get_validador

CHAVE_DEV = "dev-key-simmap"


class RepositorioMemoria:
    """Substitui a tabela chave_api nos testes. `em_baixo = True` simula o PostgreSQL indisponível."""

    def __init__(self):
        self.linhas: dict[str, dict] = {}
        self.em_baixo = False
        self.consultas = 0

    def _verificar(self):
        if self.em_baixo:
            raise chaves.ChavesIndisponiveis("PostgreSQL em baixo (simulado)")

    def ativa(self, hash_):
        self._verificar()
        self.consultas += 1
        linha = self.linhas.get(hash_)
        return bool(linha and linha["ativa"])

    def inserir(self, hash_, consumidor):
        self._verificar()
        if hash_ in self.linhas:
            return False
        self.linhas[hash_] = {"hash": hash_, "consumidor": consumidor, "ativa": True,
                              "criadaEm": datetime.now(timezone.utc)}
        return True

    def revogar(self, prefixo):
        self._verificar()
        prefixo = chaves._validar_prefixo(prefixo)
        alvo = [h for h in self.linhas if h.startswith(prefixo)]
        if len(alvo) != 1:
            raise chaves.PrefixoInvalido(f"{len(alvo)} chaves começam por esse hash")
        self.linhas[alvo[0]]["ativa"] = False
        return {"hash": alvo[0], "consumidor": self.linhas[alvo[0]]["consumidor"]}

    def listar(self):
        self._verificar()
        return list(self.linhas.values())


class Relogio:
    def __init__(self):
        self.agora = 1000.0

    def __call__(self):
        return self.agora


@pytest.fixture
def repo_chaves():
    repo = RepositorioMemoria()
    chaves.semear(repo, [CHAVE_DEV])
    return repo


@pytest.fixture
def relogio():
    return Relogio()


@pytest.fixture(autouse=True)
def validador(repo_chaves, relogio):
    """Todos os testes da API usam a tabela em memória (com a chave de desenvolvimento) e um relógio controlado."""
    v = chaves.ValidadorChaves(repo_chaves, ttl_s=30, relogio=relogio)
    app.dependency_overrides[get_validador] = lambda: v
    yield v
    app.dependency_overrides.pop(get_validador, None)
