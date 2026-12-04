"""Testes do resumo da validação GTFS-RT (corre na CI sem Docker nem validador)."""
import json

import resumo


def resultado(regra, gravidade, prefixos, titulo="título", sufixo="sufixo"):
    return {
        "errorMessage": {"messageId": 0, "validationRule": {
            "errorId": regra, "severity": gravidade, "title": titulo,
            "errorDescription": "", "occurrenceSuffix": sufixo}},
        "occurrenceList": [{"occurrenceId": 0, "prefix": p} for p in prefixos],
    }


def escrever(pasta, nome, itens):
    (pasta / f"{nome}.pb.results.json").write_text(json.dumps(itens), encoding="utf-8")


def test_ler_formato_do_validador(tmp_path):
    escrever(tmp_path, "TripUpdates-2026-12-02T10-00-00Z", [resultado("E022", "ERROR", ["trip_id A", "trip_id B"])])
    escrever(tmp_path, "TripUpdates-2026-12-02T10-00-15Z", [])
    amostras = resumo.recolher(tmp_path)
    assert len(amostras) == 2 and amostras[1] == []
    assert amostras[0][0]["regra"] == "E022" and amostras[0][0]["ocorrencias"] == ["trip_id A", "trip_id B"]


def test_agregar_conta_amostras_e_ignora_regras_repetidas_no_combinado():
    e022 = resultado("E022", "ERROR", ["trip_id A"])
    w003 = resultado("W003", "WARNING", ["vehicle_id V1"])
    por_feed = {
        "trip_updates": [resumo.ler_resultados_de(e022), resumo.ler_resultados_de(e022), []],
        "combinado": [resumo.ler_resultados_de(e022, w003)],
    }
    linhas = resumo.agregar(por_feed)
    assert [(l["regra"], l["feed"]) for l in linhas] == [("E022", "trip_updates"), ("W003", "combinado")]
    e = linhas[0]
    assert e["amostras"] == 2 and e["ocorrencias"] == 2 and e["exemplos"] == ["trip_id A sufixo", "trip_id A sufixo"]
    assert linhas[1]["justificacao"]


def test_veredicto_e_markdown():
    linhas = resumo.agregar({
        "trip_updates": [resumo.ler_resultados_de(resultado("E022", "ERROR", ["trip_id A"]))],
        "combinado": [resumo.ler_resultados_de(resultado("W003", "WARNING", ["trip_id B"]))],
    })
    v = resumo.veredicto(linhas)
    assert v == {"erros": 1, "erros_por_justificar": 1, "avisos": 1, "avisos_por_justificar": 0}
    meta = {"rede": "guimabus", "commit": "7041fa3fcaf6", "amostras": 8, "intervalo_s": 15,
            "inicio": "2026-12-02 10:00", "veiculos_min": 30, "veiculos_max": 30}
    md = resumo.markdown(linhas, meta)
    assert "| E022 | ERROR | trip_updates | 1/8 | 1 |" in md
    assert "*Por corrigir.*" in md and "*Justificação:*" in md


def test_sem_regras_violadas():
    meta = {"rede": "guimabus", "commit": "7041fa3", "amostras": 2, "intervalo_s": 15,
            "inicio": "2026-12-02 10:00", "veiculos_min": 30, "veiculos_max": 30}
    assert resumo.veredicto([])["erros"] == 0
    assert "Nenhuma regra violada" in resumo.markdown([], meta)
