# Teste de elasticidade do calculador (guião M3 §7)

Data: 2026-12-14 21:04. Rajada de 20000 posições em `posicoes.normalizadas` (cópias de posições reais, idMensagem novo, chave rede/veículo, 3 partições).

| Réplicas | Drenagem (s) | Débito (msg/s) | Capacidade (veículos por ciclo de 15 s) | Mensagens por réplica | 5x RNF13 (100 msg/s) |
|---|---|---|---|---|---|
| 1 | 47.79 | 418.5 | 6277 | 20090 | cumpre |
| 3 | 32.81 | 609.6 | 9143 | 7430 / 6712 / 5948 | cumpre |

Ganho de 1 para 3 réplicas: x1.46.

O tempo de drenagem conta desde o início da publicação da rajada até o grupo `calculador` ter lag 0 em todas as partições; inclui o arranque da ferramenta de publicação (coluna publicacao_s em resultados.json).

