# Tarefas do Momento 3

Fonte: issues do GitHub (criadas por `scripts/setup_github.sh`). Este ficheiro é a fotografia inicial; o estado vivo está no board.

## Sprints

| Sprint | Até | Objetivo |
|---|---|---|
| Sprint 0 · Arranque | 01/12 | Repositório a correr em todas as máquinas e CI verde. |
| Sprint 1 · Pipeline ponta a ponta | 07/12 | Dados GTFS → simulação → filtros → feed e mapa, com cenários e chaves. |
| Sprint 2 · Resiliência e testes RNF | 12/12 | Feed externo, recuperação e os testes da matriz de RNF com medições. |
| Sprint 3 · Entrega | 15/12 | Relatório M3 atualizado, demo ensaiada e versão v1.0 marcada. |

Entrega e apresentação: 16–17 de dezembro.

## Divisão por pessoa

### João Soares

Foco: Infraestrutura, motor de simulação e cenários, indicadores, visão física.

- **Sprint 0** · Validar `docker compose up --build` nas máquinas de todos (`infra`, prioridade alta; RNF19, DC09)
- **Sprint 1** · Motor: aplicar cenários (atrasos, perturbações, nº de veículos) (`pipeline`, prioridade alta; P2 Cenários, RF de cenários)
- **Sprint 2** · Teste de carga do pipeline: 300 veículos a cada 15 s e feed ≤ 2 s (RNF13, RNF14) (`testes`, prioridade alta; RNF13, RNF14, DC04)
- **Sprint 2** · Calculador de indicadores (pontualidade por linha) (`pipeline`, prioridade baixa; P4, calculador de indicadores)
- **Sprint 3** · Relatório: visão física e de desenvolvimento com o deployment real (`relatorio`, prioridade media; Visão Física, Visão do Desenvolvimento)
- **Sprint 3** · Versão v1.0: README final, tag e entrega (`infra`, prioridade alta; Entrega M3)

### João Reis

Foco: API, segurança (M05/M06), feed GTFS-RT, carga da API.

- **Sprint 1** · Chaves de API em PostgreSQL (hash) em vez de variável de ambiente (`api`, prioridade alta; M05, DC11, P7)
- **Sprint 1** · Validar o feed GTFS-RT com o validador oficial (`api`, prioridade media; Saídas GTFS-RT, P5)
- **Sprint 2** · Teste de carga da API: 50 consumidores, p95 < 1 s (RNF15) (`testes`, prioridade alta; RNF15, DC03)
- **Sprint 2** · Endpoints de gestão: cenário ativo e fonte por rede (REST síncrono) (`api`, prioridade media; DC05, DC08, RF30)
- **Sprint 2** · HTTPS no ponto de entrada (gateway) (`infra`, prioridade baixa; DC08, M06)
- **Sprint 3** · Relatório: resultados dos testes de RNF e mecanismos (`relatorio`, prioridade alta; Matriz de RNF, DC01–DC12, M01–M14)

### Guilherme

Foco: Gestor de fontes, importador GTFS, padrão Pipes and Filters.

- **Sprint 0** · Primeira compilação do pipeline na CI e correção de erros (`pipeline`, prioridade alta; DC09, Software Design > Conceção Detalhada)
- **Sprint 1** · Gestor de fontes: regras de validação e normalização completas (`pipeline`, prioridade alta; DC02, M12, RNF17)
- **Sprint 1** · Importador GTFS → PostGIS em segundo plano (`dados`, prioridade media; DC10, RNF16, P1 Dados de base)
- **Sprint 2** · Injetar mensagens inválidas e confirmar o desvio para `posicoes.rejeitadas` (`testes`, prioridade media; M12)
- **Sprint 2** · Importar uma rede e medir o tempo (RNF16) (`testes`, prioridade media; RNF16, DC10)
- **Sprint 3** · Relatório: padrão Pipes and Filters no código (`relatorio`, prioridade media; Padrão > Pipes and Filters)

### Marcelo

Foco: Calculador de previsões, feed externo e resiliência (DC06/DC07).

