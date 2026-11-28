"""Configuração por variáveis de ambiente (ver .env.example na raiz)."""
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
# M05: chaves de API dos consumidores. Protótipo: lista no ambiente.
# Issue "API: chaves de API em PostgreSQL" passa isto para a tabela chave_api.
API_KEYS = {k.strip() for k in os.getenv("API_KEYS", "dev-key-simmap").split(",") if k.strip()}
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:8080").split(",")]
# Veículos sem estado novo há mais do que isto (em relação ao último ciclo) saem do feed e da API.
ESTADO_IDADE_MAX_S = int(os.getenv("ESTADO_IDADE_MAX_S", "60"))
