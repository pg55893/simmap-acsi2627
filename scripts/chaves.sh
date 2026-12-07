#!/usr/bin/env bash
# Gestão das chaves de API (M05). Só o hash fica na tabela chave_api (DC11).
#
#   ./scripts/chaves.sh criar app-demo       # cria e mostra a chave uma única vez
#   ./scripts/chaves.sh criar consola --admin   # chave de administrador (endpoints /admin)
#   ./scripts/chaves.sh listar               # início do hash, estado, data e consumidor
#   ./scripts/chaves.sh revogar 3f9a1c2b     # revoga pelo início do hash (mín. 8 caracteres)
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose exec -T api python -m app.chaves "$@"
