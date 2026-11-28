#!/usr/bin/env bash
# Cria no GitHub o repositório do SimMAP, as labels, os sprints (milestones), as issues do M3
# e um board GitHub Projects com todas as issues. Compatível com o bash 3.2 do macOS.
#
# Pré-requisitos (uma vez):
#   brew install gh
#   gh auth login
#   gh auth refresh -s project
#
# Uso, a partir da pasta do repositório:
#   ./scripts/setup_github.sh --dry-run     # mostra o que vai fazer, sem alterar nada
#   ./scripts/setup_github.sh               # cria tudo
#
# Variáveis opcionais: OWNER (conta ou organização; por omissão a tua conta),
#                      REPO_NAME (simmap-acsi2627), ASSIGNEE (@me), VISIBILITY (private | public), PROJECT_TITLE.
set -euo pipefail

REPO_NAME="${REPO_NAME:-simmap-acsi2627}"
ASSIGNEE="${ASSIGNEE:-@me}"   # todas as issues ficam atribuídas a quem corre o script
VISIBILITY="${VISIBILITY:-private}"
PROJECT_TITLE="${PROJECT_TITLE:-SimMAP · M3}"
DRY_RUN=0
FORCE_ISSUES=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --force-issues) FORCE_ISSUES=1 ;;
    *) echo "Opção desconhecida: $arg"; exit 1 ;;
  esac
done

cd "$(dirname "$0")/.."

say()  { printf '\n\033[1m== %s\033[0m\n' "$*"; }
run()  { if [ "$DRY_RUN" = 1 ]; then printf '+ %s\n' "$*"; else "$@"; fi; }

command -v gh  >/dev/null || { echo "Falta o gh: brew install gh"; exit 1; }
command -v git >/dev/null || { echo "Falta o git"; exit 1; }

if [ "$DRY_RUN" = 1 ]; then
  OWNER="${OWNER:-a-tua-conta}"
else
  gh auth status >/dev/null 2>&1 || { echo "Corre primeiro: gh auth login"; exit 1; }
  OWNER="${OWNER:-$(gh api user --jq .login)}"
  if ! gh project list --owner "$OWNER" --limit 1 >/dev/null 2>&1; then
    echo "Falta a permissão para Projects. Corre: gh auth refresh -s project"; exit 1
  fi
fi
R="$OWNER/$REPO_NAME"
echo "Repositório: $R ($VISIBILITY)   Board: $PROJECT_TITLE"

# ---------------------------------------------------------------- 1. repositório
say "1/5 Repositório"
if [ "$DRY_RUN" = 0 ] && gh repo view "$R" >/dev/null 2>&1; then
  echo "Já existe: $R (não é recriado)"
else
  if [ ! -d .git ]; then
    run git init -b main
  fi
  if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
    run git add -A
    run git commit -q -m "Estrutura inicial do protótipo SimMAP (M3)" \
      -m "Monorepo: pipeline (Camel+Kafka), api (FastAPI), frontend (React+Leaflet), docker-compose, GTFS Guimabus." \
      -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01C1xa3upBXgXcoC6iHTjJu6"
  fi
  run gh repo create "$R" "--$VISIBILITY" --source . --remote origin --push \
    --description "SimMAP: simulador de dados de mobilidade em tempo real (ACSI, MEGSI UMinho, TP2-6)"
fi

# ---------------------------------------------------------------- 2. labels
say "2/5 Labels"

