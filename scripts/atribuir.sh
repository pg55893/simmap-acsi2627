#!/usr/bin/env bash
# Convida os colegas para o repositório e atribui a cada um as issues com a sua label pessoa:...
# Preencher os utilizadores do GitHub abaixo (deixar vazio quem ainda não tiver conta).
#
#   ./scripts/atribuir.sh convidar    # envia convites de colaborador
#   ./scripts/atribuir.sh atribuir    # depois de aceitarem: atribui as issues abertas
set -euo pipefail

GH_SOARES="${GH_SOARES:-}"   # João Soares
GH_REIS="${GH_REIS:-}"   # João Reis
GH_GUILHERME="${GH_GUILHERME:-}"   # Guilherme
GH_MARCELO="${GH_MARCELO:-}"   # Marcelo
GH_CAROLINA="${GH_CAROLINA:-}"   # Carolina

REPO_NAME="${REPO_NAME:-simmap-acsi2627}"
OWNER="${OWNER:-$(gh api user --jq .login)}"
R="$OWNER/$REPO_NAME"
MODO="${1:-}"

pessoa() {  # chave utilizador
  [ -z "$2" ] && { echo "sem utilizador para $1 (editar o topo do script)"; return; }
  case "$MODO" in
    convidar)
      gh api -X PUT "repos/$R/collaborators/$2" -f permission=push --silent && echo "convite enviado a $2" ;;
    atribuir)
      for n in $(gh issue list --repo "$R" --label "pessoa:$1" --state open --limit 100 --json number --jq '.[].number'); do
        gh issue edit "$n" --repo "$R" --add-assignee "$2" >/dev/null && echo "#$n → $2"
      done ;;
    *) echo "Uso: $0 convidar|atribuir"; exit 1 ;;
  esac
}

pessoa soares "$GH_SOARES"
pessoa reis "$GH_REIS"
pessoa guilherme "$GH_GUILHERME"
pessoa marcelo "$GH_MARCELO"
pessoa carolina "$GH_CAROLINA"
