#!/usr/bin/env bash
# Mostra ou muda a fonte de dados de uma rede pelos endpoints de gestão da API (#17, RF30).
#
#   ./scripts/fonte.sh                  # fonte ativa, estado do circuito do feed externo e alerta
#   ./scripts/fonte.sh real             # usa o feed externo (SIMMAP_FONTE_REAL_URL do pipeline)
#   ./scripts/fonte.sh simulado         # volta ao motor de simulação
#   REDE=outra ./scripts/fonte.sh real
#
# Usa a chave de administrador ADMIN_KEY (por omissão a de desenvolvimento, dev-admin-simmap).
set -euo pipefail

FONTE="${1:-}"
REDE="${REDE:-guimabus}"
API="${API:-http://localhost:8000}"
CHAVE="${ADMIN_KEY:-dev-admin-simmap}"
URL="$API/admin/redes/$REDE/fonte"

if [ -z "$FONTE" ]; then
  curl -fsS -H "X-API-Key: $CHAVE" "$URL"
else
  curl -fsS -X PUT -H "X-API-Key: $CHAVE" -H "Content-Type: application/json" -d "{\"fonte\": \"$FONTE\"}" "$URL"
fi
echo
