"""Conversão do último estado para GTFS-Realtime (protobuf): VehiclePositions e TripUpdates.

Regras do MobilityData GTFS-Realtime Validator tidas em conta (issue #9, docs/evidencias/*-validacao-gtfs-rt):
- E012: o timestamp do cabeçalho nunca é anterior ao de nenhuma entidade. O pipeline escreve os veículos
  do ciclo novo antes de atualizar `ciclo:{rede}`; quem lê a meio disso veria entidades "do futuro".
- E022: as chegadas de paragens seguidas são estritamente crescentes. No horário da Guimabus ~20 % das
  paragens seguidas têm a mesma hora (resolução ao minuto); a seguinte passa a ter +1 s.
- W009: `schedule_relationship` preenchido (SCHEDULED: as viagens simuladas são as do GTFS).
"""
from typing import Any

from google.transit import gtfs_realtime_pb2 as rt

AGENDADA = rt.TripDescriptor.SCHEDULED
PARAGEM_AGENDADA = rt.TripUpdate.StopTimeUpdate.SCHEDULED


def _cabecalho(feed: rt.FeedMessage, instante: int, estados: list[dict[str, Any]]) -> None:
    feed.header.gtfs_realtime_version = "2.0"
    feed.header.incrementality = rt.FeedHeader.FULL_DATASET
    feed.header.timestamp = max([instante, *(e["instante"] for e in estados)])


def _viagem(descritor: rt.TripDescriptor, e: dict[str, Any]) -> None:
    descritor.trip_id = e["viagem"]
    if e.get("linha"):
        descritor.route_id = e["linha"]
    descritor.schedule_relationship = AGENDADA


def vehicle_positions(estados: list[dict[str, Any]], instante: int) -> rt.FeedMessage:
    feed = rt.FeedMessage()
    _cabecalho(feed, instante, estados)
    for e in estados:
        ent = feed.entity.add()
        ent.id = e["veiculo"]
        v = ent.vehicle
        v.vehicle.id = e["veiculo"]
        if e.get("viagem"):
            _viagem(v.trip, e)
        v.position.latitude = e["latitude"]
        v.position.longitude = e["longitude"]
        v.timestamp = e["instante"]
    return feed


def trip_updates(estados: list[dict[str, Any]], instante: int) -> rt.FeedMessage:
    feed = rt.FeedMessage()
    _cabecalho(feed, instante, estados)
    for e in estados:
        if not e.get("viagem") or not e.get("previsoes"):
            continue
        ent = feed.entity.add()
        ent.id = f"tu-{e['veiculo']}"
        tu = ent.trip_update
        _viagem(tu.trip, e)
        tu.vehicle.id = e["veiculo"]
        tu.timestamp = e["instante"]
        tu.delay = e.get("atraso", 0)
        anterior = None
        for p in sorted(e["previsoes"], key=lambda p: p["sequencia"]):
            chegada = p["chegadaPrevista"] if anterior is None else max(p["chegadaPrevista"], anterior + 1)
            stu = tu.stop_time_update.add()
            stu.stop_id = p["paragem"]
            stu.stop_sequence = p["sequencia"]
            stu.arrival.time = chegada
            stu.schedule_relationship = PARAGEM_AGENDADA
            anterior = chegada
    return feed
