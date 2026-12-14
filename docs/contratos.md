# Contratos entre componentes

Este é o acordo entre quem escreve e quem lê cada pipe ou chave. Quem o mudar avisa o grupo e atualiza este ficheiro no mesmo PR.

## Tópicos Kafka (pipes)

| Tópico | Produz | Consome | Conteúdo |
|---|---|---|---|
| `posicoes.brutas` | motor de simulação; conector do feed externo | gestor de fontes | EstadoVeiculo sem previsões |
| `posicoes.normalizadas` | gestor de fontes | calculador de atrasos e previsões | EstadoVeiculo validado |
| `estado.enriquecido` | calculador | publicador (grupo `publicador`); gravador (grupo `gravador`); calculador de indicadores (grupo `indicadores`) | EstadoVeiculo com previsões |
| `posicoes.rejeitadas` | qualquer filtro (Dead Letter Channel) | (consola do Kafka / Kafka UI) | `Rejeicao` v1 (abaixo) e cabeçalho `motivo` |

Os nomes dos tópicos estão em `pipeline/src/main/resources/application.yml` (`simmap.topicos.*`) e o tópico de entrada de cada filtro em `simmap.entradas.*` (por omissão, o pipe da tabela). 3 partições, retenção 24 h.

**Chave das mensagens: `rede/veículo`** (DC04 revista no M3; no M2 era a rede). O Kafka só garante a ordem dentro de uma partição: com esta chave as posições de cada veículo chegam por ordem e as de veículos diferentes repartem-se pelas 3 partições, e portanto pelas réplicas do calculador (grupo `calculador`, 3 réplicas). Com a chave `rede` e uma só rede, todas as mensagens iam para a mesma partição e as réplicas não repartiam nada.

**Repetidas.** Cada mensagem tem um `idMensagem` (UUID) atribuído na fonte e mantido ao longo do pipeline. Todos os filtros são idempotentes (Idempotent Consumer do Camel): um `idMensagem` já visto pela rota é ignorado e fica no log (`repetida, ignorada`). Cada rota recorda os últimos `simmap.idempotencia.tamanho` (10 000) ids, em memória.

**Atrasadas ou fora de ordem.** O gestor de fontes rejeita posições com `instante` mais de 1 h no passado ou 10 min no futuro (motivo `instante fora da janela aceite`). O publicador descarta uma posição mais antiga do que a última publicada do mesmo veículo (log `fora de ordem, descartada`): o feed nunca recua. O gravador guarda-a (o histórico regista o que chegou).

## EstadoVeiculo (JSON, DC02)

