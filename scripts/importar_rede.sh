#!/usr/bin/env bash
# Importa uma rede GTFS de data/gtfs/<rede>/ (ou data/gtfs/<rede>.zip) para o PostGIS (issue #7, DC10).
# Mostra o relatório: estado, tempo de cada fase, erros e avisos da validação (RF02) e contagens.
#
#   ./scripts/importar_rede.sh               # guimabus
#   ./scripts/importar_rede.sh <rede>
#
# O mesmo pela API (em segundo plano): POST /admin/redes/<rede>/importacoes e GET /admin/importacoes/<id>.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose exec -T api python -m app.importador "${1:-guimabus}"
