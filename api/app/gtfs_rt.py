"""Conversão do último estado para GTFS-Realtime (protobuf): VehiclePositions e TripUpdates."""
from typing import Any

from google.transit import gtfs_realtime_pb2 as rt


def _cabecalho(feed: rt.FeedMessage, instante: int) -> None:
    feed.header.gtfs_realtime_version = "2.0"
    feed.header.incrementality = rt.FeedHeader.FULL_DATASET
    feed.header.timestamp = instante


def vehicle_positions(estados: list[dict[str, Any]], instante: int) -> rt.FeedMessage:
    feed = rt.FeedMessage()
    _cabecalho(feed, instante)
    for e in estados:
        ent = feed.entity.add()
        ent.id = e["veiculo"]
        v = ent.vehicle
        v.vehicle.id = e["veiculo"]
        if e.get("viagem"):
            v.trip.trip_id = e["viagem"]
        if e.get("linha"):
            v.trip.route_id = e["linha"]
        v.position.latitude = e["latitude"]
        v.position.longitude = e["longitude"]
        v.timestamp = e["instante"]
    return feed


def trip_updates(estados: list[dict[str, Any]], instante: int) -> rt.FeedMessage:
    feed = rt.FeedMessage()
    _cabecalho(feed, instante)
    for e in estados:
        if not e.get("viagem") or not e.get("previsoes"):
            continue
        ent = feed.entity.add()
        ent.id = f"tu-{e['veiculo']}"
        tu = ent.trip_update
        tu.trip.trip_id = e["viagem"]
        if e.get("linha"):
            tu.trip.route_id = e["linha"]
        tu.vehicle.id = e["veiculo"]
        tu.timestamp = e["instante"]
        tu.delay = e.get("atraso", 0)
        for p in e["previsoes"]:
            stu = tu.stop_time_update.add()
            stu.stop_id = p["paragem"]
            stu.stop_sequence = p["sequencia"]
            stu.arrival.time = p["chegadaPrevista"]
    return feed
