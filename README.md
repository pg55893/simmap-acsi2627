# SimMAP · protótipo (Momento 3)

Simulador de dados de mobilidade em tempo real para o Minho Access Point (cliente: Pentágono Urbano).
ACSI 2026/27, MEGSI, Universidade do Minho · grupo TP2-6: Carolina, Guilherme, João Reis, João Soares, Marcelo.

O protótipo segue a arquitetura do relatório: **Pipes and Filters**, com **Apache Kafka** nos pipes e **Apache Camel** nos filtros (uma rota por filtro), o último estado em **Redis**, os dados de base e o histórico em **PostgreSQL + PostGIS** e a saída em **GTFS-Realtime** e numa API REST com chaves, atrás de um gateway **HTTPS** (DC01–DC12). A rede de exemplo é a Guimabus (Guimarães).

## Como executar o SimMAP

### 1. O que é preciso

| | |
|---|---|
| Docker Desktop | macOS, Windows ou Linux, com **6 GB de memória** atribuídos (Settings → Resources) e ~5 GB livres em disco |
| Git | para obter o código (ou descarregar o zip da versão `v1.0` em *Releases*) |
| Portas livres | 80, 443, 8000, 8080, 8081, 5432, 6379 e 29092 |
| Internet | só na primeira execução (imagens Docker e dependências) e para o fundo do mapa (OpenStreetMap) |

Não é preciso instalar Java, Python nem Node: tudo é compilado dentro dos contentores.

Versões usadas: **Java 21** (Eclipse Temurin), **Apache Camel 4.8** (Java DSL) com Spring Boot 3.3, **Apache Kafka 3.8** (modo KRaft, imagem `apache/kafka:3.8.1`), Python 3.12, PostgreSQL 16 + PostGIS 3.4, Redis 7.4, Node 22 (só para compilar a app).

### 2. Obter o código e arrancar

```bash
git clone https://github.com/pg55893/simmap-acsi2627.git
cd simmap-acsi2627
docker compose up -d --build
```

A primeira vez demora **5 a 10 minutos** (descarrega as imagens e compila o pipeline Java, a API e a app). As seguintes demoram menos de um minuto. O `.env` é opcional: sem ele usam-se os valores de desenvolvimento de `.env.example` (rede `guimabus`, 30 veículos, ciclo de 15 s, chaves `dev-key-simmap` e `dev-admin-simmap`).

### 3. Confirmar que está a funcionar

```bash
docker compose ps          # kafka, postgres, redis, pipeline, calculador (3 réplicas), api, frontend e gateway "running" (kafka-init termina sozinho)
```

Ao fim de 1 a 2 minutos o mapa mostra os autocarros a mexer, atualizados a cada 15 s. Se não aparecerem, ver **Problemas comuns** abaixo.

### 4. Abrir

| O quê | Endereço | Acesso |
|---|---|---|
| App de demonstração (mapa, paragens, pontualidade) | https://localhost | aberto |
| Consola de gestão (cenário e fonte de dados) | https://localhost/consola | chave de administrador `dev-admin-simmap` |
| Documentação interativa da API | https://localhost/docs | |
| Feed GTFS-Realtime, VehiclePositions | https://localhost/gtfs-rt/guimabus/vehicle-positions (`?debug=true` para ler em texto) | aberto |
| Feed GTFS-Realtime, TripUpdates | https://localhost/gtfs-rt/guimabus/trip-updates | aberto |
| API REST (redes, veículos e previsões por linha e por paragem, indicadores) | https://localhost/api/redes/guimabus/veiculos, …/linhas/003/veiculos, …/linhas/003/previsoes (lista completa em `/docs`) | cabeçalho `X-API-Key: dev-key-simmap` |
| Kafka UI (tópicos e grupos de consumidores) | `docker compose --profile ferramentas up -d kafka-ui` → http://localhost:8090 | |

