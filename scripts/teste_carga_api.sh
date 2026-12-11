#!/usr/bin/env bash
# Teste de carga da API (issue #16, RNF15): 50 consumidores simultâneos sobre o feed GTFS-RT e a API REST,
# alvo p95 < 1 s.
#
#   ./scripts/teste_carga_api.sh          # 10 minutos
#   ./scripts/teste_carga_api.sh 2        # ensaio rápido de 2 minutos
#
# Precisa do sistema a correr (docker compose up -d). Ativa o cenário carga-rnf13 (300 veículos: as respostas
# maiores), mede e no fim volta ao cenário que estava ativo. Resultados em docs/evidencias/<data>-carga-api/.
set -euo pipefail
cd "$(dirname "$0")/.."

MINUTOS="${1:-10}"
REDE="${REDE:-guimabus}"
CENARIO="${CENARIO:-carga-rnf13}"
CONSUMIDORES="${CONSUMIDORES:-50}"

anterior="$(docker compose exec -T postgres psql -U "${DB_USER:-simmap}" -d "${DB_NAME:-simmap}" -At \
  -c "SELECT nome FROM cenario WHERE rede = '$REDE' AND ativo")"
repor() { [ -n "$anterior" ] && ./scripts/cenario.sh "$anterior" "$REDE" >/dev/null && echo "Cenário reposto: $anterior"; }
trap repor EXIT

./scripts/cenario.sh "$CENARIO" "$REDE"
# Os veículos que saem com a mudança de cenário ficam no feed até 60 s (ESTADO_IDADE_MAX_S): espera-se que saiam.
echo "À espera que o feed estabilize com o cenário $CENARIO (75 s)..."
sleep 75

docker compose --profile testes run --rm --build carga-api \
  --rede "$REDE" --minutos "$MINUTOS" --consumidores "$CONSUMIDORES" --cenario "$CENARIO"
