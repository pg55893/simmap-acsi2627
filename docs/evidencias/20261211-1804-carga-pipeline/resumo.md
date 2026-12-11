# Teste de carga do pipeline (guimabus, 120 min)

| Indicador | Medido | Alvo |
|---|---|---|
| Ciclos medidos | 477 | |
| Veículos por ciclo (mínimo / média) | 300 / 300 | ≥ 300 |
| Intervalo médio entre ciclos | 15 s | 15 s |
| Ciclos em falta (maior sequência) | 0 (0) | 0 |
| Ciclos nunca completos no feed | 0 | 0 |
| Latência até ao feed: p50 / p95 / máx. | 0,19 s / 0,234 s / 0,345 s | p95 ≤ 2 s |
| Ciclos com o feed dentro do limite | 100 % | |
| Leituras do feed falhadas | 0 | |

- **RNF13** (300 veículos a cada 15 s): cumpre
- **RNF14** (feed atualizado ≤ 2 s após cada ciclo): cumpre

Latência = desde o primeiro registo do ciclo em `posicoes.brutas` até o feed GTFS-RT mostrar todos os veículos desse ciclo (leitura do feed a cada 100 ms).
