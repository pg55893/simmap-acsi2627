#!/usr/bin/env bash
# Teste de recombinação do pipeline (guião M3 §7; propriedade 5 do padrão Pipes and Filters).
#
#   ./scripts/teste_recombinacao.sh
#
# 1. Mostra o diff do commit que acrescentou o filtro anonimizador: só a rota nova e configuração,
#    nenhuma das outras rotas alterada.
# 2. Insere o anonimizador entre o gestor de fontes e o calculador só por configuração
#    (SIMMAP_ANONIMIZADOR=true, SIMMAP_ENTRADA_CALCULADOR=posicoes.anonimizadas) e confirma que a API passa
#    a mostrar veículos com pseudónimo (A + 6 carateres) e que uma mensagem atravessa o filtro novo.
# 3. Retira-o (configuração por omissão) e confirma que os identificadores originais voltam.
#
# Precisa do sistema a correr (docker compose up -d). Resultados em docs/evidencias/<data>-recombinacao/.
set -euo pipefail
cd "$(dirname "$0")/.."

API="${API:-http://localhost:8000}"
CHAVE="${API_KEY:-dev-key-simmap}"
REDE="${REDE:-guimabus}"
DIR="docs/evidencias/$(date +%Y%m%d-%H%M)-recombinacao"
mkdir -p "$DIR"
FALHAS=0

veiculos() { curl -fsS -H "X-API-Key: $CHAVE" "$API/api/redes/$REDE/veiculos"; }
# Conta os veículos publicados depois do instante $1 cujo id corresponde à expressão $2
contar() {
  veiculos | python3 -c '
import json, re, sys
desde, padrao = int(sys.argv[1]), re.compile(sys.argv[2])
v = json.load(sys.stdin)["veiculos"]
print(sum(1 for e in v if e["instante"] >= desde and padrao.fullmatch(e["veiculo"])))' "$1" "$2"
}
esperar() {  # esperar <desde> <regex> <descrição>
  for _ in $(seq 1 40); do
    n=$(contar "$1" "$2" 2>/dev/null || echo 0)
    [ "$n" -gt 0 ] && { echo "  $n veículos $3"; return 0; }
    sleep 5
  done
  echo "  FALHA: nenhum veículo $3 ao fim de 200 s"; FALHAS=$((FALHAS + 1)); return 1
}

echo "1/3 Diff do commit que inseriu o filtro"
COMMIT=$(git log --format=%h --grep="Inserir o filtro anonimizador" -1 2>/dev/null || true)
if [ -n "$COMMIT" ]; then
  git show --stat --format="commit %h%n%s%n" "$COMMIT" | tee "$DIR/diff-insercao.txt"
  OUTRAS=$(git show --name-only --format= "$COMMIT" | grep 'routes/' | grep -v AnonimizadorRoute || true)
  if [ -z "$OUTRAS" ]; then echo "  PASS: nenhuma outra rota alterada"; else echo "  FAIL: alterou $OUTRAS"; FALHAS=$((FALHAS + 1)); fi
else
  echo "  (sem histórico git: ver o diff no repositório)" | tee "$DIR/diff-insercao.txt"
fi
veiculos > "$DIR/antes.json"

echo "2/3 Inserir o anonimizador (só configuração) e reiniciar o pipeline e o calculador"
T=$(date +%s)
SIMMAP_ANONIMIZADOR=true SIMMAP_ENTRADA_CALCULADOR=posicoes.anonimizadas \
  docker compose up -d kafka-init pipeline calculador >/dev/null 2>&1
esperar "$T" 'A[0-9A-F]{6}' "com pseudónimo" && veiculos > "$DIR/com-anonimizador.json"
./scripts/seguir_mensagem.sh > "$DIR/rastreio-com-anonimizador.txt" 2>&1 || true
if grep -q "anonimizada em anonimizador" "$DIR/rastreio-com-anonimizador.txt"; then
  echo "  PASS: a mensagem passou pelo filtro novo"; grep -o "id=.*" "$DIR/rastreio-com-anonimizador.txt" | sed 's/^/    /'
else
  echo "  FAIL: o rastreio não mostra o anonimizador"; FALHAS=$((FALHAS + 1))
fi

echo "3/3 Retirar o anonimizador (configuração por omissão)"
T=$(date +%s)
docker compose up -d pipeline calculador >/dev/null 2>&1
esperar "$T" 'V[0-9]+' "com o identificador original" && veiculos > "$DIR/depois.json"

{
  echo "# Teste de recombinação ($(date '+%Y-%m-%d %H:%M'))"
  echo
  echo "Inserir o filtro anonimizador entre o gestor de fontes e o calculador e retirá-lo, só por configuração."
  echo
  echo '```'; cat "$DIR/diff-insercao.txt"; echo '```'
  echo
  echo "Rastreio de uma mensagem com o filtro inserido:"
  echo; echo '```'; grep -o "id=.*" "$DIR/rastreio-com-anonimizador.txt" || true; echo '```'
  echo
  [ "$FALHAS" -eq 0 ] && echo "Resultado: PASS" || echo "Resultado: $FALHAS falha(s)"
} > "$DIR/resumo.md"
echo "Resultados em $DIR/"
[ "$FALHAS" -eq 0 ] && echo "RESULTADO: PASS" || { echo "RESULTADO: $FALHAS falha(s)"; exit 1; }