```json
{
  "esquema": "EstadoVeiculo",
  "versao": 1,
  "idMensagem": "3f6b2c1e-8a47-4d2b-9c0e-5e1f7a9b2d40",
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
- `esquema`, `versao` e `idMensagem` são obrigatórios e atribuídos pela fonte (motor ou conector). O gestor de fontes rejeita um esquema ou uma versão que não conhece (`versão do esquema não suportada`).

## Rejeicao (JSON, posicoes.rejeitadas)

```json
{
  "esquema": "Rejeicao",
  "versao": 1,
  "idMensagem": "3f6b2c1e-8a47-4d2b-9c0e-5e1f7a9b2d40",
  "componente": "gestor-fontes",
  "motivo": "posição fora da área da rede",
  "instante": 1797000003,
  "original": "{\"esquema\":\"EstadoVeiculo\",\"versao\":1, ...}"
}
```

- `original`: a mensagem tal como chegou ao filtro, sem alterações (também quando não é JSON válido).
- `componente`: a rota que a rejeitou (`gestor-fontes`, `calculador-previsoes`, `publicador`, `gravador-historico`, `indicadores-registo`).
- `idMensagem`: o da original, quando se conseguiu ler; ausente se a original não for JSON.
- O gestor de fontes rejeita logo as inválidas; nos outros filtros, um erro inesperado (por exemplo, o Redis ou o PostgreSQL em baixo) é tentado mais 2 vezes, com 0,5 s de intervalo, e só depois vai para este canal.

## Rastreio de uma mensagem

Todas as rotas escrevem no logger `simmap.rastreio` uma linha com `id=<idMensagem>` (nível em `SIMMAP_LOG_RASTREIO`, por omissão `INFO`). `./scripts/seguir_mensagem.sh [<idMensagem>]` junta as linhas do pipeline e das réplicas do calculador e mostra o percurso: `criada em motor-simulacao` → `validada em gestor-fontes` → `enriquecida em calculador-previsoes` (com a réplica no prefixo, `calculador-2`) → `publicada em Redis`.

## Redis (último estado, DC03)

| Chave | Tipo | Conteúdo |
|---|---|---|
| `estado:{rede}` | hash | campo = veículo, valor = EstadoVeiculo JSON |
| `ciclo:{rede}` | string | instante do último estado publicado |
| `previsoes:{rede}:{paragem}` | hash | campo = veículo, valor = `{veiculo, linha, viagem, chegadaPrevista, atraso, instante}` |
| `indicadores:{rede}` | string | JSON de indicadores (abaixo), atualizado a cada 15 s |

## API (porta 8000; pelo gateway: https://localhost)

| Método e caminho | Acesso | Resposta |
|---|---|---|
| `GET /gtfs-rt/{rede}/vehicle-positions` | aberto | GTFS-RT protobuf (`?debug=true` devolve texto) |
| `GET /gtfs-rt/{rede}/trip-updates` | aberto | GTFS-RT protobuf |
| `GET /api/redes/{rede}/veiculos` | `X-API-Key` | JSON com o último estado de cada veículo |
| `GET /api/paragens/{id}/previsoes?rede=` | `X-API-Key` | JSON com as próximas chegadas: `{veiculo, linha, viagem, chegadaPrevista, chegadaPlaneada, atraso, instante, nomeCurto, cor, destino}`; `chegadaPlaneada` = `chegadaPrevista − atraso` (RF20: a hora a que o veículo chegaria sem atraso, no relógio da simulação); sem previsões escritas há mais de 60 s antes do último ciclo (`PREVISAO_IDADE_MAX_S`) |
| `GET /api/redes` | `X-API-Key` | RF04: `{redes: [{id, nome, municipio, operador, importadaEm, linhas, paragens}]}`; nome e município de `data/gtfs/redes.json`, `importadaEm` da tabela `rede` (`null` se nunca importada ou sem PostgreSQL) |
| `GET /api/redes/{rede}/paragens` | `X-API-Key` | `{paragens: [{id, nome, latitude, longitude}]}`: só as servidas por alguma viagem (GTFS); 404 se a rede não existir; `?linha=003` (ou o `route_id`): só as da linha (RF21) |
| `GET /api/redes/{rede}/linhas/{linha}/veiculos` | `X-API-Key` | RF26: `{linha: {id, nomeCurto, nome, cor}, ultimoCiclo, veiculos}`; `{linha}` é o `route_id` (GUI1) ou o nome curto (003); 404 se não existir |
| `GET /api/redes/{rede}/linhas/{linha}/previsoes` | `X-API-Key` | RF26: próximas chegadas da linha a cada paragem do percurso: `[{paragem, nomeParagem, veiculo, viagem, destino, chegadaPrevista, chegadaPlaneada, atraso}]` |
| `GET /api/redes/{rede}/linhas` | `X-API-Key` | `{linhas: [{id, nomeCurto, nome, cor}]}` (routes.txt) |
| `GET /admin/redes/{rede}/cenario` | chave **admin** | `{rede, ativo, cenarios: [{nome, descricao, parametros, ativo}]}` |
| `PUT /admin/redes/{rede}/cenario` | chave **admin** | corpo `{"nome": "hora-de-ponta"}` → `{rede, ativo}`; 404 se o cenário não existir |
| `GET /admin/redes/{rede}/fonte` | chave **admin** | `{rede, fonte: "simulado"\|"real", circuito, alerta}` |
| `PUT /admin/redes/{rede}/fonte` | chave **admin** | corpo `{"fonte": "real"}` → estado da fonte; 422 se não for `simulado` ou `real` |
| `POST /admin/redes/{rede}/cenarios` | chave **admin** | RF06/RF10: `{nome, descricao?, base?, parametros?}` → 201; `base` duplica outro cenário (os `parametros` dados sobrepõem-se); `nome` em minúsculas, números e hífenes; 409 se já existir; 422 se os parâmetros estiverem fora dos limites ou uma linha não existir |
| `PUT /admin/redes/{rede}/cenarios/{nome}` | chave **admin** | RF10: `{descricao, parametros}`; se o cenário estiver ativo, o motor aplica-o no ciclo seguinte |
| `DELETE /admin/redes/{rede}/cenarios/{nome}` | chave **admin** | RF10: 204; 409 se for o ativo |
| `GET /admin/redes/{rede}/registo?limite=50` | chave **admin** | RNF18: `{registo: [{id, instante, tipo, cenario, detalhe}]}`, do mais recente; `tipo`: `inicio`, `fim`, `fonte`, `erro`, `recuperacao`, `cenario-criado`, `cenario-editado`, `cenario-apagado` |
| `GET /admin/redes/{rede}/historico?formato=csv\|json&desde=&ate=` ou `?simulacao=<id>` | chave **admin** | RF27: estados gravados (`instante, veiculo, linha, viagem, atraso, origem, latitude, longitude`) em CSV ou JSON (uma linha por estado), por omissão a última hora, máximo 24 h; `simulacao` = id de um `inicio` do registo (até ao início seguinte) |
| `POST /admin/redes/{rede}/importacoes` | chave **admin** | `202 {id, rede, estado: "em_curso"}` e `Location`; importa `data/gtfs/{rede}/` ou `{rede}.zip` em segundo plano; 404 sem GTFS; 409 se já houver uma em curso |
| `GET /admin/importacoes/{id}` | chave **admin** | `{id, rede, origem, estado, criadaEm, terminadaEm, duracao_s, fases: [{fase, duracao_s}], erros, avisos, contagens}`; `estado`: `em_curso`, `concluida`, `invalida` (erros de validação, nada escrito) ou `falhou` |
| `GET /api/redes/{rede}/indicadores` | `X-API-Key` | JSON de indicadores; 404 enquanto não houver dados |
| `GET /health` | aberto | estado do Redis |

Sem chave, com chave inválida ou revogada: `401`. As chaves validam-se pelo hash SHA-256 na tabela `chave_api` (M05, DC11), com cache de `CHAVES_CACHE_S` (30 s): uma revogação vale ao fim desse tempo, no máximo. Se o PostgreSQL falhar, as chaves já vistas continuam aceites e as outras recebem `503`. Gerir chaves: `./scripts/chaves.sh`. Nos endpoints `/admin` (#17, DC05), uma chave válida que não seja de administrador (coluna `admin` da tabela `chave_api`) recebe `403`; se o PostgreSQL dos cenários falhar, `503`. O feed e `/veiculos` só incluem veículos com estado até 60 s antes do último ciclo (`ESTADO_IDADE_MAX_S`): quem sai de circulação desaparece sem ser preciso limpar o Redis.

O feed segue as regras do MobilityData GTFS-Realtime Validator (issue #9): o `header.timestamp` nunca é anterior ao de nenhuma entidade, as chegadas de paragens seguidas são estritamente crescentes (+1 s quando o horário repete a hora) e `schedule_relationship` vem sempre preenchido (`SCHEDULED`). Cada viagem tem no máximo um veículo. Validar: `./scripts/validar_gtfs_rt.sh`.


## Seleção e estado da fonte externa (#11)

- `fonte:{rede}` seleciona a fonte `real` ou `simulado`. Sem valor, o motor usa a fonte simulada.
- `fonte:circuito:{rede}` guarda o estado do circuito da fonte externa.
- `fonte:alerta:{rede}` guarda o alerta de indisponibilidade, que é removido quando a leitura recupera ou quando a fonte externa é desativada.
- `SIMMAP_FONTE_REAL_URL` configura o endereço do feed e `SIMMAP_FONTE_REAL_PERIODO_MS` define o intervalo entre leituras.

## Cenários (tabela `cenario`, P2)

O motor de simulação lê em cada ciclo o cenário com `ativo = true` da sua rede. Sem nenhum ativo, usa os valores da configuração (`simmap.veiculos`). Os parâmetros são JSON e qualquer campo pode faltar:

| Campo | Por omissão | Efeito |
|---|---|---|
| `veiculos` | `simmap.veiculos` | número de veículos em circulação |
| `atrasoMedioS` | 0 | atraso (s) para onde os veículos tendem |
| `variacaoAtrasoS` | 12 | variação aleatória máxima do atraso por ciclo (s) |
| `velocidade` | 1.0 | fator de velocidade ao longo da forma |
| `linhasSuspensas` | `[]` | `route_id` sem serviço: os veículos mudam para outras linhas (na API de gestão também se aceita o nome curto, 003) |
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

## Validação e normalização das posições (issue #4, P6, M12)

O gestor de fontes recebe mensagens do tópico posicoes.brutas,
independentemente de terem origem simulada ou real.

### Regras de validação

- A mensagem não pode ser nula.
- A rede é obrigatória e deve corresponder à rede configurada.
- O identificador do veículo é obrigatório.
- A viagem é obrigatória e deve existir no repositório GTFS.
- A latitude e a longitude são obrigatórias e devem ser valores finitos.
- A latitude deve estar entre -90 e 90 graus.
- A longitude deve estar entre -180 e 180 graus.
- A posição deve pertencer à área geográfica da rede.
- A área da rede corresponde ao retângulo delimitado pelas coordenadas
  mínimas e máximas das formas e paragens do GTFS.
- O instante não pode estar mais de 600 segundos no futuro.
- O instante não pode estar mais de 3600 segundos no passado.
- A origem deve ser simulado ou real.

### Regras de normalização

- As coordenadas são arredondadas a seis casas decimais.
- Quando a linha está em falta, é preenchida a partir da viagem GTFS.
- Os restantes campos são preservados.

### Encaminhamento

- Mensagens válidas: posicoes.normalizadas.
- Mensagens inválidas: posicoes.rejeitadas.
- As mensagens rejeitadas preservam o conteúdo original e incluem
  o cabeçalho motivo com a causa da rejeição.
- Uma mensagem inválida não impede o processamento das seguintes.

### Testes automatizados

A implementação é verificada através de testes unitários,
testes com dados GTFS reais e testes da rota Apache Camel.

Os testes Camel utilizam AdviceWith e MockEndpoint para substituir
os endpoints Kafka, permitindo verificar o encaminhamento sem
depender da infraestrutura externa.

### Identificação dos veículos

Os identificadores dos veículos simulados são gerados dinamicamente
pelo motor de simulação. Os identificadores dos veículos reais são
fornecidos pelo feed GTFS-Realtime.

Como o GTFS estático não disponibiliza um catálogo individual de
veículos, o gestor valida a presença do identificador, a rede e a
existência da viagem associada, mas não confirma a existência
individual do veículo num registo de frota.

## Importador GTFS → PostGIS (issue #7, DC10)

Pipeline batch de filtros em `api/app/importador.py`: **ler** (CSV de uma pasta ou zip) → **validar** (RF02) → **transformar** (registos e geometrias EWKT) → **carregar** (uma transação: apaga e copia os dados da rede com `COPY`). Cada fase é medida (RNF16).

| Tabela | Chave | Conteúdo |
|---|---|---|
| `paragem` | (rede, id) | nome, `posicao` Point 4326 (stops.txt com location_type 0, 1 ou 2) |
| `linha` | (rede, id) | nome curto, nome, cor (routes.txt) |
| `forma` | (rede, id) | `tracado` LineString 4326 (shapes.txt, pontos por ordem); `aproximado` = TRUE quando o GTFS não traz o traçado e o importador o gera pela sequência das paragens (RF03, id `aprox-<linha>-<n>`) |
| `viagem` | (rede, id) | linha, serviço, sentido, forma, destino (trips.txt) |
| `passagem` | (rede, viagem, sequencia) | paragem, `chegada_s`, `partida_s` em segundos desde a meia-noite do dia de serviço (pode passar de 86 400) |
| `importacao` | id | estado, fases, erros, avisos e contagens de cada importação |

Erros (param a importação; nada é escrito): ficheiro obrigatório em falta (agency, stops, routes, trips, stop_times e calendar ou calendar_dates), coluna obrigatória em falta, id vazio ou repetido, viagem de uma linha inexistente, horário de uma viagem ou paragem inexistente, paragem sem coordenadas válidas, `stop_sequence` inválido, hora mal formada. Avisos: viagem sem horário, linha sem traçado, traçado inexistente ou com menos de 2 pontos, serviço sem calendário, estação-mãe inexistente, paragem que nenhuma viagem serve. Cada regra regista a quantidade e até 10 exemplos.

## Registo das simulações (RNF18, tabela `registo_simulacao`)

Uma "simulação" é o período em que um cenário está ativo: começa com um registo `inicio` (cenário ativado na consola, ou o estado inicial no arranque da API) e acaba com o `fim` desse cenário. A gestão regista também as trocas de fonte e a criação, edição e remoção de cenários. Um observador na API (`app/registador.py`, a cada `REGISTO_INTERVALO_S`, 10 s por omissão) regista como `erro` o pipeline sem ciclos há mais de 45 s, o circuito do feed externo aberto e os alertas da fonte, e como `recuperacao` o regresso ao normal.
