Execução no GitHub Actions (executor partilhado ubuntu-latest), workflow *Pipeline integrado*, commit 5222c6c,
14/12/2026 21:04 UTC: `./scripts/teste_elasticidade.sh --mensagens 20000`. Texto copiado do registo da execução
(https://github.com/pg55893/simmap-acsi2627/actions/runs/49391016412). Todos os contentores (Kafka, pipeline,
3 réplicas do calculador, API, Redis, PostgreSQL) partilham os CPU do executor, por isso o ganho com
as réplicas é limitado pela máquina e não pelo desenho. A medição para o relatório repete-se num portátil.
