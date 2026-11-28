# Contratos entre componentes

Este é o acordo entre quem escreve e quem lê cada pipe ou chave. Quem o mudar avisa o grupo e atualiza este ficheiro no mesmo PR.

## Tópicos Kafka (pipes)

| Tópico | Produz | Consome | Conteúdo |
|---|---|---|---|
| `posicoes.brutas` | motor de simulação; conector do feed externo | gestor de fontes | EstadoVeiculo sem previsões |
| `posicoes.normalizadas` | gestor de fontes | calculador de atrasos e previsões | EstadoVeiculo validado |
| `estado.enriquecido` | calculador | publicador (grupo `publicador`); gravador (grupo `gravador`); calculador de indicadores | EstadoVeiculo com previsões |
| `posicoes.rejeitadas` | gestor de fontes | (consola de administração) | mensagem original + cabeçalho `motivo` |

Chave das mensagens: a rede (DC04, uma partição por rede). 3 partições, retenção 24 h.

## EstadoVeiculo (JSON, DC02)

```json
{
  "rede": "guimabus",
  "veiculo": "V001",
  "viagem": "GUI56-1",
  "linha": "GUI1",
  "latitude": 41.4412,
  "longitude": -8.2951,
  "instante": 1797000000,
  "atraso": 45,
  "previsoes": [ { "paragem": "GUI543", "sequencia": 2, "chegadaPrevista": 1797000060 } ],
  "origem": "simulado"
}
```

- `instante` e `chegadaPrevista` em epoch (segundos). `atraso` em segundos, positivo = atrasado.
- `origem`: `simulado` ou `real`. O resto do pipeline não distingue as duas (RF30, RNF17).

## Redis (último estado, DC03)

| Chave | Tipo | Conteúdo |
|---|---|---|
| `estado:{rede}` | hash | campo = veículo, valor = EstadoVeiculo JSON |
| `ciclo:{rede}` | string | instante do último estado publicado |
| `previsoes:{rede}:{paragem}` | hash | campo = veículo, valor = `{veiculo, linha, viagem, chegadaPrevista, atraso, instante}` |

## API (porta 8000)

| Método e caminho | Acesso | Resposta |
|---|---|---|
| `GET /gtfs-rt/{rede}/vehicle-positions` | aberto | GTFS-RT protobuf (`?debug=true` devolve texto) |
| `GET /gtfs-rt/{rede}/trip-updates` | aberto | GTFS-RT protobuf |
| `GET /api/redes/{rede}/veiculos` | `X-API-Key` | JSON com o último estado de cada veículo |
| `GET /api/paragens/{id}/previsoes?rede=` | `X-API-Key` | JSON com as próximas chegadas |
| `GET /health` | aberto | estado do Redis |

Sem chave ou com chave inválida: `401`.
