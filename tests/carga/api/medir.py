"""Teste de carga da API (RNF15): N consumidores simultâneos sobre o feed GTFS-RT e a API REST.

Corre dentro da rede do docker compose (ver scripts/teste_carga_api.sh): lança o Locust sem interface,
e no fim grava numa pasta nova em /saida: resumo.md, resumo.json, pedidos.csv e latencia.png.
Termina com código 1 se o p95 ou a taxa de erros falharem o alvo.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import analise


def argumentos():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--api", default="http://api:8000")
    a.add_argument("--rede", default="guimabus")
    a.add_argument("--chave", default=os.getenv("SIMMAP_CHAVE", "dev-key-simmap"))
    a.add_argument("--minutos", type=float, default=10)
    a.add_argument("--consumidores", type=int, default=50)
    a.add_argument("--arranque-por-s", type=float, default=10, help="consumidores lançados por segundo")
    a.add_argument("--espera-min-s", type=float, default=0.5)
    a.add_argument("--espera-max-s", type=float, default=1.5)
    a.add_argument("--limite-ms", type=float, default=1000)
    a.add_argument("--limite-erros-pct", type=float, default=1.0)
    a.add_argument("--cenario", default="?", help="só para o relatório (o script ativa-o antes)")
    a.add_argument("--saida", default="/saida")
    return a.parse_args()


def veiculos_no_feed(api: str, rede: str, chave: str) -> int:
    import urllib.request

    pedido = urllib.request.Request(f"{api}/api/redes/{rede}/veiculos", headers={"X-API-Key": chave})
    with urllib.request.urlopen(pedido, timeout=10) as r:
        return len(json.load(r)["veiculos"])


def grafico(historico: list[dict], limite_ms: float, destino: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 4.5))
    t = [p["t"] / 60 for p in historico]
    ax.plot(t, [p["p95_ms"] for p in historico], label="p95", color="#c0392b")
    ax.plot(t, [p["p50_ms"] for p in historico], label="p50", color="#2471a3")
    ax.axhline(limite_ms, color="#7f8c8d", linestyle="--", label=f"alvo p95 ({limite_ms:g} ms)")
    ax.set_xlabel("minutos desde o início")
    ax.set_ylabel("tempo de resposta (ms)")
    ax.set_ylim(bottom=0, top=max(limite_ms * 1.1, max((p["p95_ms"] for p in historico), default=0) * 1.1))
    ax2 = ax.twinx()
    ax2.plot(t, [p["consumidores"] for p in historico], color="#27ae60", alpha=0.4, label="consumidores")
    ax2.set_ylabel("consumidores")
    ax2.set_ylim(bottom=0)
    linhas, nomes = ax.get_legend_handles_labels()
    l2, n2 = ax2.get_legend_handles_labels()
    ax.legend(linhas + l2, nomes + n2, loc="upper right")
    ax.set_title("Teste de carga da API (RNF15)")
    fig.tight_layout()
    fig.savefig(destino, dpi=120)


def main():
    args = argumentos()
    inicio = datetime.now(timezone.utc)
    try:
        veiculos = veiculos_no_feed(args.api, args.rede, args.chave)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"A API não respondeu em {args.api} ({e}): o sistema está a correr e a chave é válida?")
    print(f"{veiculos} veículos no feed. {args.consumidores} consumidores durante {args.minutos:g} min...", flush=True)

    with tempfile.TemporaryDirectory() as tmp:
        prefixo = Path(tmp) / "carga"
        env = {**os.environ, "SIMMAP_REDE": args.rede, "SIMMAP_CHAVE": args.chave,
               "SIMMAP_ESPERA_MIN_S": str(args.espera_min_s), "SIMMAP_ESPERA_MAX_S": str(args.espera_max_s)}
        cmd = ["locust", "-f", "locustfile.py", "--headless", "--host", args.api,
               "-u", str(args.consumidores), "-r", str(args.arranque_por_s), "-t", f"{int(args.minutos * 60)}s",
               "--csv", str(prefixo), "--csv-full-history", "--only-summary", "--exit-code-on-error", "0"]
        r = subprocess.run(cmd, env=env)
        if r.returncode != 0 or not Path(f"{prefixo}_stats.csv").exists():
            sys.exit(f"O Locust terminou com código {r.returncode}")
        try:
            veiculos_fim = veiculos_no_feed(args.api, args.rede, args.chave)
        except Exception:  # noqa: BLE001
            veiculos_fim = None
        linhas = analise.ler_stats(Path(f"{prefixo}_stats.csv"))
        historico = analise.ler_historico(Path(f"{prefixo}_stats_history.csv"))

        saida = Path(args.saida) / f"{inicio.strftime('%Y%m%d-%H%M%S')}-carga-api"
        saida.mkdir(parents=True)
        shutil.copy(f"{prefixo}_stats.csv", saida / "pedidos.csv")

    r = analise.resumo(linhas, args.limite_ms, args.limite_erros_pct)
    meta = {"rede": args.rede, "minutos": args.minutos, "consumidores": args.consumidores,
            "espera_min_s": args.espera_min_s, "espera_max_s": args.espera_max_s, "cenario": args.cenario,
            "veiculos": veiculos, "veiculos_fim": veiculos_fim, "inicio": inicio.strftime("%Y-%m-%d %H:%M")}
    (saida / "resumo.json").write_text(json.dumps({"meta": meta, "resumo": r, "pedidos": linhas},
                                                  ensure_ascii=False, indent=2), encoding="utf-8")
    (saida / "resumo.md").write_text(analise.markdown(linhas, r, meta), encoding="utf-8")
    if historico:
        grafico(historico, args.limite_ms, saida / "latencia.png")

    print((saida / "resumo.md").read_text(encoding="utf-8"))
    print(f"Resultados em docs/evidencias/{saida.name}/")
    sys.exit(0 if r["cumpre"] else 1)


if __name__ == "__main__":
    main()
