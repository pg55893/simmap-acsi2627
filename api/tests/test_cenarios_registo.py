"""RF10/RF06 (gerir cenários), RF27 (exportar histórico) e RNF18 (registo de cada simulação)."""
import json
import os
from datetime import UTC, datetime, timedelta

import fakeredis
import pytest
from fastapi.testclient import TestClient

from app import gestao, registador
from app.bd import BaseDados
from app.main import app, get_redis

ADMIN = {"X-API-Key": "dev-admin-simmap"}
CONSUMIDOR = {"X-API-Key": "dev-key-simmap"}
URL = "/admin/redes/guimabus"
T0 = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)


class Memoria:
    """Cenários, registo e histórico em memória (o mesmo contrato do RepositorioCenariosPostgres)."""

    def __init__(self):
        self.cenarios = {"normal": {"descricao": "Dia útil", "parametros": {"veiculos": 30}, "ativo": True},
                         "hora-de-ponta": {"descricao": "Mais veículos", "parametros": {"veiculos": 60, "velocidade": 0.7},
                                           "ativo": False}}
        self.eventos = []
        self.estados = [(T0 + timedelta(seconds=15 * i), f"V{i % 2}", "GUI1", "GUI1-1", 30, "simulado", 41.4, -8.3)
                        for i in range(8)]

    def listar(self, rede):
        return [{"nome": n, **c} for n, c in self.cenarios.items()]

    def ativar(self, rede, nome):
        if nome not in self.cenarios:
            return False
        anterior = next(n for n, c in self.cenarios.items() if c["ativo"])
        for n, c in self.cenarios.items():
            c["ativo"] = n == nome
        if anterior != nome:
            self.registar(rede, "fim", anterior, f"substituído por {nome}")
            self.registar(rede, "inicio", nome, "")
        return True

    def criar(self, rede, nome, descricao, parametros):
        if nome in self.cenarios:
            return False
        self.cenarios[nome] = {"descricao": descricao, "parametros": parametros, "ativo": False}
        self.registar(rede, "cenario-criado", nome, descricao)
        return True

    def atualizar(self, rede, nome, descricao, parametros):
        if nome not in self.cenarios:
            return False
        self.cenarios[nome].update(descricao=descricao, parametros=parametros)
        return True

    def apagar(self, rede, nome):
        if nome not in self.cenarios:
            return "nao-existe"
        if self.cenarios[nome]["ativo"]:
            return "ativo"
        del self.cenarios[nome]
        return "apagado"

    def registar(self, rede, tipo, cenario, detalhe):
        self.eventos.append({"id": len(self.eventos) + 1, "instante": T0 + timedelta(minutes=len(self.eventos)),
                             "tipo": tipo, "cenario": cenario, "detalhe": detalhe})

    def tem_inicio(self, rede):
        return any(e["tipo"] == "inicio" for e in self.eventos)

    def registo(self, rede, limite):
        return [{**e, "instante": e["instante"].isoformat()} for e in reversed(self.eventos)][:limite]

    def intervalo_simulacao(self, rede, id_):
        inicios = [e for e in self.eventos if e["tipo"] == "inicio"]
        atual = next((e for e in inicios if e["id"] == id_), None)
        if atual is None:
            return None
        seguinte = next((e for e in inicios if e["id"] > id_), None)
        return atual["instante"], seguinte["instante"] if seguinte else None

    def historico(self, rede, desde, ate):
        return iter([e for e in self.estados if desde <= e[0] < ate])


@pytest.fixture
def mem():
    return Memoria()


@pytest.fixture
def cliente(mem):
    redis = fakeredis.FakeRedis(decode_responses=True)
    app.dependency_overrides[get_redis] = lambda: redis
    app.dependency_overrides[gestao.get_repositorio_cenarios] = lambda: mem
    yield TestClient(app)
    app.dependency_overrides.pop(get_redis, None)
    app.dependency_overrides.pop(gestao.get_repositorio_cenarios, None)


# ---------------------------------------------------------------- RF10 / RF06

