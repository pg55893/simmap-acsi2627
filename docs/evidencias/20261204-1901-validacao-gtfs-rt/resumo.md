# Validação GTFS-Realtime (guimabus)

MobilityData GTFS-Realtime Validator (commit `7041fa3`), 8 amostras de cada feed com 15 s de intervalo, a 2026-12-04 19:01 (UTC). Veículos por amostra: 30–30.

| Resultado | Regras |
|---|---|
| Erros | 0 (0 por justificar) |
| Avisos | 1 (0 por justificar) |

| Regra | Gravidade | Feed | Amostras | Ocorrências | Título |
|---|---|---|---|---|---|
| W003 | WARNING | combinado | 1/8 | 6 | ID in one feed missing from the other |

**W003 (combinado)**: ID in one feed missing from the other
- vehicle_id V014 is in VehiclePositions but not in TripUpdates feed
- trip_id GUI1701-38 is in VehiclePositions but not in TripUpdates feed
- vehicle_id V004 is in VehiclePositions but not in TripUpdates feed
- *Justificação:* Um veículo no fim da viagem já não tem paragens à frente, por isso não tem TripUpdate (uma TripUpdate sem stop_time_update violaria a E041). O veículo continua no VehiclePositions.

Feeds: `vehicle_positions` e `trip_updates` validados em separado; `combinado` junta os dois numa só mensagem para as regras que cruzam os feeds (E047, W003).
Regras: https://github.com/MobilityData/gtfs-realtime-validator/blob/master/RULES.md