O browser avisa que o certificado não é de confiança: o gateway usa uma autoridade de certificação local (ver **HTTPS** abaixo para confiar nela uma vez). Em alternativa, em desenvolvimento, a app e a API respondem também sem TLS em http://localhost:8080 e http://localhost:8000.

Experimentar a API no terminal:

```bash
curl -k https://localhost/api/redes/guimabus/veiculos                               # 401: sem chave
curl -k -H "X-API-Key: dev-key-simmap" https://localhost/api/redes/guimabus/veiculos  # 200: último estado de cada veículo
```

### 5. Usar

- **No mapa**: filtrar por município e por linha (as paragens também passam a ser só as da linha); ao clicar numa paragem, as próximas chegadas com a hora prevista e a planeada. O endereço da página guarda a vista e os filtros: copiar o link partilha a mesma vista.

- **Gerir cenários** (consola): criar, duplicar um pré-definido, editar os parâmetros (veículos, atraso, velocidade, linhas suspensas, atraso extra por linha) e apagar. Um cenário novo fica inativo até ser ativado.
- **Registo e histórico** (consola): o registo mostra o início e o fim de cada simulação, as trocas de fonte e os erros (pipeline parado, feed externo em falha); o histórico de um intervalo ou de uma simulação descarrega-se em CSV ou JSON.
- **Mudar de cenário**: na consola, ou `./scripts/cenario.sh hora-de-ponta` (60 veículos), `perturbacao-linha`, `carga-rnf13` (300 veículos) e `normal`. Aplica-se no ciclo seguinte, sem reiniciar nada. Os veículos que saem de circulação desaparecem do mapa até 60 s depois (margem para um feed real que falhe uma atualização).
- **Trocar a fonte de dados** para um feed GTFS-Realtime externo: na consola, ou `./scripts/fonte.sh real` e `./scripts/fonte.sh simulado`. Por omissão aponta para o feed de laboratório (`docker compose --profile testes up -d feed-teste`); para um operador real, definir `SIMMAP_FONTE_REAL_URL` no `.env`.
- **Importar a rede GTFS para o PostGIS**: `./scripts/importar_rede.sh guimabus`.
- **Gerir chaves de API**: `./scripts/chaves.sh criar <consumidor>`, `listar`, `revogar <início do hash>`.
- **Preparar a demonstração**: `./scripts/preparar_demo.sh` (guião em [docs/DEMO.md](docs/DEMO.md)).

### 6. Parar

```bash
docker compose stop        # para tudo e mantém os dados (volta com docker compose up -d)
docker compose down        # remove os contentores; os dados ficam no volume
docker compose down -v     # remove também a base de dados (recomeçar do zero)
```

### Problemas comuns

