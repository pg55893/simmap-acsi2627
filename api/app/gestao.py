"""Endpoints de gestão (#17, DC05): cenário ativo e fonte de dados de cada rede.

Funções de gestão em REST síncrono, por camadas (DC05):
- apresentação: o router /admin/redes/{rede}/... (só chaves de administrador, DC08/M05);
- regras: ServicoGestao (valida a rede, o cenário e a fonte);
- dados: RepositorioCenarios (PostgreSQL, tabela cenario) e RepositorioFontes (Redis, chaves fonte:*).

O pipeline lê estes valores em cada ciclo: o motor de simulação lê o cenário ativo (#6) e o motor e o conector
do feed externo leem a fonte (#11). Por isso uma mudança tem efeito no ciclo seguinte, sem reiniciar nada.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from redis import Redis

from . import gtfs_estatico
from .bd import BaseDados, BaseDadosIndisponivel
from .dependencias import exigir_admin, get_redis

FONTES = ("simulado", "real")


# ---------------------------------------------------------------- dados

class RepositorioCenarios(Protocol):
    def listar(self, rede: str) -> list[dict[str, Any]]: ...
    def ativar(self, rede: str, nome: str) -> bool: ...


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
            conn.execute("UPDATE cenario SET ativo = FALSE WHERE rede = %s AND ativo", (rede,))
            conn.execute("UPDATE cenario SET ativo = TRUE WHERE rede = %s AND nome = %s", (rede, nome))
        return True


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

    def fonte_da_rede(self, rede: str) -> dict[str, Any]:
        self._rede_existe(rede)
        return {"rede": rede, **self.fontes.ler(rede)}

    def escolher_fonte(self, rede: str, fonte: str) -> dict[str, Any]:
        self._rede_existe(rede)
        self.fontes.escolher(rede, fonte)
        return {"rede": rede, **self.fontes.ler(rede)}

    @staticmethod
    def _bd(operacao):
        try:
            return operacao()
        except BaseDadosIndisponivel:
            raise HTTPException(status_code=503, detail="Base de dados indisponível") from None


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
