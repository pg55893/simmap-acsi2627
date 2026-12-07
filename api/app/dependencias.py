"""Dependências partilhadas pelos endpoints: Redis, validação de chaves e controlo de acesso (M05, P7)."""
from functools import lru_cache

from fastapi import Depends, Header, HTTPException
from redis import Redis

from . import chaves, config


@lru_cache
def _redis() -> Redis:
    return Redis.from_url(config.REDIS_URL, decode_responses=True)


def get_redis() -> Redis:
    return _redis()


@lru_cache
def get_validador() -> chaves.ValidadorChaves:
    return chaves.ValidadorChaves(chaves.RepositorioPostgres.de_config(), config.CHAVES_CACHE_S)


def _papel(x_api_key: str | None, validador: chaves.ValidadorChaves) -> str:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Chave de API inválida ou em falta")
    try:
        papel = validador.papel(x_api_key)
    except chaves.ChavesIndisponiveis:
        raise HTTPException(status_code=503, detail="Não foi possível validar a chave de API") from None
    if papel is None:
        raise HTTPException(status_code=401, detail="Chave de API inválida ou em falta")
    return papel


def exigir_chave(
    x_api_key: str | None = Header(default=None),
    validador: chaves.ValidadorChaves = Depends(get_validador),
) -> str:
    """M05: chave no cabeçalho X-API-Key, validada pelo hash na tabela chave_api."""
    _papel(x_api_key, validador)
    return x_api_key


def exigir_admin(
    x_api_key: str | None = Header(default=None),
    validador: chaves.ValidadorChaves = Depends(get_validador),
) -> str:
    """Endpoints de gestão (#17): só chaves de administrador. Chave válida sem esse papel: 403."""
    if _papel(x_api_key, validador) != chaves.ADMIN:
        raise HTTPException(status_code=403, detail="Esta operação exige uma chave de administrador")
    return x_api_key
