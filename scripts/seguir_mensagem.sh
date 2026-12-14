#!/usr/bin/env bash
# Segue uma mensagem pelo pipeline, da fonte ao destino, pelo idMensagem (log de rastreio, guião M3 §6.6).
#
#   ./scripts/seguir_mensagem.sh             # escolhe a última posição publicada em posicoes.brutas
#   ./scripts/seguir_mensagem.sh <idMensagem>
#
# Mostra, por ordem, as linhas de todas as rotas (pipeline e réplicas do calculador) com esse id:
# criada no motor -> validada no gestor de fontes -> enriquecida numa das réplicas do calculador ->
# publicada em Redis. Uma mensagem rejeitada aparece com o componente e o motivo.
set -euo pipefail
cd "$(dirname "$0")/.."

ID="${1:-}"
if [ -z "$ID" ]; then
  ID=$(docker compose logs --no-log-prefix --since 60s pipeline 2>/dev/null \
        | grep -o 'id=[0-9a-f-]\{36\} veiculo=[^ ]* criada' | tail -1 | sed 's/^id=\([^ ]*\).*/\1/')
  [ -n "$ID" ] || { echo "Nenhuma mensagem no último minuto. O pipeline está a correr?"; exit 1; }
  echo "A seguir a última mensagem criada: $ID (à espera de 20 s para atravessar o pipeline)"
  sleep 20
fi

docker compose logs --timestamps pipeline calculador 2>/dev/null \
  | grep "id=$ID" \
  | sort -k3,3
