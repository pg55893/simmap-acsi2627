#!/usr/bin/env bash
# Teste de elasticidade (guião M3 §7): débito do calculador com 1 e com 3 réplicas.
#
#   ./scripts/teste_elasticidade.sh                 # 60 000 mensagens, 1 e depois 3 réplicas
#   ./scripts/teste_elasticidade.sh --mensagens 20000
#
# Precisa do sistema a correr (docker compose up -d). No fim deixa o calculador com 3 réplicas.
# Resultados em docs/evidencias/<data>-elasticidade/.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 tests/elasticidade/teste_elasticidade.py "$@"
