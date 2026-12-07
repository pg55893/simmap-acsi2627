# Teste de carga da API (guimabus, 10 min)

50 consumidores simultâneos (Locust), cada um com 0,5–1,5 s entre pedidos; cenário `carga-rnf13` (feed com 300 veículos). Início: 2026-12-07 18:34 (UTC).

| Indicador | Medido | Alvo |
|---|---|---|
| Pedidos (por segundo) | 29615 (49,4/s) | |
| Tempo de resposta p50 / p95 / p99 | 8 ms / 25 ms / 38 ms | p95 < 1 s |
| Tempo máximo | 109 ms | |
| Pedidos com erro | 0 (0,00 %) | ≤ 1 % |

- **RNF15** (50 consumidores, p95 < 1 s): cumpre
- Pedido mais lento (p95): REST veiculos, 32 ms

| Pedido | Pedidos | Erros | p50 | p95 | p99 | Máx. |
|---|---|---|---|---|---|---|
| GTFS-RT trip-updates | 7434 | 0 | 9 ms | 26 ms | 38 ms | 106 ms |
| GTFS-RT vehicle-positions | 7455 | 0 | 8 ms | 25 ms | 38 ms | 94 ms |
| REST indicadores | 2467 | 0 | 2 ms | 14 ms | 23 ms | 75 ms |
| REST previsoes | 7374 | 0 | 1 ms | 15 ms | 27 ms | 92 ms |
| REST veiculos | 4885 | 0 | 14 ms | 32 ms | 46 ms | 109 ms |
| Aggregated | 29615 | 0 | 8 ms | 25 ms | 38 ms | 109 ms |

Os percentis são os do Locust, sobre todos os pedidos do teste (incluindo o arranque dos consumidores).
