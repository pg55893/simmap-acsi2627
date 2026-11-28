#!/usr/bin/env bash
# Teste de carga do pipeline (issue #15): RNF13 (300 veículos a cada 15 s) e RNF14 (feed ≤ 2 s após cada ciclo).
#
#   ./scripts/teste_carga_pipeline.sh          # 30 minutos
#   ./scripts/teste_carga_pipeline.sh 5        # ensaio rápido de 5 minutos
#
# Precisa do sistema a correr (docker compose up -d). Ativa o cenário carga-rnf13 (300 veículos),
# mede e no fim volta ao cenário que estava ativo. Resultados em docs/evidencias/<data>-carga-pipeline/.
set -euo pipefail
cd "$(dirname "$0")/.."

MINUTOS="${1:-30}"
REDE="${REDE:-guimabus}"

anterior="$(docker compose exec -T postgres psql -U "${DB_USER:-simmap}" -d "${DB_NAME:-simmap}" -At \
  -c "SELECT nome FROM cenario WHERE rede = '$REDE' AND ativo")"
repor() { [ -n "$anterior" ] && ./scripts/cenario.sh "$anterior" "$REDE" >/dev/null && echo "Cenário reposto: $anterior"; }
trap repor EXIT

./scripts/cenario.sh carga-rnf13 "$REDE"
echo "À espera de 2 ciclos com 300 veículos..."
sleep 35

docker compose --profile testes run --rm --build carga-pipeline \
  --rede "$REDE" --minutos "$MINUTOS" --alvo-veiculos 300 --ciclo-s 15 --limite-s 2
