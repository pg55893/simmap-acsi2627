"""Análise das medições do teste de carga do pipeline (RNF13, RNF14). Funções puras, testadas em test_analise.py.

Para cada ciclo de simulação (identificado pelo `instante` comum a todos os veículos do ciclo):
- início: o primeiro registo do ciclo em `posicoes.brutas` (timestamp Kafka, em ms);
- n: quantos veículos o motor publicou nesse ciclo;
- fim: o primeiro momento em que o feed GTFS-RT tem pelo menos n veículos com esse `instante`.
A latência do ciclo é fim − início: o tempo até um consumidor do feed ver o ciclo completo (RNF14).
"""
from dataclasses import dataclass
from statistics import mean, median


@dataclass
class Ciclo:
    instante: int
    inicio_ms: int
    veiculos: int
    fim_ms: int | None = None

    @property
    def latencia_s(self) -> float | None:
        return None if self.fim_ms is None else (self.fim_ms - self.inicio_ms) / 1000


def fim_do_ciclo(veiculos: int, observacoes: list[tuple[int, int]]) -> int | None:
    """Primeiro instante (ms) em que o feed mostrou pelo menos `veiculos` veículos do ciclo.

    `observacoes` são pares (t_ms, contagem) pela ordem em que o feed foi lido.
    """
    for t_ms, contagem in observacoes:
        if veiculos > 0 and contagem >= veiculos:
            return t_ms
    return None


def ciclos_medidos(inicios: dict[int, tuple[int, int]], observacoes: dict[int, list[tuple[int, int]]],
                   aquecimento: int = 0) -> list[Ciclo]:
    """Junta o que veio do Kafka (instante → (inicio_ms, n)) com o que se viu no feed."""
    ciclos = []
    for instante in sorted(inicios)[aquecimento:]:
        inicio_ms, n = inicios[instante]
        ciclos.append(Ciclo(instante, inicio_ms, n, fim_do_ciclo(n, observacoes.get(instante, []))))
    return ciclos


def percentil(valores: list[float], p: float) -> float | None:
    """Percentil pelo método do posto mais próximo (sem interpolação)."""
    if not valores:
        return None
    ordenados = sorted(valores)
    k = max(0, min(len(ordenados) - 1, int(-(-p * len(ordenados) // 100)) - 1))
    return ordenados[k]


def resumo(ciclos: list[Ciclo], ciclo_s: float, alvo_veiculos: int, limite_s: float) -> dict:
    latencias = [c.latencia_s for c in ciclos if c.latencia_s is not None]
    intervalos = [(b.inicio_ms - a.inicio_ms) / 1000 for a, b in zip(ciclos, ciclos[1:])]
    # Um intervalo maior do que 1,5 ciclos significa ciclo(s) em falta (RNF09: no máximo 1 seguido)
    em_falta = [round(i / ciclo_s) - 1 for i in intervalos if i > 1.5 * ciclo_s]
    incompletos = sum(1 for c in ciclos if c.fim_ms is None)
    veiculos = [c.veiculos for c in ciclos]
    dentro = sum(1 for x in latencias if x <= limite_s)
    r = {
        "ciclos": len(ciclos),
        "veiculos_min": min(veiculos) if veiculos else 0,
        "veiculos_media": round(mean(veiculos), 1) if veiculos else 0,
        "intervalo_medio_s": round(mean(intervalos), 2) if intervalos else None,
        "ciclos_em_falta": sum(em_falta),
        "maior_sequencia_em_falta": max(em_falta, default=0),
        "ciclos_incompletos_no_feed": incompletos,
        "latencia_p50_s": _r(median(latencias)) if latencias else None,
        "latencia_p95_s": _r(percentil(latencias, 95)),
        "latencia_max_s": _r(max(latencias)) if latencias else None,
        "pct_dentro_do_limite": round(100 * dentro / len(ciclos), 1) if ciclos else 0,
        "limite_s": limite_s,
        "alvo_veiculos": alvo_veiculos,
        "ciclo_s": ciclo_s,
    }
    r["rnf13_cumpre"] = bool(ciclos) and r["veiculos_min"] >= alvo_veiculos and r["ciclos_em_falta"] == 0
    r["rnf14_cumpre"] = bool(ciclos) and incompletos == 0 and (r["latencia_p95_s"] or 0) <= limite_s
    return r


def _r(v):
    return None if v is None else round(v, 3)
