#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

BROKER="kafka:9092"
TOPICO="posicoes.brutas"

echo "Issue #13 - Teste de mensagens invalidas"
echo "A obter uma mensagem valida do simulador..."

BASE=$(docker compose exec -T kafka \
    /opt/kafka/bin/kafka-console-consumer.sh \
    --bootstrap-server "$BROKER" \
    --topic "$TOPICO" \
    --max-messages 1 \
    --timeout-ms 60000)

export BASE

REDE=$(python3 -c '
import json, os
print(json.loads(os.environ["BASE"])["rede"])
')

export TESTE_ID="issue13-$(date +%s)"

FORA_REDE=$(python3 -c '
import json, os, time, uuid
d = json.loads(os.environ["BASE"])
d["idMensagem"] = str(uuid.uuid4())
d["veiculo"] = os.environ["TESTE_ID"] + "-fora-rede"
d["latitude"] = 0.0
d["longitude"] = 0.0
d["instante"] = int(time.time())
print(json.dumps(d))
')

INSTANTE_ANTIGO=$(python3 -c '
import json, os, time, uuid
d = json.loads(os.environ["BASE"])
d["idMensagem"] = str(uuid.uuid4())
d["veiculo"] = os.environ["TESTE_ID"] + "-antigo"
d["instante"] = int(time.time()) - 7200
print(json.dumps(d))
')

JSON_INVALIDO="{json invalido $TESTE_ID"

publicar() {
    printf '%s|%s\n' "$REDE" "$1" |
        docker compose exec -T kafka \
        /opt/kafka/bin/kafka-console-producer.sh \
        --bootstrap-server "$BROKER" \
        --topic "$TOPICO" \
        --property parse.key=true \
        --property 'key.separator=|'
}

echo "Identificador do teste: $TESTE_ID"

echo "TESTE 1 - JSON malformado"
publicar "$JSON_INVALIDO"

echo "TESTE 2 - Posicao fora da rede"
publicar "$FORA_REDE"

echo "TESTE 3 - Instante antigo"
publicar "$INSTANTE_ANTIGO"

echo "A verificar as mensagens rejeitadas..."
sleep 5

RESULTADOS=$(docker compose exec -T kafka \
    /opt/kafka/bin/kafka-console-consumer.sh \
    --bootstrap-server "$BROKER" \
    --topic posicoes.rejeitadas \
    --from-beginning \
    --property print.timestamp=true \
    --property print.key=true \
    --property print.headers=true \
    --timeout-ms 10000 2>/dev/null || true)

ATUAIS=$(printf '%s\n' "$RESULTADOS" | awk '
/^CreateTime:/ {
    if (registo != "") print registo
    registo = $0
    next
}
{
    registo = registo " " $0
}
END {
    if (registo != "") print registo
}' | grep "$TESTE_ID" || true)

printf '%s\n' "$ATUAIS"

FALHAS=0

verificar() {
    if printf '%s\n' "$ATUAIS" | grep -F "$1" | grep -Fq "$2"; then
        echo "PASS - $3"
    else
        echo "FAIL - $3"
        FALHAS=$((FALHAS + 1))
    fi
}

verificar "{json invalido" "Unexpected character" "JSON malformado"
verificar "$TESTE_ID-fora-rede" "posição fora da área da rede" "Posicao fora da rede"
verificar "$TESTE_ID-antigo" "instante fora da janela aceite" "Instante antigo"
verificar "$TESTE_ID-fora-rede" '"componente":"gestor-fontes"' "Formato Rejeicao v1 (componente)"
verificar "$TESTE_ID-fora-rede" '"esquema":"Rejeicao"' "Formato Rejeicao v1 (esquema)"

echo "========================================"

if [ "$FALHAS" -eq 0 ]; then
    echo "RESULTADO: 5/5 verificações PASS"
else
    echo "RESULTADO: $FALHAS testes FAIL"
    exit 1
fi

echo "Confirmar visualmente a continuidade do mapa."
