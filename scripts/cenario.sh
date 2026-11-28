#!/usr/bin/env bash
# Lista ou muda o cenário ativo de uma rede. O motor aplica-o no ciclo seguinte (sem reiniciar).
#
#   ./scripts/cenario.sh                      # lista os cenários
#   ./scripts/cenario.sh hora-de-ponta        # ativa um cenário na rede guimabus
#   ./scripts/cenario.sh normal outra-rede    # ativa um cenário noutra rede
set -euo pipefail
cd "$(dirname "$0")/.."

NOME="${1:-}"
REDE="${2:-guimabus}"
psql_simmap() {
  docker compose exec -T postgres psql -U "${DB_USER:-simmap}" -d "${DB_NAME:-simmap}" -v ON_ERROR_STOP=1 "$@"
}

if [ -z "$NOME" ]; then
  psql_simmap -c "SELECT rede, nome, CASE WHEN ativo THEN 'ATIVO' ELSE '' END AS estado, descricao FROM cenario ORDER BY rede, id;"
  exit 0
fi

psql_simmap -q -v nome="$NOME" -v rede="$REDE" <<'SQL'
BEGIN;
SELECT count(*) = 1 AS existe FROM cenario WHERE rede = :'rede' AND nome = :'nome' \gset
\if :existe
  UPDATE cenario SET ativo = FALSE WHERE rede = :'rede' AND ativo;
  UPDATE cenario SET ativo = TRUE  WHERE rede = :'rede' AND nome = :'nome';
  COMMIT;
  \echo Cenário :'nome' ativo na rede :'rede'. O motor aplica-o no próximo ciclo.
\else
  ROLLBACK;
  \warn Não existe o cenário :'nome' na rede :'rede'. Corre ./scripts/cenario.sh para ver a lista.
  DO $$ BEGIN RAISE EXCEPTION 'cenário inexistente'; END $$;
\endif
SQL
