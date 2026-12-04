"""Valida os feeds GTFS-RT da API com o MobilityData GTFS-Realtime Validator (issue #9, P5).

Corre dentro da rede do docker compose (ver scripts/validar_gtfs_rt.sh):
  1. espera que o feed tenha veículos;
  2. guarda N amostras de VehiclePositions e TripUpdates (e uma mensagem combinada com os dois, para as
     regras que cruzam os feeds), com a data no nome do ficheiro, que o validador usa como "agora";
  3. corre o validador em modo batch contra o GTFS estático da rede;
  4. grava em /saida/<data>-validacao-gtfs-rt/: resumo.md, resumo.json, validador.log e uma amostra de cada
     feed em texto.
Termina com código 1 se houver erros sem justificação (ver resumo.JUSTIFICACOES).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests
from google.protobuf import text_format
from google.transit import gtfs_realtime_pb2 as rt

import resumo

FEEDS = {"vehicle_positions": "VehiclePositions", "trip_updates": "TripUpdates"}
COMMIT = os.getenv("VALIDADOR_COMMIT", "7041fa3fcaf674bf730e17325c179d329cdff6f2")


def argumentos():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--api", default="http://api:8000")
    a.add_argument("--rede", default="guimabus")
    a.add_argument("--amostras", type=int, default=8)
    a.add_argument("--intervalo-s", type=float, default=15)
    a.add_argument("--espera-max-s", type=float, default=300, help="tempo máximo à espera de veículos no feed")
    a.add_argument("--gtfs", default="/gtfs", help="pasta com as redes GTFS (uma subpasta por rede)")
    a.add_argument("--jar", default="/validador/validador.jar")
    a.add_argument("--saida", default="/saida")
    return a.parse_args()


def ler_feed(api: str, rede: str, feed: str) -> tuple[bytes, rt.FeedMessage]:
    res = requests.get(f"{api}/gtfs-rt/{rede}/{feed.replace('_', '-')}", timeout=10)
    res.raise_for_status()
    msg = rt.FeedMessage()
    msg.ParseFromString(res.content)
    return res.content, msg


def esperar_veiculos(args) -> None:
    limite = time.monotonic() + args.espera_max_s
    while True:
        try:
            if len(ler_feed(args.api, args.rede, "vehicle_positions")[1].entity) > 0:
                return
        except requests.RequestException:
            pass
        if time.monotonic() > limite:
            sys.exit(f"O feed não teve veículos em {args.espera_max_s:g} s: o pipeline está a correr?")
        print("À espera de veículos no feed...", flush=True)
        time.sleep(5)


def combinar(vp: rt.FeedMessage, tu: rt.FeedMessage) -> rt.FeedMessage:
    msg = rt.FeedMessage()
    msg.header.CopyFrom(vp.header)
    msg.header.timestamp = max(vp.header.timestamp, tu.header.timestamp)
    msg.entity.extend(vp.entity)
    msg.entity.extend(tu.entity)
    return msg


def amostrar(args, pastas: dict[str, Path]) -> dict:
    veiculos = []
    for i in range(args.amostras):
        inicio = time.monotonic()
        bruto_vp, vp = ler_feed(args.api, args.rede, "vehicle_positions")
        bruto_tu, tu = ler_feed(args.api, args.rede, "trip_updates")
        # Nome com a data no fim (formato que o validador lê com -sort name): é o "agora" da validação.
        agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
        (pastas["vehicle_positions"] / f"VehiclePositions-{agora}.pb").write_bytes(bruto_vp)
        (pastas["trip_updates"] / f"TripUpdates-{agora}.pb").write_bytes(bruto_tu)
        (pastas["combinado"] / f"Combinado-{agora}.pb").write_bytes(combinar(vp, tu).SerializeToString())
        veiculos.append(len(vp.entity))
        print(f"Amostra {i + 1}/{args.amostras}: {len(vp.entity)} veículos, {len(tu.entity)} TripUpdates", flush=True)
        if i == 0:
            amostra_texto = {"vehicle_positions": vp, "trip_updates": tu}
        if i < args.amostras - 1:
            time.sleep(max(0.0, args.intervalo_s - (time.monotonic() - inicio)))
    return {"veiculos": veiculos, "texto": amostra_texto}


def zip_gtfs(pasta: Path, destino: Path) -> Path:
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(pasta.glob("*.txt")):
            z.write(f, f.name)
    return destino


def validar(jar: str, gtfs_zip: Path, pasta: Path, log) -> None:
    cmd = ["java", "-Xmx2g", "-jar", jar, "-gtfs", str(gtfs_zip), "-gtfsRealtimePath", str(pasta), "-sort", "name"]
    log.write(f"\n$ {' '.join(cmd)}\n")
    log.flush()
    r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        sys.exit(f"O validador terminou com código {r.returncode} em {pasta.name} (ver validador.log)")
    em_falta = [p.name for p in pasta.glob("*.pb") if not Path(f"{p}.results.json").exists()]
    if em_falta:
        sys.exit(f"O validador não produziu resultados para {em_falta} (ver validador.log)")


def main():
    args = argumentos()
    gtfs = Path(args.gtfs) / args.rede
    if not (gtfs / "stop_times.txt").exists():
        sys.exit(f"Não encontro o GTFS da rede em {gtfs}")
    inicio = datetime.now(timezone.utc)
    saida = Path(args.saida) / f"{inicio.strftime('%Y%m%d-%H%M')}-validacao-gtfs-rt"
    saida.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pastas = {nome: tmp / nome for nome in [*FEEDS, "combinado"]}
        for p in pastas.values():
            p.mkdir()

        esperar_veiculos(args)
        recolha = amostrar(args, pastas)
        gtfs_zip = zip_gtfs(gtfs, tmp / f"{args.rede}.zip")

        with open(saida / "validador.log", "w", encoding="utf-8") as log:
            for nome, pasta in pastas.items():
                print(f"A validar {nome}...", flush=True)
                validar(args.jar, gtfs_zip, pasta, log)

        linhas = resumo.agregar({nome: resumo.recolher(p) for nome, p in pastas.items()})

    meta = {
        "rede": args.rede, "commit": COMMIT, "amostras": args.amostras, "intervalo_s": args.intervalo_s,
        "inicio": inicio.strftime("%Y-%m-%d %H:%M"),
        "veiculos_min": min(recolha["veiculos"]), "veiculos_max": max(recolha["veiculos"]),
    }
    v = resumo.veredicto(linhas)
    (saida / "resumo.json").write_text(
        json.dumps({"meta": meta, "veredicto": v, "regras": linhas}, ensure_ascii=False, indent=2), encoding="utf-8")
    (saida / "resumo.md").write_text(resumo.markdown(linhas, meta), encoding="utf-8")
    for nome, msg in recolha["texto"].items():
        (saida / f"amostra-{nome}.txt").write_text(text_format.MessageToString(msg), encoding="utf-8")

    print((saida / "resumo.md").read_text(encoding="utf-8"))
    print(f"Resultados em docs/evidencias/{saida.name}/")
    sys.exit(1 if v["erros_por_justificar"] else 0)


if __name__ == "__main__":
    main()
