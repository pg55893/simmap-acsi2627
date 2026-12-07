# Teste da troca de fonte de dados (guimabus, 07/12/2026 15:27)

Troca da fonte simulada para o feed GTFS-Realtime externo (feed de laboratório com o veículo LAB1) e regresso,
só pelos endpoints de gestão (`PUT /admin/redes/guimabus/fonte`, os mesmos que a consola usa), com o feed externo
desligado e religado a meio.

| # | Passo | Esperado | Resultado | Hora |
|---|---|---|---|---|
| 1 | Fonte simulada com veículos do motor no feed | veículos com origem 'simulado' | ✔ 0,0 s | 15:25:09 |
| 2 | Troca para a fonte real: LAB1 aparece no feed | LAB1 com origem 'real' no feed | ✔ 12,1 s | 15:25:21 |
| 3 | Os veículos simulados saem do feed | 0 veículos simulados (deixam de ser publicados) | ✔ 60,6 s | 15:26:22 |
| 4 | Feed externo em baixo: circuito aberto e alerta | circuito OPEN e alerta para o administrador | ✔ 27,2 s | 15:26:51 |
| 5 | Feed de volta: circuito fechado e alerta removido | circuito CLOSED, sem alerta | ✔ 45,4 s | 15:27:36 |
| 6 | Regresso à fonte simulada: veículos do motor de volta | veículos com origem 'simulado' | ✔ 15,1 s | 15:27:51 |

| Verificação | Resultado |
|---|---|
| Pipeline (publicador) e API não foram reiniciados | sim (arranque: pipeline 2026-12-07T15:24:56, api 2026-12-07T15:08:26) |
| Feed GTFS-RT válido em todas as 59 leituras | sim |

- **RF30** (fonte de tempo real configurável por rede): cumpre
- **RNF17** (fonte separada do publicador): cumpre
- **DC02** (formato comum): o campo `origem` passa de `simulado` para `real` e volta, sem mudar o resto do pipeline
- **M10 / DC07** (circuit breaker e alerta): cumpre

Ficheiros: `cronologia.csv` (estado a cada ~3 s), `feed-simulado.txt` e `feed-real.txt` (feed em texto).
