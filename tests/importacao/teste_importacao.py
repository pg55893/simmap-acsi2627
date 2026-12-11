"""Teste do RNF16 (issue #14): a importação e validação de uma rede termina em menos de 2 minutos.

Pede a importação pela API de gestão (POST /admin/redes/<rede>/importacoes), acompanha o estado até terminar e
regista o tempo total e o de cada fase (ler, validar, transformar, carregar). Por omissão:
  - 3 importações da Guimabus;
  - 1 importação de uma rede sintética 10 vezes maior (a Guimabus repetida com ids diferentes), para ver a margem.
    A rede sintética é um zip temporário em data/gtfs/ e os seus dados são apagados da base de dados no fim.

Corre no computador que tem o sistema (docker compose up -d); usa só a biblioteca padrão do Python.
  python3 tests/importacao/teste_importacao.py [--repeticoes 3] [--escala 10] [--guardar]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LIMITE_S = 120
FASES = ["ler", "validar", "transformar", "carregar"]
# Colunas com identificadores que a rede sintética tem de tornar únicos em cada cópia
IDS = {"stop_id", "parent_station", "route_id", "trip_id", "shape_id", "service_id", "agency_id", "block_id"}


def pedir(api: str, chave: str, metodo: str, caminho: str) -> dict:
    req = urllib.request.Request(api + caminho, method=metodo, headers={"X-API-Key": chave})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{metodo} {caminho}: {e.code} {e.read().decode(errors='replace')}") from None


def importar(api: str, chave: str, rede: str) -> dict:
    inicio = time.monotonic()
    id_ = pedir(api, chave, "POST", f"/admin/redes/{rede}/importacoes")["id"]
    while True:
        imp = pedir(api, chave, "GET", f"/admin/importacoes/{id_}")
        if imp["estado"] != "em_curso":
            imp["cliente_s"] = round(time.monotonic() - inicio, 3)
            return imp
        if time.monotonic() - inicio > 10 * LIMITE_S:
            raise SystemExit(f"A importação {id_} não terminou em {10 * LIMITE_S} s")
        time.sleep(0.2)


def rede_sintetica(origem: Path, destino: Path, escala: int) -> None:
    """Zip com `escala` cópias da rede, com os ids prefixados (X1_, X2_, ...)."""
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for ficheiro in sorted(origem.glob("*.txt")):
            with open(ficheiro, encoding="utf-8-sig", newline="") as f:
                linhas = list(csv.DictReader(f))
            if not linhas:
                continue
            saida = io.StringIO()
            w = csv.DictWriter(saida, fieldnames=list(linhas[0]), lineterminator="\n")
            w.writeheader()
            copias = 1 if ficheiro.name == "agency.txt" else escala
            for i in range(1, copias + 1):
                for linha in linhas:
                    w.writerow({k: (f"X{i}_{v}" if k in IDS and v and copias > 1 else v) for k, v in linha.items()})
            z.writestr(ficheiro.name, saida.getvalue())


def apagar_rede(rede: str) -> None:
    sql = ("BEGIN; " + " ".join(f"DELETE FROM {t} WHERE rede = '{rede}';"
                                for t in ("passagem", "viagem", "forma", "linha", "paragem"))
           + f" DELETE FROM rede WHERE id = '{rede}'; COMMIT;")
    subprocess.run(["docker", "compose", "exec", "-T", "postgres", "psql", "-U", "simmap", "-d", "simmap",
                    "-q", "-c", sql], cwd=RAIZ, check=False, capture_output=True)


def linha_csv(ensaio: str, rede: str, imp: dict) -> dict:
    fases = {f["fase"]: f["duracao_s"] for f in imp["fases"]}
    c = imp.get("contagens") or {}
    return {"ensaio": ensaio, "rede": rede, "id": imp["id"], "estado": imp["estado"],
            "total_s": imp["duracao_s"], "cliente_s": imp["cliente_s"], **{f"{f}_s": fases.get(f, "") for f in FASES},
            "paragens": c.get("paragem", ""), "linhas": c.get("linha", ""), "tracados": c.get("forma", ""),
            "viagens": c.get("viagem", ""), "horarios": c.get("passagem", ""),
            "erros": sum(e["quantidade"] for e in imp["erros"]), "avisos": sum(a["quantidade"] for a in imp["avisos"]),
            "cumpre": "sim" if imp["estado"] == "concluida" and imp["duracao_s"] < LIMITE_S else "não"}


def resumo(linhas: list[dict], inicio: datetime, escala: int) -> str:
    def fmt(v):
        return f"{v:.2f}".replace(".", ",") if isinstance(v, float) else str(v)
    tab = ["| Ensaio | Rede | Horários | Total (s) | " + " | ".join(f"{f} (s)" for f in FASES) + " | Erros | Avisos | < 2 min |",
           "|---|---|---|---|" + "---|" * len(FASES) + "---|---|---|"]
    for r in linhas:
        tab.append(f"| {r['ensaio']} | {r['rede']} | {r['horarios']} | {fmt(r['total_s'])} | "
                   + " | ".join(fmt(r[f'{f}_s']) for f in FASES) + f" | {r['erros']} | {r['avisos']} | {r['cumpre']} |")
    base = [r["total_s"] for r in linhas if not r["ensaio"].startswith("x")]
    todos_ok = all(r["cumpre"] == "sim" for r in linhas)
    texto = [
        "# Importação e validação de uma rede (RNF16)", "",
        f"`tests/importacao/teste_importacao.py`, início {inicio:%Y-%m-%d %H:%M} (UTC). Limite: {LIMITE_S} s por importação.",
        "Tempo total medido pela API (do pedido ao fim da carga); fases do pipeline do importador.", "",
        *tab, "",
        f"- Guimabus: {len(base)} importações, média {fmt(statistics.mean(base))} s, máximo {fmt(max(base))} s." if base else "",
    ]
    if escala:
        texto.append(f"- Rede sintética com {escala} vezes a Guimabus (ids repetidos com prefixo), "
                     "para ver a margem com uma rede maior; apagada da base de dados no fim.")
    texto += ["", f"**RNF16: {'cumpre' if todos_ok else 'não cumpre'}**", ""]
    return "\n".join(texto)


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--api", default="http://localhost:8000")
    a.add_argument("--chave", default="dev-admin-simmap")
    a.add_argument("--rede", default="guimabus")
    a.add_argument("--repeticoes", type=int, default=3)
    a.add_argument("--escala", type=int, default=10, help="0 para não testar a rede sintética")
    a.add_argument("--guardar", action="store_true", help="grava em docs/evidencias/<data>-importacao/")
    args = a.parse_args()

    inicio = datetime.now(timezone.utc)
    linhas, relatorios = [], {}
    for i in range(1, args.repeticoes + 1):
        imp = importar(args.api, args.chave, args.rede)
        linhas.append(linha_csv(str(i), args.rede, imp)); relatorios[f"{i}-{args.rede}"] = imp
        print(f"{i}: {imp['estado']} em {imp['duracao_s']} s", flush=True)

    if args.escala > 1:
        sintetica = f"{args.rede}-x{args.escala}"
        destino = RAIZ / "data" / "gtfs" / f"{sintetica}.zip"
        rede_sintetica(RAIZ / "data" / "gtfs" / args.rede, destino, args.escala)
        try:
            imp = importar(args.api, args.chave, sintetica)
        finally:
            destino.unlink(missing_ok=True)
            apagar_rede(sintetica)
        linhas.append(linha_csv(f"x{args.escala}", sintetica, imp)); relatorios[sintetica] = imp
        print(f"x{args.escala}: {imp['estado']} em {imp['duracao_s']} s", flush=True)

    texto = resumo(linhas, inicio, args.escala if args.escala > 1 else 0)
    print("\n" + texto)
    if args.guardar:
        pasta = RAIZ / "docs" / "evidencias" / f"{inicio:%Y%m%d-%H%M}-importacao"
        pasta.mkdir(parents=True, exist_ok=True)
        with open(pasta / "resultados.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(linhas[0]))
            w.writeheader(); w.writerows(linhas)
        (pasta / "resumo.md").write_text(texto, encoding="utf-8")
        (pasta / "relatorios.json").write_text(json.dumps(relatorios, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Gravado em {pasta.relative_to(RAIZ)}/")
    return 0 if all(r["cumpre"] == "sim" for r in linhas) else 1


if __name__ == "__main__":
    sys.exit(main())
