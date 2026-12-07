#!/usr/bin/env bash
# Teste da troca de fonte de dados (#20: RNF17, RF30; e circuit breaker da #11). Demora 3 a 5 minutos.
#
#   ./scripts/teste_troca_fonte.sh
#
# Precisa do sistema a correr (docker compose up -d). Liga o feed de laboratório (veículo LAB1), troca a fonte
# para real e de volta pela API de gestão, desliga e religa o feed a meio, e confirma que o pipeline e a API
# não foram reiniciados. Resultados em docs/evidencias/20-troca-fonte-<data>/.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 tests/fonte/teste_troca_fonte.py "$@"
