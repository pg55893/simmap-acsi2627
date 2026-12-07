from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time

from google.transit import gtfs_realtime_pb2


class FeedTeste(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/vehicle-positions":
            self.send_error(404)
            return

        agora = int(time.time())
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.header.gtfs_realtime_version = "2.0"
        feed.header.timestamp = agora

        entidade = feed.entity.add()
        entidade.id = "lab-1"
        entidade.vehicle.vehicle.id = "LAB1"
        entidade.vehicle.trip.trip_id = "GUI56-1"
        entidade.vehicle.position.latitude = 41.4418
        entidade.vehicle.position.longitude = -8.2944
        entidade.vehicle.timestamp = agora

        dados = feed.SerializeToString()
        self.send_response(200)
        self.send_header("Content-Type", "application/x-protobuf")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)


print("Feed de teste na porta 8765. Ctrl+C para o desligar.", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8765), FeedTeste).serve_forever()