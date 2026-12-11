"""Endpoints de gestão (#17, DC05): cenários, fonte de dados, histórico e registo de cada rede.

- RF10/RF06: criar, duplicar, editar e apagar cenários (o motor lê os parâmetros do cenário ativo em cada ciclo);
- RF27: exportar o histórico de estados (tabela historico_estado) em CSV ou JSON;
- RNF18: registo de cada simulação (registo_simulacao): início e fim de cada cenário, trocas de fonte e erros.

Funções de gestão em REST síncrono, por camadas (DC05):
- apresentação: o router /admin/redes/{rede}/... (só chaves de administrador, DC08/M05);
- regras: ServicoGestao (valida a rede, o cenário e a fonte);
- dados: RepositorioCenarios (PostgreSQL, tabela cenario) e RepositorioFontes (Redis, chaves fonte:*).

O pipeline lê estes valores em cada ciclo: o motor de simulação lê o cenário ativo (#6) e o motor e o conector
do feed externo leem a fonte (#11). Por isso uma mudança tem efeito no ciclo seguinte, sem reiniciar nada.
"""
from __future__ import annotations

import csv
import io
import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from redis import Redis

from . import gtfs_estatico
from .bd import BaseDados, BaseDadosIndisponivel
from .dependencias import exigir_admin, get_redis

FONTES = ("simulado", "real")


# ---------------------------------------------------------------- dados

class RepositorioCenarios(Protocol):
    def listar(self, rede: str) -> list[dict[str, Any]]: ...
    def ativar(self, rede: str, nome: str) -> bool: ...
    def criar(self, rede: str, nome: str, descricao: str, parametros: dict) -> bool: ...
    def atualizar(self, rede: str, nome: str, descricao: str, parametros: dict) -> bool: ...
    def apagar(self, rede: str, nome: str) -> str: ...
    def registar(self, rede: str, tipo: str, cenario: str | None, detalhe: str) -> None: ...
    def registo(self, rede: str, limite: int) -> list[dict[str, Any]]: ...
    def intervalo_simulacao(self, rede: str, id_: int) -> tuple[datetime, datetime | None] | None: ...
    def historico(self, rede: str, desde: datetime, ate: datetime) -> Iterator[tuple]: ...


ESQUEMA_REGISTO = """
CREATE TABLE IF NOT EXISTS registo_simulacao (
    id        BIGSERIAL PRIMARY KEY,
    rede      TEXT NOT NULL,
    instante  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    tipo      TEXT NOT NULL,
    cenario   TEXT,
    detalhe   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS registo_simulacao_rede ON registo_simulacao (rede, id DESC);
"""
COLUNAS_HISTORICO = ["instante", "veiculo", "linha", "viagem", "atraso", "origem", "latitude", "longitude"]