run gh label create area:pipeline --repo "$R" --color 1F4E79 --description 'Rotas Camel e tópicos Kafka' --force
run gh label create area:api --repo "$R" --color 2E86C1 --description 'FastAPI: feed GTFS-RT e API REST' --force
run gh label create area:frontend --repo "$R" --color 48C9B0 --description 'App de demonstração e consola de gestão' --force
run gh label create area:infra --repo "$R" --color 7D3C98 --description 'Docker Compose, Kafka, Redis, PostGIS' --force
run gh label create area:dados --repo "$R" --color B9770E --description 'GTFS, importador, base de dados' --force
run gh label create area:testes --repo "$R" --color C0392B --description 'Testes de RNF e mecanismos' --force
run gh label create area:relatorio --repo "$R" --color 5D6D7E --description 'Relatório e apresentação do M3' --force
run gh label create tipo:funcionalidade --repo "$R" --color A2D9CE --description '' --force
run gh label create tipo:teste --repo "$R" --color F5B7B1 --description '' --force
run gh label create tipo:documentacao --repo "$R" --color D5D8DC --description '' --force
run gh label create prioridade:alta --repo "$R" --color E74C3C --description '' --force
run gh label create prioridade:media --repo "$R" --color F39C12 --description '' --force
run gh label create prioridade:baixa --repo "$R" --color 95A5A6 --description '' --force
run gh label create pessoa:soares --repo "$R" --color EAF2FA --description 'João Soares' --force
run gh label create pessoa:reis --repo "$R" --color EAF2FA --description 'João Reis' --force
run gh label create pessoa:guilherme --repo "$R" --color EAF2FA --description Guilherme --force
run gh label create pessoa:marcelo --repo "$R" --color EAF2FA --description Marcelo --force
run gh label create pessoa:carolina --repo "$R" --color EAF2FA --description Carolina --force
echo "labels prontas"

# ---------------------------------------------------------------- 3. sprints (milestones)
say "3/5 Sprints"
EXISTENTES=""
if [ "$DRY_RUN" = 0 ]; then
  EXISTENTES="$(gh api "repos/$R/milestones?state=all&per_page=100" --jq '.[].title')"
fi
criar_sprint() {
  if printf '%s\n' "$EXISTENTES" | grep -Fxq "$1"; then
    echo "já existe: $1"
  else
    run gh api -X POST "repos/$R/milestones" -f title="$1" -f due_on="$2T23:59:59Z" -f description="$3" --silent
    echo "criado: $1"
  fi
}
criar_sprint 'Sprint 0 · Arranque' 2026-12-01 'Repositório a correr em todas as máquinas e CI verde.'
criar_sprint 'Sprint 1 · Pipeline ponta a ponta' 2026-12-07 'Dados GTFS → simulação → filtros → feed e mapa, com cenários e chaves.'
criar_sprint 'Sprint 2 · Resiliência e testes RNF' 2026-12-12 'Feed externo, recuperação e os testes da matriz de RNF com medições.'
criar_sprint 'Sprint 3 · Entrega' 2026-12-15 'Relatório M3 atualizado, demo ensaiada e versão v1.0 marcada.'

# ---------------------------------------------------------------- 4. board (GitHub Projects)
say "4/5 Board"
PROJ=""
if [ "$DRY_RUN" = 0 ]; then
  PROJ="$(gh project list --owner "$OWNER" --format json --limit 100 \
    --jq ".projects[] | select(.title == \"$PROJECT_TITLE\") | .number" | head -1)"
fi
if [ -n "$PROJ" ]; then
  echo "Board já existe: #$PROJ"
elif [ "$DRY_RUN" = 1 ]; then
  PROJ=1; echo "+ gh project create --owner $OWNER --title \"$PROJECT_TITLE\""
else
  PROJ="$(gh project create --owner "$OWNER" --title "$PROJECT_TITLE" --format json --jq .number)"
  echo "Board criado: #$PROJ"
fi
run gh project link "$PROJ" --owner "$OWNER" --repo "$R" >/dev/null 2>&1 || true

# ---------------------------------------------------------------- 5. issues
say "5/5 Issues"
JA=0
if [ "$DRY_RUN" = 0 ]; then
  JA="$(gh issue list --repo "$R" --state all --limit 1 --json number --jq length)"
fi
if [ "$JA" != "0" ] && [ "$FORCE_ISSUES" = 0 ]; then
  echo "O repositório já tem issues: não crio de novo (usa --force-issues para criar mesmo assim)."
else
  CORPO="$(mktemp)"
  trap 'rm -f "$CORPO"' EXIT
  nova_issue() {  # titulo labels sprint  (corpo em $CORPO)
    if [ "$DRY_RUN" = 1 ]; then
      printf '+ issue: %s  [%s]  (%s)\n' "$1" "$2" "$3"
      return
    fi
    url="$(gh issue create --repo "$R" --title "$1" --label "$2" --milestone "$3" --assignee "$ASSIGNEE" --body-file "$CORPO")"
    gh project item-add "$PROJ" --owner "$OWNER" --url "$url" >/dev/null
    echo "$url  $1"
  }

  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Soares

