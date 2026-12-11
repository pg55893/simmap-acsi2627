# SimMAP · protótipo (Momento 3)

Simulador de dados de mobilidade em tempo real para o Minho Access Point (cliente: Pentágono Urbano).
ACSI 2026/27, MEGSI, Universidade do Minho · grupo TP2-6: Carolina, Guilherme, João Reis, João Soares, Marcelo.

O protótipo segue a arquitetura do relatório: **Pipes and Filters**, com **Apache Kafka** nos pipes e **Apache Camel** nos filtros (uma rota por filtro), o último estado em **Redis**, o histórico em **PostgreSQL + PostGIS** e a saída em **GTFS-Realtime** e numa API REST com chaves (DC01–DC12).

## Arrancar (um comando, RNF19)

Precisa de Docker Desktop.

```bash
cp .env.example .env          # opcional
docker compose up --build
```

| O quê | Onde |
|---|---|
| App de demonstração (mapa) | http://localhost:8080 |
| Consola de gestão (cenário e fonte) | http://localhost:8080/consola (chave `dev-admin-simmap`) |
| API (documentação interativa) | http://localhost:8000/docs |
| Feed GTFS-RT, VehiclePositions | http://localhost:8000/gtfs-rt/guimabus/vehicle-positions (`?debug=true` para ler) |
| Feed GTFS-RT, TripUpdates | http://localhost:8000/gtfs-rt/guimabus/trip-updates |
| Saúde do pipeline | http://localhost:8081/actuator/health |
| Kafka UI (opcional) | `docker compose --profile ferramentas up` → http://localhost:8090 |

A API REST pede o cabeçalho `X-API-Key` (em desenvolvimento: `dev-key-simmap`). Sem chave, ou com uma chave errada ou revogada, responde 401. As chaves ficam na tabela `chave_api`, só com o hash (M05, DC11):

```bash
./scripts/chaves.sh criar app-demo      # mostra a chave nova uma única vez
./scripts/chaves.sh listar              # início do hash, estado e consumidor
./scripts/chaves.sh revogar 3f9a1c2b    # pelo início do hash; deixa de valer em até 30 s
```

A chave de desenvolvimento é inserida no arranque da API (`API_KEYS_INICIAIS` no `.env`; vazio em produção).

**Gestão (#17).** O cenário ativo e a fonte de dados de cada rede mudam-se pela API, com uma chave de administrador (em desenvolvimento: `dev-admin-simmap`; criar outra com `./scripts/chaves.sh criar consola --admin`). O pipeline aplica a mudança no ciclo seguinte.

```bash
./scripts/fonte.sh                      # fonte ativa, estado do circuito e alerta
./scripts/fonte.sh real                 # passa a usar o feed externo (SIMMAP_FONTE_REAL_URL)
./scripts/fonte.sh simulado
curl -X PUT -H "X-API-Key: dev-admin-simmap" -H "Content-Type: application/json" \
     -d '{"nome": "hora-de-ponta"}' http://localhost:8000/admin/redes/guimabus/cenario
```

Num Mac com Apple Silicon, a imagem `postgis/postgis` corre em emulação (mais lenta, mas funciona).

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

## Teste de carga do pipeline (RNF13, RNF14)

Com o sistema a correr (`docker compose up -d`):

```bash
./scripts/teste_carga_pipeline.sh 5     # ensaio de 5 min
./scripts/teste_carga_pipeline.sh       # medição de 30 min para o relatório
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
motor de simulação ─► posicoes.brutas ─► gestor de fontes ─► posicoes.normalizadas ─► calculador ─► estado.enriquecido
(feed externo, M10) ─┘                        │                                                      │
                                              └─► posicoes.rejeitadas (M12)                          └─► gravador ─► PostGIS
```

Os tópicos, o formato `EstadoVeiculo` e as chaves Redis estão em [docs/contratos.md](docs/contratos.md).

## Estrutura

| Pasta | Conteúdo | Tecnologia |
|---|---|---|
| `pipeline/` | Filtros: motor de simulação, gestor de fontes, calculador, publicador, gravador | Java 21, Spring Boot 3.3, Apache Camel 4.8 |
| `api/` | Feed GTFS-RT e API REST com chaves | Python 3.12, FastAPI |
| `frontend/` | App de demonstração com mapa | React 18, Leaflet |
| `infra/` | Esquema da base de dados | PostgreSQL 16 + PostGIS |
| `data/gtfs/guimabus/` | Rede de exemplo (Guimabus, Guimarães) | GTFS |
| `docs/` | Contratos, tarefas, evidências dos testes | |
| `scripts/` | Criação do repositório/board no GitHub e scripts de teste | bash |

## Desenvolver uma parte sem Docker

```bash
docker compose up kafka kafka-init redis postgres        # infraestrutura
cd pipeline && mvn spring-boot:run                       # Kafka em localhost:29092
cd api && pip install -r requirements-dev.txt && uvicorn app.main:app --reload && python -m pytest
cd frontend && npm install && npm run dev                # http://localhost:5173
```

## Estado

| Parte | Estado |
|---|---|
| API (feed GTFS-RT, REST, chaves) | testes a passar (`pytest`); chaves em PostgreSQL com hash (#8) |
| Frontend | compila (`npm run build`) |
| Lógica do pipeline (GTFS, motor, calculador, validador) | compilada e testada com os dados da Guimabus |
| Rotas Camel, Redis, JDBC | compilam na CI; falta ver a correr com Kafka (issue #2) |
| Cenários (motor) | feito: `scripts/cenario.sh` (#6) |
| Indicadores de pontualidade (pipeline, API, app) | feito (#21) |
| Paragens e próximas chegadas na app | feito (#10) |
| Endpoints de gestão: cenário e fonte por rede | feito (#17) |
| Consola de gestão | feito (#19) |
| Indicação permanente da origem dos dados no mapa (RF24) | feito |
| Teste de carga RNF13/RNF14 | ferramenta pronta, falta correr 30 min (#15) |
| Validação GTFS-RT (validador oficial) | ferramenta e workflow prontos (#9) |
| Teste de carga da API (RNF15) | ferramenta pronta (#16) |
| Importador GTFS → PostGIS (RF01, RF02, RNF16) | feito (#7); teste `scripts/teste_importacao.sh` (#14) |

Tarefas e responsáveis: [docs/TAREFAS.md](docs/TAREFAS.md) e o board do GitHub. Regras de trabalho: [CONTRIBUTING.md](CONTRIBUTING.md).