def test_criar_cenario_com_linhas_pelo_nome_curto(cliente, mem):
    r = cliente.post(f"{URL}/cenarios", headers=ADMIN, json={
        "nome": "obras-centro", "descricao": "Obras no centro",
        "parametros": {"veiculos": 40, "atrasoMedioS": 120, "linhasSuspensas": ["003"], "atrasoExtraLinhas": {"004": 600}}})
    assert r.status_code == 201
    p = mem.cenarios["obras-centro"]["parametros"]
    assert p["linhasSuspensas"] == ["GUI1"] and p["atrasoExtraLinhas"] == {"GUI2": 600} and p["veiculos"] == 40
    assert mem.cenarios["obras-centro"]["ativo"] is False
    assert cliente.post(f"{URL}/cenarios", headers=ADMIN, json={"nome": "obras-centro"}).status_code == 409


def test_duplicar_um_cenario_pre_definido(cliente, mem):
    r = cliente.post(f"{URL}/cenarios", headers=ADMIN, json={"nome": "ponta-sabado", "base": "hora-de-ponta"})
    assert r.status_code == 201
    assert mem.cenarios["ponta-sabado"]["parametros"]["veiculos"] == 60
    assert mem.cenarios["ponta-sabado"]["parametros"]["velocidade"] == 0.7
    assert mem.cenarios["ponta-sabado"]["descricao"].startswith("Cópia de hora-de-ponta")
    assert cliente.post(f"{URL}/cenarios", headers=ADMIN, json={"nome": "x-1", "base": "nao-ha"}).status_code == 404


@pytest.mark.parametrize("pedido", [
    {"nome": "Maiúsculas"}, {"nome": "a"}, {"nome": "ok-1", "parametros": {"veiculos": 9999}},
    {"nome": "ok-2", "parametros": {"velocidade": 0}}, {"nome": "ok-3", "parametros": {"campoDesconhecido": 1}},
    {"nome": "ok-4", "parametros": {"linhasSuspensas": ["999"]}},
])
def test_cenarios_invalidos(cliente, pedido):
    assert cliente.post(f"{URL}/cenarios", headers=ADMIN, json=pedido).status_code == 422


def test_editar_e_apagar(cliente, mem):
    r = cliente.put(f"{URL}/cenarios/hora-de-ponta", headers=ADMIN,
                    json={"descricao": "Ponta da tarde", "parametros": {"veiculos": 80}})
    assert r.status_code == 200 and mem.cenarios["hora-de-ponta"]["parametros"]["veiculos"] == 80
    assert cliente.put(f"{URL}/cenarios/nao-ha", headers=ADMIN, json={"parametros": {}}).status_code == 404
    assert cliente.delete(f"{URL}/cenarios/normal", headers=ADMIN).status_code == 409      # ativo
    assert cliente.delete(f"{URL}/cenarios/hora-de-ponta", headers=ADMIN).status_code == 204
    assert "hora-de-ponta" not in mem.cenarios
    assert cliente.delete(f"{URL}/cenarios/hora-de-ponta", headers=ADMIN).status_code == 404


def test_gerir_cenarios_exige_administrador(cliente):
    assert cliente.post(f"{URL}/cenarios", headers=CONSUMIDOR, json={"nome": "abc"}).status_code == 403
    assert cliente.delete(f"{URL}/cenarios/normal", headers=CONSUMIDOR).status_code == 403
    assert cliente.get(f"{URL}/historico", headers=CONSUMIDOR).status_code == 403
    assert cliente.get(f"{URL}/registo").status_code == 401


# ---------------------------------------------------------------- RNF18

def test_registo_de_inicio_fim_e_troca_de_fonte(cliente, mem):
    cliente.put(f"{URL}/cenario", headers=ADMIN, json={"nome": "hora-de-ponta"})
    cliente.put(f"{URL}/fonte", headers=ADMIN, json={"fonte": "real"})
    cliente.put(f"{URL}/fonte", headers=ADMIN, json={"fonte": "real"})      # sem mudança: não regista
    tipos = [e["tipo"] for e in cliente.get(f"{URL}/registo", headers=ADMIN).json()["registo"]]
    assert tipos == ["fonte", "inicio", "fim"]


