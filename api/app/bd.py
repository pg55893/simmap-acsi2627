"""Acesso ao PostgreSQL para a gestão (cenários). Pool pequeno, aberto no primeiro uso."""
from __future__ import annotations

import threading
from contextlib import contextmanager

from . import config


class BaseDadosIndisponivel(Exception):
    """O PostgreSQL não respondeu."""


class BaseDados:
    def __init__(self, conninfo: str, timeout_s: float = 2.0):
        from psycopg_pool import ConnectionPool

        self._pool = ConnectionPool(conninfo, min_size=1, max_size=2, timeout=timeout_s, open=False,
                                    check=ConnectionPool.check_connection, name="gestao")
        self._aberto = False
        self._lock = threading.Lock()

    @classmethod
    def de_config(cls) -> BaseDados:
        from psycopg.conninfo import make_conninfo

        return cls(make_conninfo(host=config.DB_HOST, port=config.DB_PORT, dbname=config.DB_NAME,
                                 user=config.DB_USER, password=config.DB_PASSWORD, connect_timeout=3))

    @contextmanager
    def transacao(self):
        """Ligação numa transação: commit no fim do bloco, rollback se houver exceção."""
        import psycopg

        with self._lock:
            if not self._aberto:
                self._pool.open()
                self._aberto = True
        try:
            with self._pool.connection() as conn:
                yield conn
        except psycopg.Error as e:
            raise BaseDadosIndisponivel(str(e)) from e
