#!/usr/bin/env bash
# Verifica o ponto de entrada HTTPS (issue #18, DC08, M06). Precisa do gateway a correr (docker compose up -d).
#
#   ./scripts/testar_gateway.sh            # mostra o resultado
#   ./scripts/testar_gateway.sh --guardar  # grava também em docs/evidencias/<data>-gateway-https/
#
# O certificado é validado contra a autoridade local do Caddy (copiada do contentor), não com -k.
set -euo pipefail
cd "$(dirname "$0")/.."

BASE="https://localhost"
REDE="${REDE:-guimabus}"
CHAVE="${CHAVE:-dev-key-simmap}"
CHAVE_ADMIN="${CHAVE_ADMIN:-dev-admin-simmap}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
CA="$TMP/simmap-ca.crt"

# Espera que o gateway tenha certificado e que a API responda 200 através dele (num arranque a frio a API demora
# alguns segundos e, até lá, o gateway devolve 502).
echo "À espera do gateway e da API..."
pronto=""
for _ in $(seq 1 60); do
  if docker compose cp gateway:/data/caddy/pki/authorities/local/root.crt "$CA" >/dev/null 2>&1 \
      && curl -sf -o /dev/null --cacert "$CA" "$BASE/health"; then
    pronto=1; break
  fi
  sleep 2
done
[ -s "$CA" ] || { echo "Sem certificado do gateway: está a correr? (docker compose up -d gateway)"; exit 1; }
[ -n "$pronto" ] || echo "Aviso: a API não respondeu 200 em /health em 2 min; as verificações seguintes vão mostrar porquê."

falhas=0
linhas=()
verificar() {  # descrição, esperado, obtido
  local estado="ok"
  [ "$2" = "$3" ] || { estado="FALHA"; falhas=$((falhas + 1)); }
  linhas+=("| $1 | $2 | $3 | $estado |")
}
pedir() { curl -s -o /dev/null --cacert "$CA" -w "$1" "${@:2}"; }

verificar "HTTP redireciona para HTTPS" "308 https://localhost/consola" \
  "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://localhost/consola)"
verificar "Certificado válido (cadeia da CA local)" "0" "$(pedir '%{ssl_verify_result}' "$BASE/health")"
verificar "Protocolo" "TLSv1.3" \
  "$(curl -sv --cacert "$CA" -o /dev/null "$BASE/health" 2>&1 | sed -n 's/.*SSL connection using \(TLSv[0-9.]*\).*/\1/p' | head -1)"
verificar "Frontend: mapa" "200 text/html" "$(pedir '%{http_code} %{content_type}' "$BASE/" | cut -d';' -f1)"
verificar "Frontend: consola (rota da app)" "200 text/html" "$(pedir '%{http_code} %{content_type}' "$BASE/consola" | cut -d';' -f1)"
verificar "Feed GTFS-RT (aberto)" "200 application/x-protobuf" \
  "$(pedir '%{http_code} %{content_type}' "$BASE/gtfs-rt/$REDE/vehicle-positions")"
verificar "API REST sem chave" "401" "$(pedir '%{http_code}' "$BASE/api/redes/$REDE/veiculos")"
verificar "API REST com chave" "200" "$(pedir '%{http_code}' -H "X-API-Key: $CHAVE" "$BASE/api/redes/$REDE/veiculos")"
verificar "Gestão com chave de consumidor" "403" "$(pedir '%{http_code}' -H "X-API-Key: $CHAVE" "$BASE/admin/redes/$REDE/cenario")"
verificar "Gestão com chave de administrador" "200" \
  "$(pedir '%{http_code}' -H "X-API-Key: $CHAVE_ADMIN" "$BASE/admin/redes/$REDE/cenario")"
verificar "Cabeçalho Server escondido" "" "$(curl -sI --cacert "$CA" "$BASE/" | grep -i '^server:' || true)"

resumo="$(printf '%s\n' \
  "# Ponto de entrada HTTPS (gateway Caddy)" "" \
  "Verificado com \`./scripts/testar_gateway.sh\` em $(date -u '+%Y-%m-%d %H:%M') (UTC), contra $BASE." "" \
  "| Verificação | Esperado | Obtido | |" "|---|---|---|---|" "${linhas[@]}" "" \
  "Resultado: $([ "$falhas" -eq 0 ] && echo 'todas as verificações passaram' || echo "$falhas verificação(ões) falharam")." "" \
  "Certificado: $(openssl x509 -in "$CA" -noout -subject 2>/dev/null | sed 's/^subject= *//') (autoridade local do Caddy, \`tls internal\`).")"
echo "$resumo"

if [ "${1:-}" = "--guardar" ]; then
  pasta="docs/evidencias/$(date -u +%Y%m%d-%H%M%S)-gateway-https"
  mkdir -p "$pasta"
  echo "$resumo" > "$pasta/resumo.md"
  echo "Gravado em $pasta/"
fi
[ "$falhas" -eq 0 ]
