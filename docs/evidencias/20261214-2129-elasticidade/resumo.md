# Teste de elasticidade do calculador (guião M3 §7)

Data: 2026-12-14 21:32. Rajada de 60000 posições em `posicoes.normalizadas` (cópias de posições reais, idMensagem novo, chave rede/veículo, 3 partições).

| Réplicas | Drenagem (s) | Débito (msg/s) | Capacidade (veículos por ciclo de 15 s) | Mensagens por réplica | 5x RNF13 (100 msg/s) |
|---|---|---|---|---|---|
| 1 | 62.86 | 954.5 | 14317 | 60120 | cumpre |
| 3 | 41.64 | 1440.9 | 21613 | 24412 / 24205 / 11473 | cumpre |

Ganho de 1 para 3 réplicas: x1.51.

O tempo de drenagem conta desde o início da publicação da rajada até o grupo `calculador` ter lag 0 em todas as partições; inclui o arranque da ferramenta de publicação (coluna publicacao_s em resultados.json).
