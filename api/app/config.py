"""Configuração por variáveis de ambiente (ver .env.example na raiz)."""
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
# M05: as chaves de API validam-se contra a tabela chave_api (só o hash, DC11). Ver app/chaves.py.
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "simmap")
DB_USER = os.getenv("DB_USER", "simmap")
DB_PASSWORD = os.getenv("DB_PASSWORD", "simmap")
# Segundos em que o resultado da validação de uma chave fica em cache (tempo máximo até uma revogação valer).
CHAVES_CACHE_S = int(os.getenv("CHAVES_CACHE_S", "30"))
# Chaves inseridas na tabela no arranque, se ainda lá não estiverem (desenvolvimento). Vazio em produção.
# Uma chave revogada não volta a ficar ativa por estar aqui.
API_KEYS_INICIAIS = [k.strip() for k in os.getenv("API_KEYS_INICIAIS", "dev-key-simmap").split(",") if k.strip()]
# Chaves de administrador (endpoints /admin, #17) inseridas no arranque. Vazio em produção.
ADMIN_KEYS_INICIAIS = [k.strip() for k in os.getenv("ADMIN_KEYS_INICIAIS", "dev-admin-simmap").split(",")
                       if k.strip()]
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:8080").split(",")]
# Veículos sem estado novo há mais do que isto (em relação ao último ciclo) saem do feed e da API.
ESTADO_IDADE_MAX_S = int(os.getenv("ESTADO_IDADE_MAX_S", "60"))
# Pasta com as redes GTFS (uma subpasta por rede): paragens e linhas para a app de demonstração.
GTFS_DIR = os.getenv("GTFS_DIR", str(__import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "gtfs"))
# Previsões gravadas há mais do que isto (em relação ao último ciclo) já não são mostradas.
PREVISAO_IDADE_MAX_S = int(os.getenv("PREVISAO_IDADE_MAX_S", "60"))

# RNF18: segundos entre observações do registo de simulação (0 desliga)
REGISTO_INTERVALO_S = float(os.getenv("REGISTO_INTERVALO_S", "10"))
