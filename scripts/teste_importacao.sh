#!/usr/bin/env bash
# Teste do RNF16 (issue #14): 3 importações da rede e 1 de uma rede sintética 10 vezes maior, pela API de gestão.
# Precisa do sistema a correr (docker compose up -d). Resultados em docs/evidencias/<data>-importacao/.
#
#   ./scripts/teste_importacao.sh                  # 3 + 1 (x10), grava as evidências
#   ./scripts/teste_importacao.sh --escala 0       # só a rede real
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 tests/importacao/teste_importacao.py --guardar "$@"
