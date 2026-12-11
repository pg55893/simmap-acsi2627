#!/usr/bin/env bash
# Valida os feeds GTFS-RT (VehiclePositions e TripUpdates) com o MobilityData GTFS-Realtime Validator (issue #9).
#
#   ./scripts/validar_gtfs_rt.sh          # 8 amostras de cada feed, 15 s entre elas (~2 min)
#   ./scripts/validar_gtfs_rt.sh 20       # 20 amostras
#
# Precisa do sistema a correr (docker compose up -d). A primeira vez compila o validador (alguns minutos).
# Resultados em docs/evidencias/<data>-validacao-gtfs-rt/. Termina com erro se houver erros sem justificação.
set -euo pipefail
cd "$(dirname "$0")/.."

AMOSTRAS="${1:-8}"
REDE="${REDE:-guimabus}"

docker compose --profile testes run --rm --build validador-gtfs-rt --rede "$REDE" --amostras "$AMOSTRAS"
