"""Testes da análise do teste de carga da API (corre na CI sem Locust nem Docker)."""
import analise

CAB = ('"Type","Name","Request Count","Failure Count","Median Response Time","Average Response Time",'
       '"Min Response Time","Max Response Time","Average Content Size","Requests/s","Failures/s",'
       '"50%","66%","75%","80%","90%","95%","98%","99%","99.9%","99.99%","100%"\n')


def stats(tmp_path, linhas):
    p = tmp_path / "carga_stats.csv"
    p.write_text(CAB + "".join(linhas), encoding="utf-8")
    return analise.ler_stats(p)


def linha(nome, pedidos, falhas, p50, p95, p99, maximo, rps=10.0):
    tipo = "" if nome == "Aggregated" else "GET"
    return (f'"{tipo}","{nome}",{pedidos},{falhas},{p50},{p50},1,{maximo},100,{rps},0,'
            f'{p50},{p50},{p50},{p50},{p95},{p95},{p99},{p99},{maximo},{maximo},{maximo}\n')


def test_cumpre_com_p95_abaixo_de_1s(tmp_path):
    l = stats(tmp_path, [linha("REST veiculos", 900, 0, 12, 40, 80, 150),
                         linha("GTFS-RT trip-updates", 1100, 1, 15, 60, 120, 400),
                         linha("Aggregated", 2000, 1, 14, 55, 110, 400, rps=33.3)])
    r = analise.resumo(l)
    assert r["cumpre"] and r["agregado"]["p95_ms"] == 55
    assert r["pior_pedido"]["pedido"] == "GTFS-RT trip-updates"
    assert abs(r["agregado"]["erros_pct"] - 0.05) < 1e-9


def test_nao_cumpre_por_p95_ou_por_erros(tmp_path):
    lento = stats(tmp_path, [linha("Aggregated", 100, 0, 300, 1200, 2000, 3000)])
    assert not analise.resumo(lento)["cumpre_p95"]
    com_erros = stats(tmp_path, [linha("Aggregated", 100, 5, 10, 50, 90, 100)])
    r = analise.resumo(com_erros)
    assert r["cumpre_p95"] and not r["cumpre_erros"] and not r["cumpre"]


def test_sem_pedidos(tmp_path):
    assert analise.resumo(stats(tmp_path, [linha("Aggregated", 0, 0, "N/A", "N/A", "N/A", 0)]))["cumpre"] is False


def test_historico_so_agregado_e_tempo_relativo(tmp_path):
    p = tmp_path / "carga_stats_history.csv"
    p.write_text('"Timestamp","User Count","Type","Name","Requests/s","Failures/s","50%","95%"\n'
                 '1000,10,"","Aggregated",5,0,N/A,N/A\n'
                 '1001,20,"","Aggregated",9,0,12,40\n'
                 '1001,20,"GET","REST veiculos",4,0,11,30\n'
                 '1003,50,"","Aggregated",30,0,14,55\n', encoding="utf-8")
    h = analise.ler_historico(p)
    assert [(x["t"], x["consumidores"], x["p95_ms"]) for x in h] == [(0, 20, 40), (2, 50, 55)]


def test_markdown(tmp_path):
    l = stats(tmp_path, [linha("REST veiculos", 900, 0, 12, 40, 80, 1500), linha("Aggregated", 900, 0, 12, 40, 80, 1500)])
    meta = {"rede": "guimabus", "minutos": 10, "consumidores": 50, "espera_min_s": 0.5, "espera_max_s": 1.5,
            "cenario": "carga-rnf13", "veiculos": 300, "inicio": "2026-12-07 15:00"}
    md = analise.markdown(l, analise.resumo(l), meta)
    assert "**RNF15** (50 consumidores, p95 < 1 s): cumpre" in md
    assert "12 ms / 40 ms / 80 ms" in md and "1,50 s" in md
    assert "0,5–1,5 s entre pedidos" in md and "p95 < 1 s" in md
    assert "(feed com 300 veículos)" in md
    assert "(feed com 300 veículos no início e 290 no fim)" in analise.markdown(l, analise.resumo(l), {**meta, "veiculos_fim": 290})