| Sintoma | O que fazer |
|---|---|
| `port is already allocated` | Outra aplicação usa a porta (p. ex. um PostgreSQL local na 5432). Pará-la, ou mudar a porta do lado esquerdo em `docker-compose.yml` |
| O mapa abre mas não há veículos | Esperar 1–2 min; na consola confirmar a fonte **Simulada**; `docker compose logs pipeline --tail 30` |
| O pipeline reinicia em ciclo | Falta memória ao Docker: subir para 6 GB e `docker compose up -d` |
| Mac com Apple Silicon | A imagem `postgis/postgis` corre em emulação: o primeiro arranque é mais lento, mas funciona |
| Erros na base de dados depois de atualizar o código | O volume é de uma versão anterior: `docker compose down -v && docker compose up -d --build` |
| `failed to fetch oauth token ... auth.docker.io ... 504` no `--build` | Falha temporária do Docker Hub. Se o código do pipeline e da API não mudou, arrancar sem compilar (`docker compose up -d`); senão, esperar uns minutos (https://www.dockerstatus.com) ou `docker pull maven:3.9-eclipse-temurin-21` e repetir |
| `git pull` recusa por ficheiros em `docs/evidencias` | São resultados de testes locais que já estão no repositório: movê-los para fora da pasta e repetir |

## Gestão e chaves

A API REST pede o cabeçalho `X-API-Key` (em desenvolvimento: `dev-key-simmap`). Sem chave, ou com uma chave errada ou revogada, responde 401. As chaves ficam na tabela `chave_api`, só com o hash (M05, DC11):

```bash
./scripts/chaves.sh criar app-demo      # mostra a chave nova uma única vez
./scripts/chaves.sh listar              # início do hash, estado e consumidor
./scripts/chaves.sh revogar 3f9a1c2b    # pelo início do hash; deixa de valer em até 30 s
```

A chave de desenvolvimento é inserida no arranque da API (`API_KEYS_INICIAIS` no `.env`; vazio em produção).

O cenário ativo e a fonte de dados de cada rede mudam-se pela API, com uma chave de administrador (em desenvolvimento: `dev-admin-simmap`; criar outra com `./scripts/chaves.sh criar consola --admin`); uma chave de consumidor recebe 403. O pipeline aplica a mudança no ciclo seguinte.

```bash
./scripts/fonte.sh                      # fonte ativa, estado do circuito e alerta
./scripts/fonte.sh real                 # passa a usar o feed externo (SIMMAP_FONTE_REAL_URL)
./scripts/fonte.sh simulado
curl -X PUT -H "X-API-Key: dev-admin-simmap" -H "Content-Type: application/json" \
     -d '{"nome": "hora-de-ponta"}' http://localhost:8000/admin/redes/guimabus/cenario
```

| Serviço interno | Endereço |
|---|---|
| Saúde do pipeline | http://localhost:8081/actuator/health |
| API sem gateway | http://localhost:8000 |
| App sem gateway | http://localhost:8080 |

## HTTPS (ponto de entrada único, DC08)

O `docker compose up` arranca também um gateway [Caddy](https://caddyserver.com) que é o ponto de entrada com TLS:

| O quê | Onde |
|---|---|
| App de demonstração e consola | https://localhost e https://localhost/consola |
| API REST, gestão e feed GTFS-RT | https://localhost/api/…, https://localhost/admin/…, https://localhost/gtfs-rt/… |
| Documentação da API | https://localhost/docs |

`http://localhost` redireciona para HTTPS (308). O certificado vem de uma autoridade local do próprio Caddy, por isso o browser avisa até se confiar nela. Para confiar (uma vez por máquina; no macOS):

```bash
docker compose cp gateway:/data/caddy/pki/authorities/local/root.crt simmap-ca.crt
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain simmap-ca.crt
```

No Windows: abrir `simmap-ca.crt` → *Instalar certificado* → *Autoridades de Certificação de Raiz Fidedignas*. Verificar tudo (redirecionamento, certificado, rotas, chaves): `./scripts/testar_gateway.sh`.

As portas 8080 e 8000 continuam abertas para desenvolvimento e para o guião da demo; em produção só o gateway seria publicado, com um domínio real e certificado Let's Encrypt (o Caddy trata disso sem mudar as rotas).

## Cenários

O motor aplica o cenário ativo da rede no ciclo seguinte, sem reiniciar nada.

```bash
./scripts/cenario.sh                    # lista os cenários e mostra o ativo
./scripts/cenario.sh hora-de-ponta      # 60 veículos, trânsito lento, ~4 min de atraso
./scripts/cenario.sh perturbacao-linha  # linha 003 cortada, linha 004 com +10 min
./scripts/cenario.sh carga-rnf13        # 300 veículos (teste RNF13)
./scripts/cenario.sh normal
```

Os cenários estão na tabela `cenario` (parâmetros em [docs/contratos.md](docs/contratos.md)). Os de exemplo são criados na primeira vez que a base de dados arranca; se já tinhas o volume de uma versão anterior, recria-o com `docker compose down -v`.

## Teste de carga do pipeline (RNF09, RNF13, RNF14)

Com o sistema a correr (`docker compose up -d`):

```bash
./scripts/teste_carga_pipeline.sh 5     # ensaio de 5 min
./scripts/teste_carga_pipeline.sh       # medição de 30 min para o relatório
./scripts/teste_carga_pipeline.sh 120   # 2 h seguidas (RNF09: no máximo 1 ciclo seguido em falta)
```

Ativa o cenário `carga-rnf13` (300 veículos), mede o tempo desde o início de cada ciclo em `posicoes.brutas` até o feed GTFS-RT ter o ciclo completo e repõe o cenário anterior. Resultados (`resumo.md`, `ciclos.csv`, `latencia.png`) em `docs/evidencias/<data>-carga-pipeline/`.

## Teste de carga da API (RNF15)

Com o sistema a correr, 50 consumidores simultâneos ([Locust](https://locust.io)) leem em ciclo o feed GTFS-RT e a API REST (veículos, previsões de uma paragem ao acaso, indicadores), com 0,5–1,5 s entre pedidos. Alvo: p95 < 1 s.

```bash
./scripts/teste_carga_api.sh 2     # ensaio de 2 min
./scripts/teste_carga_api.sh       # medição de 10 min para o relatório
```

Ativa o cenário `carga-rnf13` (300 veículos, as respostas maiores) e no fim repõe o anterior. Resultados (`resumo.md`, `pedidos.csv`, `latencia.png`) em `docs/evidencias/<data>-carga-api/`.

## Validação do feed GTFS-RT (P5)

Com o sistema a correr, valida VehiclePositions e TripUpdates com o [MobilityData GTFS-Realtime Validator](https://github.com/MobilityData/gtfs-realtime-validator) contra o GTFS da rede:

```bash
./scripts/validar_gtfs_rt.sh        # 8 amostras de cada feed, 15 s entre elas (~2 min)
```

A primeira vez compila o validador (alguns minutos). Resultados (`resumo.md`, `resumo.json`, `validador.log`) em `docs/evidencias/<data>-validacao-gtfs-rt/`; as regras que não se corrigem têm a justificação em `tests/gtfs-rt/resumo.py`. Sem Docker na máquina: no GitHub, Actions → **Validação GTFS-RT** → *Run workflow*, e o resumo aparece na própria execução (também corre em cada PR que mexa na API, no pipeline ou no GTFS).

## Importar uma rede GTFS (DC10, RF01, RF02, RNF16)

O importador carrega a rede de `data/gtfs/<rede>/` (ou `data/gtfs/<rede>.zip`) para as tabelas do PostGIS (`paragem`, `linha`, `forma`, `viagem`, `passagem`), em segundo plano, num pipeline de filtros: ler → validar → transformar → carregar. A validação (RF02) para a importação se houver erros (ficheiros ou colunas em falta, ids repetidos ou inexistentes, paragens sem coordenadas, horas mal formadas) e regista avisos (viagens sem horário, linhas sem traçado, ...). A carga substitui os dados da rede numa só transação. O pipeline de tempo real continua a ler os ficheiros GTFS.

```bash
./scripts/importar_rede.sh guimabus     # importa já e mostra o relatório (fases, erros, avisos, contagens)
./scripts/teste_importacao.sh           # RNF16: 3 importações + 1 de uma rede sintética 10x maior
```

Pela API (chave de administrador): `POST /admin/redes/<rede>/importacoes` devolve `202 {"id": ...}`; `GET /admin/importacoes/<id>` devolve o estado (`em_curso`, `concluida`, `invalida`, `falhou`), o tempo de cada fase, os erros e avisos e as contagens. Resultados do teste em `docs/evidencias/<data>-importacao/`.

## Teste de recuperação após falha (RNF10)

```bash
./scripts/teste_recuperacao.sh
```

Interrompe à força o contentor do pipeline (`docker compose kill`), volta a arrancá-lo 2 s depois, cinco vezes, e mede o tempo até o Redis receber o primeiro ciclo novo. Guarda os offsets de cada grupo de consumidores antes e depois. Alvo: menos de 30 s, sem intervenção.

## Teste de mensagens inválidas (M12)

```bash
./scripts/teste_mensagens_invalidas.sh
```

Publica em `posicoes.brutas` um JSON malformado, uma posição fora da rede e uma posição com o instante antigo, e confirma que as três chegam a `posicoes.rejeitadas` no formato `Rejeicao` v1 (original, motivo, componente, instante), sem parar o pipeline.

## Réplicas e rastreio de uma mensagem

O calculador de previsões corre em **3 réplicas** (serviço `calculador`) no mesmo grupo de consumidores; o Kafka dá uma partição de `posicoes.normalizadas` a cada uma (a chave das mensagens é `rede/veículo`).

```bash
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server kafka:9092 --describe --group calculador
docker compose up -d --scale calculador=1      # menos ou mais réplicas, sem mudar código
./scripts/seguir_mensagem.sh                   # segue a última posição criada, da fonte ao Redis, pelo idMensagem
```

## Testes automáticos

```bash
cd pipeline && mvn test                                   # filtros (Camel com endpoints mock) e serviços; precisa de Java 21 e Maven
cd api && pip install -r requirements-dev.txt && python -m pytest
```

Sem Java nem Maven na máquina: `docker run --rm -v "$PWD/pipeline":/src -v "$PWD/data":/data -w /src maven:3.9-eclipse-temurin-21 mvn -q test`. Correm também no GitHub em cada PR (Actions → CI).

## Verificação de acessibilidade (RNF08)

```bash
pip install playwright && python -m playwright install chromium     # uma vez
npm install --prefix tests/acessibilidade axe-core@4                 # uma vez
python tests/acessibilidade/verificar_wcag.py --guardar
```

Corre o [axe-core](https://github.com/dequelabs/axe-core) (regras WCAG 2.1 A e AA) na consola, no editor de cenários e no mapa. Resultados em `docs/evidencias/<data>-acessibilidade/`.

## Teste da troca de fonte (RNF17, RF30)

Com o sistema a correr (`docker compose up -d`):

```bash
./scripts/teste_troca_fonte.sh
```

Liga um feed GTFS-Realtime de laboratório (serviço `feed-teste`, com o veículo `LAB1`), troca a fonte para real e de volta pela API de gestão, desliga e religa o feed a meio (circuito aberto e alerta, e depois fechado) e confirma que o pipeline e a API não foram reiniciados. Resultados em `docs/evidencias/20-troca-fonte-<data>/`. Para usar o feed de um operador, definir `SIMMAP_FONTE_REAL_URL` no `.env`.

## Demonstração

`./scripts/preparar_demo.sh` arranca tudo (incluindo o Kafka UI e o feed de laboratório), repõe a fonte simulada e o cenário normal e mostra os separadores a abrir. Guião, plano B e perguntas prováveis em [docs/DEMO.md](docs/DEMO.md).

## Como os dados passam

```
GTFS (data/gtfs)                                     ┌─► publicador ─► Redis ─► API: feed GTFS-RT, REST ─► app
     │                                               │
motor de simulação ─► posicoes.brutas ─► gestor de fontes ─► posicoes.normalizadas ─► calculador ×3 ─► estado.enriquecido
(feed externo, M10) ─┘                        │                                                      │
                                              └─► posicoes.rejeitadas (M12)                          └─► gravador ─► PostGIS
                                         (qualquer filtro, em erro) ─┘
```

Os tópicos, o formato `EstadoVeiculo` e as chaves Redis estão em [docs/contratos.md](docs/contratos.md).

## Estrutura

| Pasta | Conteúdo | Tecnologia |
|---|---|---|
| `pipeline/` | Filtros: motor de simulação, conector do feed externo, gestor de fontes, calculador, publicador, gravador, indicadores | Java 21, Spring Boot 3.3, Apache Camel 4.8 |
| `api/` | Feed GTFS-RT, API REST com chaves, gestão e importador GTFS → PostGIS | Python 3.12, FastAPI |
| `frontend/` | App de demonstração com mapa e consola de gestão | React 18, Leaflet |
| `infra/postgres/` | Esquema da base de dados | PostgreSQL 16 + PostGIS |
| `data/gtfs/guimabus/` | Rede de exemplo (Guimabus, Guimarães) | GTFS |
| `docs/` | Contratos, tarefas, evidências dos testes | |
| `infra/gateway/` | Ponto de entrada HTTPS | Caddy 2.8 |
| `tests/` | Ferramentas dos testes de carga, recuperação, troca de fonte, importação e validação | Python, Locust |
| `scripts/` | Operação (cenário, fonte, chaves, importação, demo) e testes | bash |

## Desenvolver uma parte sem Docker

```bash
docker compose up kafka kafka-init redis postgres        # infraestrutura
cd pipeline && mvn spring-boot:run                       # Kafka em localhost:29092
cd api && pip install -r requirements-dev.txt && uvicorn app.main:app --reload && python -m pytest
cd frontend && npm install && npm run dev                # http://localhost:5173
```

## Resultados dos testes

Todos os testes correm a partir do repositório; os resultados completos estão em `docs/evidencias/` e no capítulo *Testes e Resultados* do relatório.

| Requisito | Teste | Resultado |
|---|---|---|
| RNF13, RNF14 | `teste_carga_pipeline.sh` (30 min e 2 h, 300 veículos) | 300 veículos a cada 15 s; feed atualizado em 0,23–0,26 s (p95), limite 2 s |
| RNF09 | `teste_carga_pipeline.sh 120` | 477 ciclos em 2 h, nenhum em falta |
| RNF10 | `teste_recuperacao.sh` (5 quedas do pipeline) | retoma em 25,6 s em média (máx. 26,9 s), limite 30 s |
| RNF15 | `teste_carga_api.sh` (50 consumidores, 10 min) | p95 de 25 ms, 0 erros, limite 1 s |
| RNF16 | `teste_importacao.sh` | Guimabus importada em 1,1 s; rede 10× maior em 10,9 s, limite 2 min |
| RNF17, RF30, M10 | `teste_troca_fonte.sh` | troca de fonte sem reiniciar o pipeline nem a API; circuito abre e fecha |
| M12 | `teste_mensagens_invalidas.sh` | 3/3 mensagens inválidas desviadas para `posicoes.rejeitadas` |
| RNF01 | `testar_gateway.sh` | HTTPS com TLS 1.3, HTTP redirecionado, chaves e papéis através do gateway |
| P5 | `validar_gtfs_rt.sh` | feed validado com o validador da MobilityData: 0 erros |
| RNF08 | `tests/acessibilidade/verificar_wcag.py` | 0 violações automáticas WCAG 2.1 AA na consola e no mapa; contraste revisto à mão |

A CI (GitHub Actions) compila e testa o pipeline, a API (com PostGIS), o frontend, o gateway e as ferramentas de análise em cada pull request.

## Documentação

- Relatório do Momento 3 (entregue no e-learning): arquitetura, decisões DC01–DC12, vistas, protótipo e testes.
- [docs/contratos.md](docs/contratos.md): tópicos Kafka, `EstadoVeiculo`, chaves Redis, endpoints e tabelas.
- [docs/arquitetura/](docs/arquitetura/): diagramas de instalação, de organização do código e da visão do processo (PlantUML).
- [docs/DEMO.md](docs/DEMO.md): guião da demonstração.
- Tarefas e responsáveis: [docs/TAREFAS.md](docs/TAREFAS.md) e o board do GitHub. Regras de trabalho: [CONTRIBUTING.md](CONTRIBUTING.md).
