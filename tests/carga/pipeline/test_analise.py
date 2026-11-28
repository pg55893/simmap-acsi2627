from analise import Ciclo, ciclos_medidos, fim_do_ciclo, percentil, resumo


def test_fim_e_a_primeira_leitura_com_o_ciclo_completo():
    assert fim_do_ciclo(300, [(1000, 0), (1100, 120), (1200, 300), (1300, 300)]) == 1200
    assert fim_do_ciclo(300, [(1000, 299)]) is None


def test_ciclos_medidos_salta_o_aquecimento():
    inicios = {100: (100_000, 300), 115: (115_000, 300), 130: (130_000, 300)}
    obs = {115: [(115_500, 300)], 130: [(131_200, 300)]}
    ciclos = ciclos_medidos(inicios, obs, aquecimento=1)
    assert [c.instante for c in ciclos] == [115, 130]
    assert [c.latencia_s for c in ciclos] == [0.5, 1.2]


def test_percentil_posto_mais_proximo():
    assert percentil(list(range(1, 101)), 95) == 95
    assert percentil([3.0], 95) == 3.0
    assert percentil([], 95) is None


def test_resumo_cumpre_quando_tudo_dentro_dos_alvos():
    ciclos = [Ciclo(i * 15, i * 15_000, 300, i * 15_000 + 800) for i in range(20)]
    r = resumo(ciclos, ciclo_s=15, alvo_veiculos=300, limite_s=2.0)
    assert r["rnf13_cumpre"] and r["rnf14_cumpre"]
    assert r["intervalo_medio_s"] == 15.0
    assert r["latencia_p95_s"] == 0.8
    assert r["pct_dentro_do_limite"] == 100.0


def test_resumo_detecta_ciclos_em_falta_e_latencias_altas():
    ciclos = [Ciclo(0, 0, 300, 500), Ciclo(15, 15_000, 300, 18_500), Ciclo(60, 60_000, 300, None)]
    r = resumo(ciclos, ciclo_s=15, alvo_veiculos=300, limite_s=2.0)
    assert r["ciclos_em_falta"] == 2          # 15 → 60: faltam os ciclos 30 e 45
    assert r["maior_sequencia_em_falta"] == 2
    assert r["ciclos_incompletos_no_feed"] == 1
    assert not r["rnf13_cumpre"] and not r["rnf14_cumpre"]