class RepositorioCenariosPostgres:
    def __init__(self, bd: BaseDados):
        self.bd = bd

    def listar(self, rede: str) -> list[dict[str, Any]]:
        with self.bd.transacao() as conn:
            linhas = conn.execute(
                "SELECT nome, descricao, parametros, ativo FROM cenario WHERE rede = %s ORDER BY id", (rede,)
            ).fetchall()
        return [{"nome": n, "descricao": d, "parametros": p if isinstance(p, dict) else json.loads(p), "ativo": a}
                for n, d, p, a in linhas]

    def ativar(self, rede: str, nome: str) -> bool:
        # Duas instruções na mesma transação: o índice único "um ativo por rede" é verificado linha a linha.
        with self.bd.transacao() as conn:
            existe = conn.execute("SELECT 1 FROM cenario WHERE rede = %s AND nome = %s", (rede, nome)).fetchone()
            if not existe:
                return False
            anterior = conn.execute("SELECT nome FROM cenario WHERE rede = %s AND ativo", (rede,)).fetchone()
            conn.execute("UPDATE cenario SET ativo = FALSE WHERE rede = %s AND ativo", (rede,))
            conn.execute("UPDATE cenario SET ativo = TRUE WHERE rede = %s AND nome = %s", (rede, nome))
            # RNF18: o cenário anterior termina e começa uma nova simulação, na mesma transação
            if anterior and anterior[0] != nome:
                self._registar(conn, rede, "fim", anterior[0], f"substituído por {nome}")
            if not anterior or anterior[0] != nome:
                self._registar(conn, rede, "inicio", nome, "cenário ativado na consola de gestão")
        return True

    def criar(self, rede: str, nome: str, descricao: str, parametros: dict) -> bool:
        with self.bd.transacao() as conn:
            criado = conn.execute(
                "INSERT INTO cenario (rede, nome, descricao, parametros) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (rede, nome) DO NOTHING RETURNING id", (rede, nome, descricao, json.dumps(parametros))
            ).fetchone()
            if criado:
                self._registar(conn, rede, "cenario-criado", nome, descricao)
        return criado is not None

    def atualizar(self, rede: str, nome: str, descricao: str, parametros: dict) -> bool:
        with self.bd.transacao() as conn:
            linha = conn.execute(
                "UPDATE cenario SET descricao = %s, parametros = %s WHERE rede = %s AND nome = %s RETURNING ativo",
                (descricao, json.dumps(parametros), rede, nome)).fetchone()
            if linha:
                self._registar(conn, rede, "cenario-editado", nome,
                               "parâmetros alterados" + (" (cenário ativo: aplica-se no ciclo seguinte)" if linha[0] else ""))
        return linha is not None

    def apagar(self, rede: str, nome: str) -> str:
        with self.bd.transacao() as conn:
            linha = conn.execute("SELECT ativo FROM cenario WHERE rede = %s AND nome = %s", (rede, nome)).fetchone()
            if not linha:
                return "nao-existe"
            if linha[0]:
                return "ativo"
            conn.execute("DELETE FROM cenario WHERE rede = %s AND nome = %s", (rede, nome))
            self._registar(conn, rede, "cenario-apagado", nome, "")
        return "apagado"

    # RNF18
    def garantir_esquema(self) -> None:
        with self.bd.transacao() as conn:
            conn.execute(ESQUEMA_REGISTO)

    @staticmethod
    def _registar(conn, rede: str, tipo: str, cenario: str | None, detalhe: str) -> None:
        conn.execute("INSERT INTO registo_simulacao (rede, tipo, cenario, detalhe) VALUES (%s, %s, %s, %s)",
                     (rede, tipo, cenario, detalhe))

    def registar(self, rede: str, tipo: str, cenario: str | None, detalhe: str) -> None:
        with self.bd.transacao() as conn:
            if cenario is None:
                atual = conn.execute("SELECT nome FROM cenario WHERE rede = %s AND ativo", (rede,)).fetchone()
                cenario = atual[0] if atual else None
            self._registar(conn, rede, tipo, cenario, detalhe)

    def tem_inicio(self, rede: str) -> bool:
        with self.bd.transacao() as conn:
            return conn.execute("SELECT 1 FROM registo_simulacao WHERE rede = %s AND tipo = 'inicio' LIMIT 1",
                                (rede,)).fetchone() is not None

    def registo(self, rede: str, limite: int) -> list[dict[str, Any]]:
        with self.bd.transacao() as conn:
            linhas = conn.execute(
                "SELECT id, instante, tipo, cenario, detalhe FROM registo_simulacao WHERE rede = %s "
                "ORDER BY id DESC LIMIT %s", (rede, limite)).fetchall()
        return [{"id": i, "instante": t.isoformat(), "tipo": tipo, "cenario": c, "detalhe": d}
                for i, t, tipo, c, d in linhas]

    def intervalo_simulacao(self, rede: str, id_: int) -> tuple[datetime, datetime | None] | None:
        """Início de uma simulação (registo 'inicio') e o seu fim: o 'inicio' seguinte da mesma rede, se houver."""
        with self.bd.transacao() as conn:
            inicio = conn.execute("SELECT instante FROM registo_simulacao WHERE id = %s AND rede = %s AND tipo = 'inicio'",
                                  (id_, rede)).fetchone()
            if not inicio:
                return None
            fim = conn.execute("SELECT min(instante) FROM registo_simulacao WHERE rede = %s AND tipo = 'inicio' "
                               "AND id > %s", (rede, id_)).fetchone()
        return inicio[0], fim[0]

    def historico(self, rede: str, desde: datetime, ate: datetime) -> Iterator[tuple]:
        with self.bd.transacao() as conn, conn.cursor(name="exportar_historico") as cur:
            cur.itersize = 5000
            cur.execute("SELECT instante, veiculo, linha, viagem, atraso, origem, ST_Y(posicao), ST_X(posicao) "
                        "FROM historico_estado WHERE rede = %s AND instante >= %s AND instante < %s "
                        "ORDER BY instante, veiculo", (rede, desde, ate))
            yield from cur


