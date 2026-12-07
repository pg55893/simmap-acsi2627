"""Chaves de API dos consumidores (M05, DC11, P7).

A tabela `chave_api` guarda só o hash SHA-256 de cada chave (DC11: dados mínimos). A chave em claro
aparece uma única vez, quando é criada, e nunca fica guardada.

A API valida cada pedido contra a tabela, com uma cache curta em memória (`CHAVES_CACHE_S`):
- uma chave revogada deixa de ser aceite, no máximo, ao fim de `CHAVES_CACHE_S` segundos;
- se o PostgreSQL falhar, as chaves já vistas continuam a ser aceites com o último resultado conhecido,
  e as chaves nunca vistas recebem 503 (a API não fica presa à base de dados, DC06).

Uma chave pode ser de administrador (coluna `admin`): só essas acedem aos endpoints de gestão /admin (#17).

Administração (dentro do contentor da API, ou com ./scripts/chaves.sh):

    python -m app.chaves criar <consumidor> [--admin]   # mostra a chave nova uma única vez
    python -m app.chaves listar
    python -m app.chaves revogar <início do hash>
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import secrets
import sys
import threading
import time
from collections.abc import Callable, Iterable
from typing import Any, Protocol

from . import config

log = logging.getLogger(__name__)

PREFIXO_MIN = 8          # caracteres do hash pedidos para revogar
CACHE_MAX_ENTRADAS = 10_000


class ChavesIndisponiveis(Exception):
    """O repositório de chaves não respondeu (PostgreSQL em baixo ou sem ligação)."""


class PrefixoInvalido(Exception):
    """O início de hash dado para revogar é curto, não existe ou corresponde a várias chaves."""


def hash_chave(chave: str) -> str:
    return hashlib.sha256(chave.encode("utf-8")).hexdigest()


def gerar_chave() -> str:
    return "smp_" + secrets.token_urlsafe(32)


# Papéis de uma chave ativa
CONSUMIDOR = "consumidor"
ADMIN = "admin"


class Repositorio(Protocol):
    def papel(self, hash_: str) -> str | None: ...
    def inserir(self, hash_: str, consumidor: str, admin: bool = False) -> bool: ...
    def revogar(self, prefixo: str) -> dict[str, Any]: ...
    def listar(self) -> list[dict[str, Any]]: ...


def _validar_prefixo(prefixo: str) -> str:
    prefixo = prefixo.strip().lower()
    if len(prefixo) < PREFIXO_MIN or any(c not in "0123456789abcdef" for c in prefixo):
        raise PrefixoInvalido(f"Indica pelo menos {PREFIXO_MIN} caracteres hexadecimais do hash (ver 'listar').")
    return prefixo


class RepositorioPostgres:
    """Tabela `chave_api` (infra/postgres/init.sql). Pool pequeno, aberto no primeiro uso."""

    def __init__(self, conninfo: str, timeout_s: float = 2.0):
        from psycopg_pool import ConnectionPool

        self._pool = ConnectionPool(
            conninfo, min_size=1, max_size=4, timeout=timeout_s, open=False,
            check=ConnectionPool.check_connection, name="chaves",
        )
        self._aberto = False
        self._lock = threading.Lock()

    @classmethod
    def de_config(cls) -> RepositorioPostgres:
        from psycopg.conninfo import make_conninfo

        return cls(make_conninfo(
            host=config.DB_HOST, port=config.DB_PORT, dbname=config.DB_NAME,
            user=config.DB_USER, password=config.DB_PASSWORD, connect_timeout=3,
        ))

    def _executar(self, sql: str, params: tuple | dict = ()) -> list[tuple]:
        import psycopg

        with self._lock:
            if not self._aberto:
                self._pool.open()
                self._aberto = True
        try:
            with self._pool.connection() as conn:
                cur = conn.execute(sql, params)
                return cur.fetchall() if cur.description else []
        except psycopg.Error as e:
            raise ChavesIndisponiveis(str(e)) from e

    def garantir_esquema(self) -> None:
        """Bases de dados criadas antes do #17 não têm a coluna `admin` (o init.sql só corre num volume novo)."""
        self._executar("ALTER TABLE chave_api ADD COLUMN IF NOT EXISTS admin BOOLEAN NOT NULL DEFAULT FALSE")

    def papel(self, hash_: str) -> str | None:
        linhas = self._executar("SELECT admin FROM chave_api WHERE hash = %s AND ativa", (hash_,))
        if not linhas:
            return None
        return ADMIN if linhas[0][0] else CONSUMIDOR

    def ativa(self, hash_: str) -> bool:
        return self.papel(hash_) is not None

    def inserir(self, hash_: str, consumidor: str, admin: bool = False) -> bool:
        return bool(self._executar(
            "INSERT INTO chave_api (hash, consumidor, admin) VALUES (%s, %s, %s) "
            "ON CONFLICT (hash) DO NOTHING RETURNING hash",
            (hash_, consumidor, admin),
        ))

    def revogar(self, prefixo: str) -> dict[str, Any]:
        prefixo = _validar_prefixo(prefixo)
        # Numa só instrução: só revoga se o prefixo corresponder a exatamente uma chave.
        linhas = self._executar(
            """
            WITH alvo AS (SELECT hash FROM chave_api WHERE hash LIKE %(p)s || '%%'),
                 n AS (SELECT count(*) AS total FROM alvo)
            UPDATE chave_api c SET ativa = FALSE
              FROM alvo, n
             WHERE c.hash = alvo.hash AND n.total = 1
            RETURNING c.hash, c.consumidor
            """,
            {"p": prefixo},
        )
        if not linhas:
            total = self._executar("SELECT count(*) FROM chave_api WHERE hash LIKE %s || '%%'", (prefixo,))[0][0]
            raise PrefixoInvalido(
                "Nenhuma chave começa por esse hash." if total == 0
                else f"{total} chaves começam por esse hash: indica mais caracteres."
            )
        h, consumidor = linhas[0]
        return {"hash": h, "consumidor": consumidor}

    def listar(self) -> list[dict[str, Any]]:
        linhas = self._executar(
            "SELECT hash, consumidor, ativa, criada_em, admin FROM chave_api ORDER BY criada_em, hash")
        return [{"hash": h, "consumidor": c, "ativa": a, "criadaEm": t, "admin": adm}
                for h, c, a, t, adm in linhas]

    def fechar(self) -> None:
        if self._aberto:
            self._pool.close()
            self._aberto = False


