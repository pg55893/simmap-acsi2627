#!/usr/bin/env bash
# Prepara o SimMAP para a demonstração (#27): arranca tudo, repõe o estado inicial e mostra o que abrir.
#
#   ./scripts/preparar_demo.sh
#
# Arranca o sistema, o Kafka UI e o feed de laboratório; põe a fonte simulada e o cenário normal; espera
# pelo primeiro ciclo. Pode correr-se as vezes que for preciso (por exemplo entre ensaios).
set -euo pipefail
cd "$(dirname "$0")/.."

API="${API:-http://localhost:8000}"
ADMIN="${ADMIN_KEY:-dev-admin-simmap}"
REDE="${REDE:-guimabus}"

echo "1/4 A arrancar o sistema, o Kafka UI e o feed de laboratório..."
docker compose --profile ferramentas --profile testes up -d --build \
  kafka kafka-init postgres redis pipeline calculador api frontend gateway kafka-ui feed-teste >/dev/null

echo "2/4 À espera da API..."
for _ in $(seq 1 60); do curl -fsS "$API/health" >/dev/null 2>&1 && break; sleep 2; done
curl -fsS "$API/health" >/dev/null || { echo "A API não respondeu. Ver: docker compose logs api"; exit 1; }

echo "3/4 Estado inicial: fonte simulada e cenário normal..."
admin() { curl -fsS -X PUT -H "X-API-Key: $ADMIN" -H "Content-Type: application/json" -d "$2" "$API/admin/redes/$REDE/$1" >/dev/null; }
admin fonte '{"fonte": "simulado"}'
admin cenario '{"nome": "normal"}'

echo "4/4 À espera do primeiro ciclo com veículos..."
for _ in $(seq 1 40); do
  n=$(curl -fsS -H "X-API-Key: dev-key-simmap" "$API/api/redes/$REDE/veiculos" 2>/dev/null | grep -o '"veiculo"' | wc -l | tr -d ' ')
  [ "${n:-0}" -gt 0 ] && break
  sleep 3
done
echo "   $n veículos no feed."

cat <<TXT

Pronto. Abrir estes separadores, por esta ordem:
  1. Mapa ............ https://localhost             (ou http://localhost:8080)
  2. Consola ......... https://localhost/consola     (chave: dev-admin-simmap)
  3. Feed GTFS-RT .... https://localhost/gtfs-rt/$REDE/vehicle-positions?debug=true
  4. API (Swagger) ... https://localhost/docs
  5. Kafka UI ........ http://localhost:8090
Guião: docs/DEMO.md
TXT