class RepositorioFontes:
    """Chaves Redis do #11: fonte:{rede}, fonte:circuito:{rede}, fonte:alerta:{rede}."""

    def __init__(self, redis: Redis):
        self.redis = redis

    def ler(self, rede: str) -> dict[str, Any]:
        fonte, circuito, alerta = self.redis.mget(f"fonte:{rede}", f"fonte:circuito:{rede}", f"fonte:alerta:{rede}")
        return {"fonte": fonte if fonte in FONTES else "simulado", "circuito": circuito, "alerta": alerta}

    def escolher(self, rede: str, fonte: str) -> None:
        self.redis.set(f"fonte:{rede}", fonte)


# ---------------------------------------------------------------- regras

class ServicoGestao:
    def __init__(self, cenarios: RepositorioCenarios, fontes: RepositorioFontes):
        self.cenarios = cenarios
        self.fontes = fontes

    @staticmethod
    def _rede_existe(rede: str) -> None:
        try:
            gtfs_estatico.rede(rede)
        except gtfs_estatico.RedeDesconhecida:
            raise HTTPException(status_code=404, detail="Rede desconhecida") from None

    def cenarios_da_rede(self, rede: str) -> dict[str, Any]:
        self._rede_existe(rede)
        lista = self._bd(lambda: self.cenarios.listar(rede))
        ativo = next((c["nome"] for c in lista if c["ativo"]), None)
        return {"rede": rede, "ativo": ativo, "cenarios": lista}

    def ativar_cenario(self, rede: str, nome: str) -> dict[str, Any]:
        self._rede_existe(rede)
        if not self._bd(lambda: self.cenarios.ativar(rede, nome)):
            raise HTTPException(status_code=404, detail=f"Não existe o cenário '{nome}' na rede {rede}")
        return {"rede": rede, "ativo": nome}

    # RF10 / RF06
    def _validar(self, rede: str, pedido: PedidoParametros) -> dict[str, Any]:
        """Parâmetros que o motor entende; linhas pelo nome curto (003) ou route_id, guardadas pelo route_id."""
        base = gtfs_estatico.rede(rede)

        def route_id(chave: str) -> str:
            linha = base.linha(chave.strip())
            if linha is None:
                raise HTTPException(status_code=422, detail=f"Linha desconhecida: {chave}")
            return linha.id

        p = pedido.model_dump(exclude_none=True)
        p["linhasSuspensas"] = sorted({route_id(l) for l in pedido.linhasSuspensas})
        p["atrasoExtraLinhas"] = {route_id(l): s for l, s in pedido.atrasoExtraLinhas.items()}
        return p

    def criar_cenario(self, rede: str, pedido: PedidoNovoCenario) -> dict[str, Any]:
        self._rede_existe(rede)
        if pedido.base is not None:   # duplicar: parte dos parâmetros de outro cenário
            existentes = {c["nome"]: c for c in self._bd(lambda: self.cenarios.listar(rede))}
            if pedido.base not in existentes:
                raise HTTPException(status_code=404, detail=f"Não existe o cenário '{pedido.base}'")
            original = existentes[pedido.base]
            parametros = PedidoParametros(**(pedido.parametros.model_dump(exclude_unset=True)
                                              if pedido.parametros else original["parametros"]))
            descricao = pedido.descricao or f"Cópia de {pedido.base}: {original['descricao'] or ''}".rstrip(": ")
        else:
            parametros = pedido.parametros or PedidoParametros()
            descricao = pedido.descricao or ""
        valores = self._validar(rede, parametros)
        if not self._bd(lambda: self.cenarios.criar(rede, pedido.nome, descricao, valores)):
            raise HTTPException(status_code=409, detail=f"Já existe o cenário '{pedido.nome}'")
        return {"rede": rede, "nome": pedido.nome, "descricao": descricao, "parametros": valores, "ativo": False}

    def editar_cenario(self, rede: str, nome: str, pedido: PedidoEditarCenario) -> dict[str, Any]:
        self._rede_existe(rede)
        valores = self._validar(rede, pedido.parametros)
        if not self._bd(lambda: self.cenarios.atualizar(rede, nome, pedido.descricao, valores)):
            raise HTTPException(status_code=404, detail=f"Não existe o cenário '{nome}'")
        return {"rede": rede, "nome": nome, "descricao": pedido.descricao, "parametros": valores}

    def apagar_cenario(self, rede: str, nome: str) -> None:
        self._rede_existe(rede)
        resultado = self._bd(lambda: self.cenarios.apagar(rede, nome))
        if resultado == "nao-existe":
            raise HTTPException(status_code=404, detail=f"Não existe o cenário '{nome}'")
        if resultado == "ativo":
            raise HTTPException(status_code=409, detail="Não se apaga o cenário ativo: ative outro primeiro")

    # RNF18
    def registo(self, rede: str, limite: int) -> dict[str, Any]:
        self._rede_existe(rede)
        return {"rede": rede, "registo": self._bd(lambda: self.cenarios.registo(rede, limite))}

    # RF27
    def intervalo_historico(self, rede: str, desde: datetime | None, ate: datetime | None,
                            simulacao: int | None) -> tuple[datetime, datetime]:
        self._rede_existe(rede)
        agora = datetime.now(UTC)
        if simulacao is not None:
            intervalo = self._bd(lambda: self.cenarios.intervalo_simulacao(rede, simulacao))
            if intervalo is None:
                raise HTTPException(status_code=404, detail="Simulação desconhecida no registo")
            desde, ate = intervalo[0], intervalo[1] or agora
        desde = _utc(desde) if desde else agora - timedelta(hours=1)
        ate = _utc(ate) if ate else agora
        if ate <= desde:
            raise HTTPException(status_code=422, detail="O fim do intervalo tem de ser depois do início")
        if ate - desde > MAX_EXPORTACAO:
            raise HTTPException(status_code=422, detail="Intervalo máximo: 24 horas")
        return desde, ate

    def fonte_da_rede(self, rede: str) -> dict[str, Any]:
        self._rede_existe(rede)
        return {"rede": rede, **self.fontes.ler(rede)}

    def escolher_fonte(self, rede: str, fonte: str) -> dict[str, Any]:
        self._rede_existe(rede)
        anterior = self.fontes.ler(rede)["fonte"]
        self.fontes.escolher(rede, fonte)
        if anterior != fonte:
            try:   # RNF18: a troca de fonte fica no registo; sem PostgreSQL, a troca faz-se na mesma
                self.cenarios.registar(rede, "fonte", None, f"fonte {anterior} → {fonte}")
            except BaseDadosIndisponivel:
                pass
        return {"rede": rede, **self.fontes.ler(rede)}

    @staticmethod
    def _bd(operacao):
        try:
            return operacao()
        except BaseDadosIndisponivel:
            raise HTTPException(status_code=503, detail="Base de dados indisponível") from None