## Objetivo

Garantir que o protótipo arranca com um único comando em todos os portáteis do grupo (RNF19) antes de se começar a desenvolver.

## Critérios de aceitação

- [ ] Arranca na máquina do João Soares
- [ ] Arranca na máquina do João Reis
- [ ] Arranca na máquina do Guilherme
- [ ] Arranca na máquina do Marcelo
- [ ] Arranca na máquina da Carolina
- [ ] Os logs do `pipeline` mostram "ciclo de simulação publicado" a cada 15 s
- [ ] http://localhost:8080 mostra veículos no mapa de Guimarães
- [ ] Problemas (ex.: Mac com Apple Silicon e a imagem PostGIS) ficam anotados no README

## Referências no relatório

RNF19, DC09
EOF_CORPO
  nova_issue 'Validar `docker compose up --build` nas máquinas de todos' area:infra,tipo:funcionalidade,prioridade:alta,pessoa:soares 'Sprint 0 · Arranque'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Guilherme

## Objetivo

O código Java do pipeline foi escrito sem acesso ao Maven Central, por isso só a lógica pura (GTFS, motor, calculador, validador) foi compilada e testada. As rotas Camel e os repositórios Redis/JDBC ainda não foram compilados.

## Critérios de aceitação

- [ ] O job `pipeline` da CI (`mvn -B verify`) passa
- [ ] Erros de compilação ou de versões (Spring Boot 3.3 / Camel 4.8) corrigidos
- [ ] Com o compose a correr, os 4 tópicos recebem mensagens (ver com `docker compose --profile ferramentas up` → http://localhost:8090)

## Referências no relatório

DC09, Software Design > Conceção Detalhada
EOF_CORPO
  nova_issue 'Primeira compilação do pipeline na CI e correção de erros' area:pipeline,tipo:funcionalidade,prioridade:alta,pessoa:guilherme 'Sprint 0 · Arranque'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Carolina

## Objetivo

Definir no relatório as secções que descrevem o protótipo e quem escreve cada uma, alinhadas com estas issues.

## Critérios de aceitação

- [ ] Secções criadas no relatório: Protótipo (arquitetura implementada), Tecnologias, Testes e resultados, Limitações
- [ ] Cada secção tem um responsável (o mesmo das issues `area:relatorio`)
- [ ] Ligação ao repositório e a este board no relatório

## Referências no relatório

Relatório M3
EOF_CORPO
  nova_issue 'Estrutura do capítulo do protótipo no relatório M3 e divisão da escrita' area:relatorio,tipo:documentacao,prioridade:alta,pessoa:carolina 'Sprint 0 · Arranque'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Guilherme

## Objetivo

Completar o filtro `gestor-fontes`: validar e normalizar mensagens de qualquer fonte; as inválidas vão para `posicoes.rejeitadas` com o motivo (M12).

## Critérios de aceitação

- [ ] Regras: campos obrigatórios, coordenadas dentro da área da rede, instante na janela aceite, veículo/viagem existentes na rede
- [ ] Normalização: arredondar coordenadas, preencher `linha` a partir da `viagem` quando falta
- [ ] Teste de rota Camel (camel-test-spring-junit5) para uma mensagem válida e uma inválida
- [ ] `docs/contratos.md` atualizado se o formato mudar

## Referências no relatório

DC02, M12, RNF17
EOF_CORPO
  nova_issue 'Gestor de fontes: regras de validação e normalização completas' area:pipeline,tipo:funcionalidade,prioridade:alta,pessoa:guilherme 'Sprint 1 · Pipeline ponta a ponta'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Marcelo

## Objetivo

A versão inicial escolhe a paragem mais próxima, o que falha em linhas circulares. Usar o progresso ao longo da forma (shape) e o atraso atual para prever as chegadas.

## Critérios de aceitação

- [ ] Previsões sempre para paragens à frente do veículo, também em linhas circulares
- [ ] O atraso propaga-se às paragens seguintes (com regra simples documentada)
- [ ] Testes unitários com uma viagem real da Guimabus

## Referências no relatório

P3 Simulação, RF de previsões, TripUpdates
EOF_CORPO
  nova_issue 'Calculador: previsões com progresso na forma e atraso' area:pipeline,tipo:funcionalidade,prioridade:alta,pessoa:marcelo 'Sprint 1 · Pipeline ponta a ponta'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Soares

## Objetivo

Ligar o motor de simulação aos cenários (P2): o cenário ativo de cada rede define número de veículos, atraso médio e perturbações (ex.: linha cortada).

## Critérios de aceitação

- [ ] Tabela `cenario` usada pelo motor (parâmetros em JSONB)
- [ ] Mudar o cenário ativo tem efeito no ciclo seguinte, sem reiniciar o pipeline
- [ ] Pelo menos 3 cenários de exemplo: normal, hora de ponta, perturbação numa linha

## Referências no relatório

P2 Cenários, RF de cenários
EOF_CORPO
  nova_issue 'Motor: aplicar cenários (atrasos, perturbações, nº de veículos)' area:pipeline,tipo:funcionalidade,prioridade:alta,pessoa:soares 'Sprint 1 · Pipeline ponta a ponta'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Guilherme

## Objetivo

Importar uma rede GTFS (zip ou pasta) para as tabelas de dados de base como trabalho em segundo plano (pipeline batch, DC10). O pipeline passa a ler a rede da base de dados.

## Critérios de aceitação

- [ ] Endpoint ou comando que inicia a importação e devolve um id de tarefa
- [ ] Validação do GTFS (ficheiros obrigatórios, referências) com relatório de erros
- [ ] Guimabus importada em menos de 2 min (medido, ver issue do RNF16)

## Referências no relatório

DC10, RNF16, P1 Dados de base
EOF_CORPO
  nova_issue 'Importador GTFS → PostGIS em segundo plano' area:dados,tipo:funcionalidade,prioridade:media,pessoa:guilherme 'Sprint 1 · Pipeline ponta a ponta'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Reis

## Objetivo

Passar a validação de chaves da API para a tabela `chave_api`, guardando só o hash (DC11).

## Critérios de aceitação

- [ ] Chave validada por SHA-256 contra `chave_api` (com cache curta)
- [ ] Comando/endpoint de administração para criar e revogar chaves
- [ ] Testes: chave válida 200, inválida 401, revogada 401

## Referências no relatório

M05, DC11, P7
EOF_CORPO
  nova_issue 'Chaves de API em PostgreSQL (hash) em vez de variável de ambiente' area:api,tipo:funcionalidade,prioridade:alta,pessoa:reis 'Sprint 1 · Pipeline ponta a ponta'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Reis

## Objetivo

Confirmar que VehiclePositions e TripUpdates cumprem a especificação, com o MobilityData GTFS-Realtime Validator.

## Critérios de aceitação

- [ ] Validador a correr contra o feed local (Docker)
- [ ] Erros corrigidos ou justificados
- [ ] Captura do resultado guardada em `docs/evidencias/`

## Referências no relatório

Saídas GTFS-RT, P5
EOF_CORPO
  nova_issue 'Validar o feed GTFS-RT com o validador oficial' area:api,tipo:teste,prioridade:media,pessoa:reis 'Sprint 1 · Pipeline ponta a ponta'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Carolina

## Objetivo

Mostrar as paragens no mapa; ao clicar numa paragem, mostrar as próximas chegadas (`/api/paragens/{id}/previsoes`).

## Critérios de aceitação

- [ ] Paragens da rede no mapa (camada ligável/desligável)
- [ ] Popup com as próximas chegadas, atualizado a cada 15 s
- [ ] Cor do veículo por atraso com legenda

## Referências no relatório

P4 Demonstração
EOF_CORPO
  nova_issue 'App de demonstração: paragens e próximas chegadas' area:frontend,tipo:funcionalidade,prioridade:alta,pessoa:carolina 'Sprint 1 · Pipeline ponta a ponta'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Marcelo

## Objetivo

Rota `conector-feed-externo` que lê um feed GTFS-RT real, converte para EstadoVeiculo (origem `real`) e publica em `posicoes.brutas`, protegida por circuit breaker (M10, DC07). Ponto de partida:

```java
from("timer:fonte-real?period={{simmap.fonte-real.periodo-ms}}")
    .routeId("conector-feed-externo")
    .autoStartup("{{simmap.fonte-real.ativa}}")
    .circuitBreaker()
        .resilience4jConfiguration().failureRateThreshold(50).waitDurationInOpenState(30000).end()
        .to("{{simmap.fonte-real.url}}")
        .process(conversorGtfsRt)
    .onFallback()
        .log(LoggingLevel.WARN, "Fonte real indisponível: circuito aberto")
    .end();
```

## Critérios de aceitação

- [ ] Fonte real ativável por rede (RF30) sem mexer no publicador
- [ ] Com o feed em baixo o circuito abre, há alerta para o administrador e o resto do pipeline continua
- [ ] Teste: desligar o feed real e mostrar o circuito a abrir e a fechar (guardar evidência)

## Referências no relatório

M10, DC07, RF30, RNF17
EOF_CORPO
  nova_issue 'Conector do feed GTFS-RT externo com circuit breaker' area:pipeline,tipo:funcionalidade,prioridade:alta,pessoa:marcelo 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Marcelo

## Objetivo

Mostrar que o pipeline retoma a partir dos offsets confirmados (DC06) em menos de 30 s e que não se perde mais de 1 ciclo seguido.

## Critérios de aceitação

- [ ] Script `scripts/teste_recuperacao.sh`: `docker compose kill pipeline`, espera, `start`, mede o tempo até ao próximo ciclo publicado
- [ ] Resultado < 30 s em 5 repetições (tabela com os tempos)
- [ ] Explicação de como os offsets e o checkpoint evitam perder mensagens

## Referências no relatório

DC06, M09, RNF10, RNF09
EOF_CORPO
  nova_issue 'Recuperação após falha: matar um worker e medir (RNF10, RNF09)' area:pipeline,tipo:teste,prioridade:alta,pessoa:marcelo 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Guilherme

## Objetivo

Teste do mecanismo M12: mensagens mal formadas não param o pipeline.

## Critérios de aceitação

- [ ] Script que publica JSON inválido, posição fora da rede e instante antigo em `posicoes.brutas`
- [ ] As 3 aparecem em `posicoes.rejeitadas` com o motivo; o mapa continua a atualizar
- [ ] Evidência (captura do Kafka UI) em `docs/evidencias/`

## Referências no relatório

M12
EOF_CORPO
  nova_issue 'Injetar mensagens inválidas e confirmar o desvio para `posicoes.rejeitadas`' area:testes,tipo:teste,prioridade:media,pessoa:guilherme 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Guilherme

## Objetivo

Medir o tempo de importação da rede Guimabus (e de uma rede maior, se houver) com o importador.

## Critérios de aceitação

- [ ] 3 medições com o tempo total e por fase
- [ ] Resultado < 2 min ou explicação e plano

## Referências no relatório

RNF16, DC10
EOF_CORPO
  nova_issue 'Importar uma rede e medir o tempo (RNF16)' area:testes,tipo:teste,prioridade:media,pessoa:guilherme 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Soares

## Objetivo

Subir `SIMMAP_VEICULOS` até 300 e medir o atraso entre o fim do ciclo e o feed atualizado.

## Critérios de aceitação

- [ ] Medição do intervalo entre `instante` do ciclo e a atualização de `ciclo:{rede}` no Redis
- [ ] Durante 30 min: p95 ≤ 2 s, nenhum ciclo perdido
- [ ] Gráfico e tabela para o relatório em `docs/evidencias/`

## Referências no relatório

RNF13, RNF14, DC04
EOF_CORPO
  nova_issue 'Teste de carga do pipeline: 300 veículos a cada 15 s e feed ≤ 2 s (RNF13, RNF14)' area:testes,tipo:teste,prioridade:alta,pessoa:soares 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Reis

## Objetivo

Teste com Locust (ou k6) a 50 consumidores simultâneos sobre a API e o feed.

## Critérios de aceitação

- [ ] Cenário de carga em `tests/carga/` reproduzível com um comando
- [ ] Relatório com p50/p95/p99 e taxa de erros
- [ ] p95 < 1 s ou análise do gargalo

## Referências no relatório

RNF15, DC03
EOF_CORPO
  nova_issue 'Teste de carga da API: 50 consumidores, p95 < 1 s (RNF15)' area:testes,tipo:teste,prioridade:alta,pessoa:reis 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Reis

## Objetivo

Funções de gestão em REST por camadas (DC05), usadas pela consola: listar/ativar cenários e escolher a fonte (simulada/real) de cada rede.

## Critérios de aceitação

- [ ] `GET/PUT /admin/redes/{rede}/cenario` e `GET/PUT /admin/redes/{rede}/fonte`
- [ ] Protegidos por chave de administrador
- [ ] Testes para cada endpoint

## Referências no relatório

DC05, DC08, RF30
EOF_CORPO
  nova_issue 'Endpoints de gestão: cenário ativo e fonte por rede (REST síncrono)' area:api,tipo:funcionalidade,prioridade:media,pessoa:reis 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Reis

## Objetivo

Um único ponto de entrada com TLS (DC08, M06) à frente da API e do frontend, por exemplo Caddy ou nginx com certificado local.

## Critérios de aceitação

- [ ] https://localhost serve o frontend, `/api` e `/gtfs-rt`
- [ ] HTTP redireciona para HTTPS
- [ ] Explicado no README

## Referências no relatório

DC08, M06
EOF_CORPO
  nova_issue 'HTTPS no ponto de entrada (gateway)' area:infra,tipo:funcionalidade,prioridade:baixa,pessoa:reis 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Carolina

## Objetivo

Página simples para o administrador escolher o cenário ativo e a fonte de dados de cada rede, usando os endpoints de gestão.

## Critérios de aceitação

- [ ] Página /consola com seleção de cenário e fonte
- [ ] Mostra o estado do circuito do feed real (aberto/fechado)
- [ ] Pede a chave de administrador

## Referências no relatório

P2, P6, P7, RF30
EOF_CORPO
  nova_issue 'Consola de gestão mínima: cenário e fonte por rede' area:frontend,tipo:funcionalidade,prioridade:media,pessoa:carolina 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Carolina

## Objetivo

Demonstrar que trocar de simulado para real (e voltar) não exige alterar nem reiniciar o publicador nem a API.

## Critérios de aceitação

- [ ] Passos e resultado documentados com capturas
- [ ] O feed continua válido nas duas fontes (campo `origem` muda)

## Referências no relatório

RNF17, RF30, DC02
EOF_CORPO
  nova_issue 'Trocar a fonte sem mudar o publicador (RNF17, RF30)' area:testes,tipo:teste,prioridade:media,pessoa:carolina 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Soares

## Objetivo

Filtro que consome `estado.enriquecido` e calcula indicadores por linha e por janela de 5 min (percentagem de veículos a horas, atraso médio), servidos pela API e mostrados na app.

## Critérios de aceitação

- [ ] Rota Camel própria com grupo de consumidores próprio
- [ ] Endpoint `/api/redes/{rede}/indicadores`
- [ ] Valores visíveis na app de demonstração

## Referências no relatório

P4, calculador de indicadores
EOF_CORPO
  nova_issue 'Calculador de indicadores (pontualidade por linha)' area:pipeline,tipo:funcionalidade,prioridade:baixa,pessoa:soares 'Sprint 2 · Resiliência e testes RNF'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Reis

## Objetivo

Tabela final com RNF/mecanismo, alvo, valor medido, evidência e conclusão, a partir das issues `area:testes`.

## Critérios de aceitação

- [ ] Todos os testes da matriz com resultado
- [ ] Desvios explicados
- [ ] Decisões DC01–DC12 com a indicação de como ficaram no protótipo

## Referências no relatório

Matriz de RNF, DC01–DC12, M01–M14
EOF_CORPO
  nova_issue 'Relatório: resultados dos testes de RNF e mecanismos' area:relatorio,tipo:documentacao,prioridade:alta,pessoa:reis 'Sprint 3 · Entrega'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Carolina

## Objetivo

Atualizar a secção de rastreabilidade com os componentes reais (rotas, endpoints) e os testes.

## Critérios de aceitação

- [ ] Tabela RF/RNF → componente do protótipo → issue/teste
- [ ] Requisitos não implementados assinalados com justificação

## Referências no relatório

Rastreabilidade
EOF_CORPO
  nova_issue 'Relatório: rastreabilidade requisito → componente → teste' area:relatorio,tipo:documentacao,prioridade:alta,pessoa:carolina 'Sprint 3 · Entrega'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Soares

## Objetivo

Atualizar as visões física e de desenvolvimento com os contentores do docker-compose e a estrutura do repositório.

## Critérios de aceitação

- [ ] Diagrama de deployment com os 6 serviços e as portas
- [ ] Diagrama de componentes/pacotes do código
- [ ] Instruções de instalação (RNF19)

## Referências no relatório

Visão Física, Visão do Desenvolvimento
EOF_CORPO
  nova_issue 'Relatório: visão física e de desenvolvimento com o deployment real' area:relatorio,tipo:documentacao,prioridade:media,pessoa:soares 'Sprint 3 · Entrega'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Marcelo

## Objetivo

Atualizar os diagramas de sequência/atividade com os nomes reais das rotas, tópicos e grupos de consumidores.

## Critérios de aceitação

- [ ] Sequência do ciclo de simulação até ao feed
- [ ] Sequência da falha do feed externo (circuit breaker)

## Referências no relatório

Visão do Processo
EOF_CORPO
  nova_issue 'Relatório: visão do processo com as rotas Camel e os tópicos' area:relatorio,tipo:documentacao,prioridade:media,pessoa:marcelo 'Sprint 3 · Entrega'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Guilherme

## Objetivo

Na secção Padrão, ligar cada filtro, pipe, fonte e destino ao código (classe/rota/tópico).

## Critérios de aceitação

- [ ] Tabela elemento P&F → artefacto no repositório
- [ ] As 6 propriedades do P&F com evidência no protótipo

## Referências no relatório

Padrão > Pipes and Filters
EOF_CORPO
  nova_issue 'Relatório: padrão Pipes and Filters no código' area:relatorio,tipo:documentacao,prioridade:media,pessoa:guilherme 'Sprint 3 · Entrega'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** Carolina

## Objetivo

Preparar a apresentação e a demonstração ao vivo; gravar um vídeo da demo como plano B.

## Critérios de aceitação

- [ ] Guião da demo: arranque, mapa, cenário, falha do feed, matar worker
- [ ] Vídeo de 3–5 min gravado
- [ ] Ensaio com todos

## Referências no relatório

Entrega M3 (16–17 dez)
EOF_CORPO
  nova_issue 'Apresentação e demo do M3 (com plano B em vídeo)' area:relatorio,tipo:documentacao,prioridade:alta,pessoa:carolina 'Sprint 3 · Entrega'
  cat > "$CORPO" <<'EOF_CORPO'
**Responsável proposto:** João Soares

## Objetivo

Fechar o repositório para entrega.

## Critérios de aceitação

- [ ] README com instalação, arquitetura e ligação ao relatório
- [ ] CI verde em `main`
- [ ] Tag `v1.0` e zip do código anexado à entrega

## Referências no relatório

Entrega M3
EOF_CORPO
  nova_issue 'Versão v1.0: README final, tag e entrega' area:infra,tipo:documentacao,prioridade:alta,pessoa:soares 'Sprint 3 · Entrega'
fi

say "Feito"
echo "Repositório: https://github.com/$R"
echo "Board:       https://github.com/users/$OWNER/projects/$PROJ  (numa organização: https://github.com/orgs/$OWNER/projects/$PROJ)"
echo
echo "Passos manuais no board (a API não cria vistas):"
echo "  1. Mudar o layout para Board (coluna = Status: Todo / In Progress / Done)."
echo "  2. Mostrar os campos Milestone, Labels e Assignees; filtrar por label:pessoa:... para cada um."
echo "  3. Workflows do board: ativar 'Item closed → Done' e 'Pull request merged → Done'."
echo
echo "A seguir: editar os nomes de utilizador em scripts/atribuir.sh e correr"
echo "  ./scripts/atribuir.sh convidar    # convida os colegas"
echo "  ./scripts/atribuir.sh atribuir    # depois de aceitarem, atribui as issues"

