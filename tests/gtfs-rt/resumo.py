"""Resumo dos resultados do MobilityData GTFS-Realtime Validator (issue #9).

O validador escreve, por cada ficheiro .pb, um <ficheiro>.pb.results.json com a lista de regras violadas.
Aqui junta-se tudo por feed e por regra, com as justificações das regras que não se corrigem.
"""
import json
from pathlib import Path
from typing import Any

# Regras que só o feed combinado (VehiclePositions + TripUpdates na mesma mensagem) consegue verificar.
REGRAS_CRUZADAS = {"E047", "W003"}

# Regras que podem aparecer e não são corrigidas, com a razão (vai para o relatório).
JUSTIFICACOES = {
    "W003": "Um veículo no fim da viagem já não tem paragens à frente, por isso não tem TripUpdate "
            "(uma TripUpdate sem stop_time_update violaria a E041). O veículo continua no VehiclePositions.",
    "E017": "O pipeline grava os veículos de um ciclo um a um no Redis (DC03): quem lê o feed nos ~0,2 s em que "
            "o ciclo está a ser gravado recebe um ciclo parcial com o timestamp do ciclo novo. Correção possível: "
            "publicar cada ciclo de uma só vez (hash temporário + RENAME). Só acontece se a amostra cair nessa janela.",
}


def ler_resultados(caminho: Path) -> list[dict[str, Any]]:
    """Converte um .results.json do validador em [{regra, gravidade, titulo, sufixo, ocorrencias}]."""
    return ler_resultados_de(*(json.loads(Path(caminho).read_text(encoding="utf-8")) or []))


def ler_resultados_de(*dados: dict[str, Any]) -> list[dict[str, Any]]:
    regras = []
    for item in dados:
        regra = item["errorMessage"]["validationRule"]
        regras.append({
            "regra": regra["errorId"],
            "gravidade": regra["severity"],
            "titulo": regra["title"],
            "sufixo": regra.get("occurrenceSuffix") or "",
            "ocorrencias": [o.get("prefix") or "" for o in item.get("occurrenceList") or []],
        })
    return regras


def agregar(por_feed: dict[str, list[list[dict[str, Any]]]]) -> list[dict[str, Any]]:
    """`por_feed`: feed -> lista (uma por amostra) de resultados de ler_resultados.

    Do feed "combinado" só contam as regras cruzadas: as outras já aparecem nos feeds separados.
    """
    linhas: dict[tuple[str, str], dict[str, Any]] = {}
    for feed, amostras in por_feed.items():
        for regras in amostras:
            for r in regras:
                if feed == "combinado" and r["regra"] not in REGRAS_CRUZADAS:
                    continue
                chave = (feed, r["regra"])
                linha = linhas.setdefault(chave, {
                    "feed": feed, "regra": r["regra"], "gravidade": r["gravidade"], "titulo": r["titulo"],
                    "amostras": 0, "ocorrencias": 0, "exemplos": [],
                    "justificacao": JUSTIFICACOES.get(r["regra"]),
                })
                linha["amostras"] += 1
                linha["ocorrencias"] += len(r["ocorrencias"])
                for o in r["ocorrencias"]:
                    if len(linha["exemplos"]) < 3:
                        linha["exemplos"].append(f"{o} {r['sufixo']}".strip())
    ordem = {"ERROR": 0, "WARNING": 1}
    return sorted(linhas.values(), key=lambda l: (ordem.get(l["gravidade"], 2), l["regra"], l["feed"]))


def veredicto(linhas: list[dict[str, Any]]) -> dict[str, int]:
    erros = [l for l in linhas if l["gravidade"] == "ERROR"]
    avisos = [l for l in linhas if l["gravidade"] != "ERROR"]
    return {
        "erros": len(erros),
        "erros_por_justificar": sum(1 for l in erros if not l["justificacao"]),
        "avisos": len(avisos),
        "avisos_por_justificar": sum(1 for l in avisos if not l["justificacao"]),
    }


def markdown(linhas: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    v = veredicto(linhas)
    md = [
        f"# Validação GTFS-Realtime ({meta['rede']})",
        "",
        f"MobilityData GTFS-Realtime Validator (commit `{meta['commit'][:7]}`), {meta['amostras']} amostras de cada "
        f"feed com {meta['intervalo_s']:g} s de intervalo, a {meta['inicio']} (UTC). "
        f"Veículos por amostra: {meta['veiculos_min']}–{meta['veiculos_max']}.",
        "",
        "| Resultado | Regras |",
        "|---|---|",
        f"| Erros | {v['erros']} ({v['erros_por_justificar']} por justificar) |",
        f"| Avisos | {v['avisos']} ({v['avisos_por_justificar']} por justificar) |",
        "",
    ]
    if not linhas:
        md += ["Nenhuma regra violada em nenhuma amostra.", ""]
    else:
        md += ["| Regra | Gravidade | Feed | Amostras | Ocorrências | Título |", "|---|---|---|---|---|---|"]
        for l in linhas:
            md.append(f"| {l['regra']} | {l['gravidade']} | {l['feed']} | {l['amostras']}/{meta['amostras']} "
                      f"| {l['ocorrencias']} | {l['titulo']} |")
        md.append("")
        for l in linhas:
            md.append(f"**{l['regra']} ({l['feed']})**: {l['titulo']}")
            md += [f"- {e}" for e in l["exemplos"]]
            md.append(f"- *Justificação:* {l['justificacao']}" if l["justificacao"] else "- *Por corrigir.*")
            md.append("")
    md += [
        "Feeds: `vehicle_positions` e `trip_updates` validados em separado; `combinado` junta os dois numa só "
        "mensagem para as regras que cruzam os feeds (E047, W003).",
        "Regras: https://github.com/MobilityData/gtfs-realtime-validator/blob/master/RULES.md",
    ]
    return "\n".join(md) + "\n"


def recolher(pasta: Path) -> list[list[dict[str, Any]]]:
    """Resultados de todos os .results.json de uma pasta, pela ordem dos nomes (= ordem das amostras)."""
    return [ler_resultados(p) for p in sorted(Path(pasta).glob("*.results.json"))]

