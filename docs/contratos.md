# Contratos entre componentes

Este é o acordo entre quem escreve e quem lê cada pipe ou chave. Quem o mudar avisa o grupo e atualiza este ficheiro no mesmo PR.

## Tópicos Kafka (pipes)

| Tópico | Produz | Consome | Conteúdo |
|---|---|---|---|
| `posicoes.brutas` | motor de simulação; conector do feed externo | gestor de fontes | EstadoVeiculo sem previsões |
| `posicoes.normalizadas` | gestor de fontes | calculador de atrasos e previsões | EstadoVeiculo validado |
| `estado.enriquecido` | calculador | publicador (grupo `publicador`); gravador (grupo `gravador`); calculador de indicadores (grupo `indicadores`) | EstadoVeiculo com previsões |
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
| `indicadores:{rede}` | string | JSON de indicadores (abaixo), atualizado a cada 15 s |

## API (porta 8000)

| Método e caminho | Acesso | Resposta |
|---|---|---|
| `GET /gtfs-rt/{rede}/vehicle-positions` | aberto | GTFS-RT protobuf (`?debug=true` devolve texto) |
| `GET /gtfs-rt/{rede}/trip-updates` | aberto | GTFS-RT protobuf |
| `GET /api/redes/{rede}/veiculos` | `X-API-Key` | JSON com o último estado de cada veículo |
| `GET /api/paragens/{id}/previsoes?rede=` | `X-API-Key` | JSON com as próximas chegadas |
| `GET /api/redes/{rede}/indicadores` | `X-API-Key` | JSON de indicadores; 404 enquanto não houver dados |
| `GET /health` | aberto | estado do Redis |

Sem chave ou com chave inválida: `401`. O feed e `/veiculos` só incluem veículos com estado até 60 s antes do último ciclo (`ESTADO_IDADE_MAX_S`): quem sai de circulação desaparece sem ser preciso limpar o Redis.

## Cenários (tabela `cenario`, P2)

O motor de simulação lê em cada ciclo o cenário com `ativo = true` da sua rede. Sem nenhum ativo, usa os valores da configuração (`simmap.veiculos`). Os parâmetros são JSON e qualquer campo pode faltar:

| Campo | Por omissão | Efeito |
|---|---|---|
| `veiculos` | `simmap.veiculos` | número de veículos em circulação |
| `atrasoMedioS` | 0 | atraso (s) para onde os veículos tendem |
| `variacaoAtrasoS` | 12 | variação aleatória máxima do atraso por ciclo (s) |
| `velocidade` | 1.0 | fator de velocidade ao longo da forma |
| `linhasSuspensas` | `[]` | `route_id` sem serviço: os veículos mudam para outras linhas |
| `atrasoExtraLinhas` | `{}` | atraso adicional por `route_id`, em segundos |

Cenários de exemplo da Guimabus: `normal` (ativo), `hora-de-ponta`, `perturbacao-linha` e `carga-rnf13` (300 veículos). Para mudar: `./scripts/cenario.sh <nome>`.

## Indicadores (calculador de indicadores, P4)

Calculados sobre as observações de `estado.enriquecido` dos últimos 5 min (`simmap.indicadores.janela-s`). Uma observação é **pontual** se o atraso estiver entre −60 s e +300 s (`pontual-min-s`, `pontual-max-s`). As linhas vêm da menos para a mais pontual.

```json
{
  "rede": "guimabus", "instante": 1797000000, "janelaS": 300, "pontualMinS": -60, "pontualMaxS": 300,
  "global": { "linha": "*", "nomeCurto": "rede", "cor": null, "observacoes": 600, "veiculos": 30, "atrasoMedioS": 96.0, "pontualidadePct": 82.4 },
  "linhas": [ { "linha": "GUI1", "nomeCurto": "003", "cor": "339933", "observacoes": 40, "veiculos": 2, "atrasoMedioS": 512.0, "pontualidadePct": 41.2 } ]
}
```

Histórico: a cada 5 min é gravada uma linha por linha de autocarro (e `*` para a rede) na tabela `indicador_linha`.

## Progresso da forma (issue #5)

`progressoForma` é um campo JSON opcional: índice fracionário, começando em zero, na lista ordenada de pontos da forma da viagem. Ex.: `3.5` é o meio do segmento entre os índices 3 e 4. O motor fornece-o; mensagens anteriores e fontes reais sem este campo continuam compatíveis. O calculador usa a projeção da posição na forma quando o progresso não existe; se houver projeções praticamente indistinguíveis em partes afastadas do percurso, não inventa previsões. O ETA é o instante atual + tempo de horário restante interpolado entre paragens + atraso atual, limitado ao futuro e à ordem das paragens. Esta é uma heurística do protótipo, não uma previsão calibrada.