- **Sprint 1** · Calculador: previsões com progresso na forma e atraso (`pipeline`, prioridade alta; P3 Simulação, RF de previsões, TripUpdates)
- **Sprint 2** · Conector do feed GTFS-RT externo com circuit breaker (`pipeline`, prioridade alta; M10, DC07, RF30, RNF17)
- **Sprint 2** · Recuperação após falha: matar um worker e medir (RNF10, RNF09) (`pipeline`, prioridade alta; DC06, M09, RNF10, RNF09)
- **Sprint 3** · Relatório: visão do processo com as rotas Camel e os tópicos (`relatorio`, prioridade media; Visão do Processo)

### Carolina

Foco: App de demonstração e consola, rastreabilidade, apresentação.

- **Sprint 0** · Estrutura do capítulo do protótipo no relatório M3 e divisão da escrita (`relatorio`, prioridade alta; Relatório M3)
- **Sprint 1** · App de demonstração: paragens e próximas chegadas (`frontend`, prioridade alta; P4 Demonstração)
- **Sprint 2** · Consola de gestão mínima: cenário e fonte por rede (`frontend`, prioridade media; P2, P6, P7, RF30)
- **Sprint 2** · Trocar a fonte sem mudar o publicador (RNF17, RF30) (`testes`, prioridade media; RNF17, RF30, DC02)
- **Sprint 3** · Relatório: rastreabilidade requisito → componente → teste (`relatorio`, prioridade alta; Rastreabilidade)
- **Sprint 3** · Apresentação e demo do M3 (com plano B em vídeo) (`relatorio`, prioridade alta; Entrega M3 (16–17 dez))

## Todas as tarefas por sprint

### Sprint 0 · Arranque (até 01/12)

- Validar `docker compose up --build` nas máquinas de todos · João Soares
- Primeira compilação do pipeline na CI e correção de erros · Guilherme
- Estrutura do capítulo do protótipo no relatório M3 e divisão da escrita · Carolina

### Sprint 1 · Pipeline ponta a ponta (até 07/12)

- Gestor de fontes: regras de validação e normalização completas · Guilherme
- Calculador: previsões com progresso na forma e atraso · Marcelo
- Motor: aplicar cenários (atrasos, perturbações, nº de veículos) · João Soares
- Importador GTFS → PostGIS em segundo plano · Guilherme
- Chaves de API em PostgreSQL (hash) em vez de variável de ambiente · João Reis
- Validar o feed GTFS-RT com o validador oficial · João Reis
- App de demonstração: paragens e próximas chegadas · Carolina

### Sprint 2 · Resiliência e testes RNF (até 12/12)

- Conector do feed GTFS-RT externo com circuit breaker · Marcelo
- Recuperação após falha: matar um worker e medir (RNF10, RNF09) · Marcelo
- Injetar mensagens inválidas e confirmar o desvio para `posicoes.rejeitadas` · Guilherme
- Importar uma rede e medir o tempo (RNF16) · Guilherme
- Teste de carga do pipeline: 300 veículos a cada 15 s e feed ≤ 2 s (RNF13, RNF14) · João Soares
- Teste de carga da API: 50 consumidores, p95 < 1 s (RNF15) · João Reis
- Endpoints de gestão: cenário ativo e fonte por rede (REST síncrono) · João Reis
- HTTPS no ponto de entrada (gateway) · João Reis
- Consola de gestão mínima: cenário e fonte por rede · Carolina
- Trocar a fonte sem mudar o publicador (RNF17, RF30) · Carolina
- Calculador de indicadores (pontualidade por linha) · João Soares

### Sprint 3 · Entrega (até 15/12)

- Relatório: resultados dos testes de RNF e mecanismos · João Reis
- Relatório: rastreabilidade requisito → componente → teste · Carolina
- Relatório: visão física e de desenvolvimento com o deployment real · João Soares
- Relatório: visão do processo com as rotas Camel e os tópicos · Marcelo
- Relatório: padrão Pipes and Filters no código · Guilherme
- Apresentação e demo do M3 (com plano B em vídeo) · Carolina
- Versão v1.0: README final, tag e entrega · João Soares
