#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 tests/carga/pipeline/teste_recuperacao.py --rede "${REDE:-guimabus}" --ciclo "${CICLO_S:-15}" --espera "${ESPERA_S:-2}" "$@"