MAX_EXPORTACAO = timedelta(hours=24)


def _utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)


@lru_cache
def _repositorio_cenarios() -> RepositorioCenariosPostgres:
    return RepositorioCenariosPostgres(BaseDados.de_config())


def get_repositorio_cenarios() -> RepositorioCenarios:
    return _repositorio_cenarios()


def get_servico(redis: Redis = Depends(get_redis),
                cenarios: RepositorioCenarios = Depends(get_repositorio_cenarios)) -> ServicoGestao:
    return ServicoGestao(cenarios, RepositorioFontes(redis))


# ---------------------------------------------------------------- apresentação

class PedidoCenario(BaseModel):
    nome: str


class PedidoFonte(BaseModel):
    fonte: Literal["simulado", "real"]


NOME_CENARIO = r"^[a-z0-9][a-z0-9-]{1,39}$"


class PedidoParametros(BaseModel):
    """Parâmetros do cenário (docs/contratos.md). Os limites evitam valores que o motor não aguenta."""
    model_config = ConfigDict(extra="forbid")
    veiculos: int | None = Field(None, ge=0, le=500)
    atrasoMedioS: int = Field(0, ge=-600, le=3600)
    variacaoAtrasoS: int = Field(12, ge=0, le=600)
    velocidade: float = Field(1.0, ge=0.1, le=3.0)
    linhasSuspensas: list[str] = Field(default_factory=list, max_length=100)
    atrasoExtraLinhas: dict[str, int] = Field(default_factory=dict)


class PedidoNovoCenario(BaseModel):
    nome: str = Field(pattern=NOME_CENARIO)
    descricao: str | None = Field(None, max_length=200)
    base: str | None = None                    # duplicar a partir deste cenário
    parametros: PedidoParametros | None = None