class ValidadorChaves:
    """Valida chaves contra o repositório, com cache curta (positivos e negativos). Guarda o papel da chave."""

    def __init__(self, repositorio: Repositorio, ttl_s: float, relogio: Callable[[], float] = time.monotonic):
        self.repositorio = repositorio
        self._ttl = ttl_s
        self._relogio = relogio
        self._cache: dict[str, tuple[str | None, float]] = {}
        self._lock = threading.Lock()

    def valida(self, chave: str) -> bool:
        """True se a chave existe e está ativa. Levanta ChavesIndisponiveis se não houver como decidir."""
        return self.papel(chave) is not None

    def papel(self, chave: str) -> str | None:
        """'admin' ou 'consumidor' se a chave estiver ativa, None se não. Levanta ChavesIndisponiveis."""
        h = hash_chave(chave)
        agora = self._relogio()
        with self._lock:
            em_cache = self._cache.get(h)
        if em_cache is not None and em_cache[1] > agora:
            return em_cache[0]
        try:
            resultado = self.repositorio.papel(h)
        except ChavesIndisponiveis:
            if em_cache is not None:
                log.warning("Repositório de chaves indisponível: uso o último resultado conhecido")
                return em_cache[0]
            raise
        with self._lock:
            if len(self._cache) >= CACHE_MAX_ENTRADAS:
                self._cache = {k: v for k, v in self._cache.items() if v[1] > agora}
                if len(self._cache) >= CACHE_MAX_ENTRADAS:
                    self._cache.clear()
            self._cache[h] = (resultado, agora + self._ttl)
        return resultado

    def limpar_cache(self) -> None:
        with self._lock:
            self._cache.clear()


def semear(repositorio: Repositorio, chaves: Iterable[str], consumidor: str = "desenvolvimento",
           admin: bool = False) -> int:
    """Insere chaves conhecidas (ex.: a de desenvolvimento). Não reativa chaves já revogadas."""
    return sum(repositorio.inserir(hash_chave(c), consumidor, admin) for c in chaves)


def main(argv: list[str] | None = None, repositorio: Repositorio | None = None, saida=sys.stdout) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.chaves", description="Gestão das chaves de API (M05)")
    sub = parser.add_subparsers(dest="comando", required=True)
    criar = sub.add_parser("criar", help="cria uma chave e mostra-a uma única vez")
    criar.add_argument("consumidor", help="quem vai usar a chave (ex.: app-demo, operador-x)")
    criar.add_argument("--admin", action="store_true", help="chave de administrador (endpoints /admin)")
    sub.add_parser("listar", help="lista as chaves (só o início do hash)")
    revogar = sub.add_parser("revogar", help="revoga uma chave pelo início do hash")
    revogar.add_argument("prefixo", help=f"pelo menos {PREFIXO_MIN} caracteres do hash, como aparece em 'listar'")
    args = parser.parse_args(argv)

    repo = repositorio or RepositorioPostgres.de_config()
    try:
        if args.comando == "criar":
            chave = gerar_chave()
            repo.inserir(hash_chave(chave), args.consumidor, args.admin)
            tipo = "de administrador " if args.admin else ""
            print(f"Chave {tipo}criada para '{args.consumidor}'. Guarda-a agora: não volta a ser mostrada.",
                  file=saida)
            print(chave, file=saida)
            print(f"hash: {hash_chave(chave)[:12]}…", file=saida)
        elif args.comando == "listar":
            for c in repo.listar():
                estado = "ativa" if c["ativa"] else "revogada"
                papel = "admin" if c.get("admin") else ""
                print(f"{c['hash'][:12]}  {estado:<8}  {papel:<5}  {c['criadaEm']}  {c['consumidor']}", file=saida)
        else:
            r = repo.revogar(args.prefixo)
            print(f"Chave {r['hash'][:12]}… de '{r['consumidor']}' revogada. "
                  f"A API deixa de a aceitar em até {config.CHAVES_CACHE_S} s.", file=saida)
    except PrefixoInvalido as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2
    except ChavesIndisponiveis as e:
        print(f"Erro: sem ligação ao PostgreSQL ({e})", file=sys.stderr)
        return 1
    finally:
        if repositorio is None:
            repo.fechar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