def test_registador_observa_erros_e_recuperacoes():
    redis = fakeredis.FakeRedis(decode_responses=True)
    eventos, relogio = [], [1000.0]
    reg = registador.Registador(redis, lambda rede, tipo, detalhe: eventos.append((tipo, detalhe)),
                                tem_inicio=lambda rede: False, redes=lambda: ["guimabus"], relogio=lambda: relogio[0])
    redis.set("ciclo:guimabus", 995)
    reg.observar()                                    # primeira observação: só o início
    assert eventos == [("inicio", "estado inicial no arranque da API")]
    relogio[0] = 1100                                 # 105 s sem ciclos
    reg.observar()
    redis.set("ciclo:guimabus", 1100)
    redis.set("fonte:circuito:guimabus", "OPEN")
    redis.set("fonte:alerta:guimabus", "feed indisponível")
    reg.observar()
    redis.set("fonte:circuito:guimabus", "CLOSED")
    reg.observar()
    assert [t for t, _ in eventos] == ["inicio", "erro", "recuperacao", "erro", "erro", "recuperacao"]
    assert "circuito aberto" in eventos[3][1] and "feed indisponível" in eventos[4][1]


# ---------------------------------------------------------------- RF27

def test_exportar_historico_csv_e_json(cliente):
    q = {"desde": "2026-12-11T10:00:00Z", "ate": "2026-12-11T10:01:00Z"}
    r = cliente.get(f"{URL}/historico", headers=ADMIN, params=q)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert 'filename="historico-guimabus-20261211-1000-20261211-1001.csv"' in r.headers["content-disposition"]
    linhas = r.text.strip().splitlines()
    assert linhas[0] == "instante,veiculo,linha,viagem,atraso,origem,latitude,longitude" and len(linhas) == 5
    r = cliente.get(f"{URL}/historico", headers=ADMIN, params={**q, "formato": "json"})
    estados = [json.loads(l) for l in r.text.strip().splitlines()]
    assert len(estados) == 4 and estados[0]["veiculo"] == "V0" and estados[0]["latitude"] == 41.4


def test_exportar_historico_de_uma_simulacao_do_registo(cliente, mem):
    mem.registar("guimabus", "inicio", "normal", "")                  # id 1, T0
    mem.registar("guimabus", "inicio", "hora-de-ponta", "")           # id 2, T0 + 1 min
    r = cliente.get(f"{URL}/historico", headers=ADMIN, params={"simulacao": 1})
    assert len(r.text.strip().splitlines()) == 1 + 4                    # 4 estados no primeiro minuto
    assert cliente.get(f"{URL}/historico", headers=ADMIN, params={"simulacao": 99}).status_code == 404


def test_intervalos_invalidos(cliente):
    assert cliente.get(f"{URL}/historico", headers=ADMIN,
                       params={"desde": "2026-12-11T10:00:00Z", "ate": "2026-12-11T09:00:00Z"}).status_code == 422
    assert cliente.get(f"{URL}/historico", headers=ADMIN,
                       params={"desde": "2026-12-10T00:00:00Z", "ate": "2026-12-11T10:00:00Z"}).status_code == 422


# ---------------------------------------------------------------- PostgreSQL real

@pytest.mark.skipif(not os.getenv("DB_HOST"), reason="sem PostgreSQL (DB_HOST): corre na CI")
def test_cenarios_e_registo_no_postgres():
    repo = gestao.RepositorioCenariosPostgres(BaseDados.de_config())
    repo.garantir_esquema()
    with repo.bd.transacao() as conn:
        conn.execute("DELETE FROM cenario WHERE rede = 'guimabus' AND nome LIKE 'teste-%'")
    assert repo.criar("guimabus", "teste-a", "teste", {"veiculos": 5})
    assert not repo.criar("guimabus", "teste-a", "teste", {"veiculos": 5})
    assert repo.atualizar("guimabus", "teste-a", "editado", {"veiculos": 6})
    ativo = next(c["nome"] for c in repo.listar("guimabus") if c["ativo"])
    assert repo.ativar("guimabus", "teste-a") and repo.apagar("guimabus", "teste-a") == "ativo"
    inicio = next(e for e in repo.registo("guimabus", 10) if e["tipo"] == "inicio" and e["cenario"] == "teste-a")
    assert repo.ativar("guimabus", ativo) and repo.apagar("guimabus", "teste-a") == "apagado"
    desde, ate = repo.intervalo_simulacao("guimabus", inicio["id"])
    assert ate is not None and ate >= desde
    assert list(repo.historico("guimabus", desde, ate)) is not None
