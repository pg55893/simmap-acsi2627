"""Análise do teste de carga da API (RNF15: 50 consumidores, p95 < 1 s). Funções puras, testadas em test_analise.py.

Lê os CSV do Locust (`--csv`): <prefixo>_stats.csv (totais por pedido) e <prefixo>_stats_history.csv (evolução).
Os tempos do Locust estão em ms; os percentis são os do próprio Locust, calculados sobre todos os pedidos.
"""
import csv
from pathlib import Path
from typing import Any

AGREGADO = "Aggregated"


def _num(v: str) -> float | None:
    return None if v in ("", "N/A") else float(v)


def ler_stats(caminho: Path) -> list[dict[str, Any]]:
    """Uma linha por pedido (e a linha "Aggregated"): pedidos, falhas, rps, p50/p95/p99/máx em ms."""
    linhas = []
    with open(caminho, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            pedidos = int(r["Request Count"])
            falhas = int(r["Failure Count"])
            linhas.append({
                "pedido": r["Name"],
                "pedidos": pedidos,
                "falhas": falhas,
                "erros_pct": 100 * falhas / pedidos if pedidos else 0.0,
                "rps": _num(r["Requests/s"]) or 0.0,
                "p50_ms": _num(r["50%"]),
                "p95_ms": _num(r["95%"]),
                "p99_ms": _num(r["99%"]),
                "max_ms": _num(r["Max Response Time"]),
            })
    return linhas


def ler_historico(caminho: Path) -> list[dict[str, Any]]:
    """Evolução do agregado ao longo do teste: segundos desde o início, consumidores, rps, p50 e p95."""
    pontos = []
    with open(caminho, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["Name"] != AGREGADO or _num(r["95%"]) is None:
                continue
            pontos.append({"t": int(r["Timestamp"]), "consumidores": int(r["User Count"]),
                           "rps": _num(r["Requests/s"]) or 0.0, "p50_ms": _num(r["50%"]), "p95_ms": _num(r["95%"])})
    if pontos:
        t0 = pontos[0]["t"]
        for p in pontos:
            p["t"] -= t0
    return pontos


def resumo(linhas: list[dict[str, Any]], limite_ms: float = 1000, limite_erros_pct: float = 1.0) -> dict[str, Any]:
    agregado = next((l for l in linhas if l["pedido"] == AGREGADO), None)
    if agregado is None or agregado["pedidos"] == 0:
        return {"agregado": None, "cumpre": False, "motivo": "sem pedidos medidos"}
    pior = max((l for l in linhas if l["pedido"] != AGREGADO and l["p95_ms"] is not None),
               key=lambda l: l["p95_ms"], default=None)
    cumpre_p95 = agregado["p95_ms"] is not None and agregado["p95_ms"] < limite_ms
    cumpre_erros = agregado["erros_pct"] <= limite_erros_pct
    return {
        "agregado": agregado,
        "pior_pedido": pior,
        "limite_ms": limite_ms,
        "limite_erros_pct": limite_erros_pct,
        "cumpre_p95": cumpre_p95,
        "cumpre_erros": cumpre_erros,
        "cumpre": cumpre_p95 and cumpre_erros,
    }


def _veiculos(meta: dict[str, Any]) -> str:
    fim = meta.get("veiculos_fim")
    if fim is None or fim == meta["veiculos"]:
        return f"feed com {meta['veiculos']} veículos"
    return f"feed com {meta['veiculos']} veículos no início e {fim} no fim"


def _n(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def _ms(v: float | None) -> str:
    if v is None:
        return "—"
    return f"{v / 1000:.2f} s".replace(".", ",") if v >= 1000 else f"{v:.0f} ms"


def markdown(linhas: list[dict[str, Any]], r: dict[str, Any], meta: dict[str, Any]) -> str:
    md = [
        f"# Teste de carga da API ({meta['rede']}, {meta['minutos']:g} min)",
        "",
        f"{meta['consumidores']} consumidores simultâneos (Locust), cada um com {_n(meta['espera_min_s'])}–"
        f"{_n(meta['espera_max_s'])} s entre pedidos; cenário `{meta['cenario']}` ({_veiculos(meta)}). "
        f"Início: {meta['inicio']} (UTC).",
        "",
    ]
    a = r["agregado"]
    if a is None:
        return "\n".join(md + ["Sem pedidos medidos: a API estava a responder?", ""])
    md += [
        "| Indicador | Medido | Alvo |",
        "|---|---|---|",
        f"| Pedidos (por segundo) | {a['pedidos']} ({a['rps']:.1f}/s) | |".replace(".", ","),
        f"| Tempo de resposta p50 / p95 / p99 | {_ms(a['p50_ms'])} / {_ms(a['p95_ms'])} / {_ms(a['p99_ms'])} "
        f"| p95 < {_n(r['limite_ms'] / 1000)} s |",
        f"| Tempo máximo | {_ms(a['max_ms'])} | |",
        f"| Pedidos com erro | {a['falhas']} ({a['erros_pct']:.2f} %) | ≤ {r['limite_erros_pct']:g} % |".replace(".", ","),
        "",
        f"- **RNF15** (50 consumidores, p95 < 1 s): {'cumpre' if r['cumpre'] else 'não cumpre'}",
    ]
    if r["pior_pedido"]:
        md.append(f"- Pedido mais lento (p95): {r['pior_pedido']['pedido']}, {_ms(r['pior_pedido']['p95_ms'])}")
    md += ["", "| Pedido | Pedidos | Erros | p50 | p95 | p99 | Máx. |", "|---|---|---|---|---|---|---|"]
    for l in sorted(linhas, key=lambda l: (l["pedido"] == AGREGADO, l["pedido"])):
        md.append(f"| {l['pedido']} | {l['pedidos']} | {l['falhas']} | {_ms(l['p50_ms'])} | {_ms(l['p95_ms'])} "
                  f"| {_ms(l['p99_ms'])} | {_ms(l['max_ms'])} |")
    md += ["", "Os percentis são os do Locust, sobre todos os pedidos do teste (incluindo o arranque dos consumidores)."]
    return "\n".join(md) + "\n"