class PedidoEditarCenario(BaseModel):
    descricao: str = Field("", max_length=200)
    parametros: PedidoParametros


router = APIRouter(prefix="/admin/redes/{rede}", tags=["gestão"], dependencies=[Depends(exigir_admin)])


@router.get("/cenario")
def ler_cenario(rede: str, servico: ServicoGestao = Depends(get_servico)):
    """Cenários da rede e qual está ativo."""
    return servico.cenarios_da_rede(rede)


@router.put("/cenario")
def mudar_cenario(rede: str, pedido: PedidoCenario, servico: ServicoGestao = Depends(get_servico)):
    """Ativa um cenário. O motor aplica-o no ciclo seguinte."""
    return servico.ativar_cenario(rede, pedido.nome)


@router.get("/fonte")
def ler_fonte(rede: str, servico: ServicoGestao = Depends(get_servico)):
    """Fonte ativa (simulado ou real), estado do circuito do feed externo e alerta, se houver."""
    return servico.fonte_da_rede(rede)


@router.put("/fonte")
def mudar_fonte(rede: str, pedido: PedidoFonte, servico: ServicoGestao = Depends(get_servico)):
    """Escolhe a fonte de dados da rede (RF30). O motor e o conector leem-na em cada ciclo."""
    return servico.escolher_fonte(rede, pedido.fonte)


@router.post("/cenarios", status_code=201)
def criar_cenario(rede: str, pedido: PedidoNovoCenario, servico: ServicoGestao = Depends(get_servico)):
    """Cria um cenário (RF06) ou duplica outro com "base" (RF10). Fica inativo até ser ativado."""
    return servico.criar_cenario(rede, pedido)


@router.put("/cenarios/{nome}")
def editar_cenario(rede: str, nome: str, pedido: PedidoEditarCenario, servico: ServicoGestao = Depends(get_servico)):
    """Altera a descrição e os parâmetros de um cenário (RF10). Se estiver ativo, aplica-se no ciclo seguinte."""
    return servico.editar_cenario(rede, nome, pedido)


@router.delete("/cenarios/{nome}", status_code=204)
def apagar_cenario(rede: str, nome: str, servico: ServicoGestao = Depends(get_servico)):
    """Apaga um cenário (RF10); o ativo não se apaga (409)."""
    servico.apagar_cenario(rede, nome)
    return Response(status_code=204)


@router.get("/registo")
def ler_registo(rede: str, limite: int = 50, servico: ServicoGestao = Depends(get_servico)):
    """RNF18: início e fim de cada simulação (cenário), trocas de fonte e erros, do mais recente para o mais antigo."""
    return servico.registo(rede, max(1, min(limite, 500)))


@router.get("/historico")
def exportar_historico(rede: str, formato: Literal["csv", "json"] = "csv", desde: datetime | None = None,
                       ate: datetime | None = None, simulacao: int | None = None,
                       servico: ServicoGestao = Depends(get_servico)):
    """RF27: estados gravados entre desde e ate (por omissão, a última hora; máximo 24 h), ou os de uma simulação
    do registo (simulacao=<id do início>), em CSV ou JSON (uma linha JSON por estado)."""
    inicio, fim = servico.intervalo_historico(rede, desde, ate, simulacao)
    nome = f"historico-{rede}-{inicio:%Y%m%d-%H%M}-{fim:%Y%m%d-%H%M}.{'csv' if formato == 'csv' else 'jsonl'}"
    linhas = servico._bd(lambda: servico.cenarios.historico(rede, inicio, fim))

    def registos() -> Iterator[dict[str, Any]]:
        try:
            for r in linhas:
                yield dict(zip(COLUNAS_HISTORICO, [r[0].isoformat(), *r[1:]]))
        except BaseDadosIndisponivel:
            return

    def corpo() -> Iterator[str]:
        if formato == "json":
            for r in registos():
                yield json.dumps(r, ensure_ascii=False) + "\n"
            return
        saida = io.StringIO()
        escritor = csv.DictWriter(saida, fieldnames=COLUNAS_HISTORICO)
        escritor.writeheader()
        for i, r in enumerate(registos(), 1):
            escritor.writerow(r)
            if i % 1000 == 0:
                yield saida.getvalue(); saida.seek(0); saida.truncate()
        yield saida.getvalue()

    tipo = "text/csv; charset=utf-8" if formato == "csv" else "application/x-ndjson"
    return StreamingResponse(corpo(), media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nome}"'})
