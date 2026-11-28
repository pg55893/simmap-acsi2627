package pt.uminho.simmap.pipeline.indicadores;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;

import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CalculadorIndicadoresTest {

    private static final GtfsRepositorio GTFS;
    private static final long T0 = 1_800_000_000L;

    static {
        try {
            GTFS = new GtfsRepositorio(Path.of("..", "data", "gtfs", "guimabus"));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private static EstadoVeiculo estado(String linha, String veiculo, int atraso, long instante) {
        EstadoVeiculo e = new EstadoVeiculo();
        e.setRede("guimabus");
        e.setLinha(linha);
        e.setVeiculo(veiculo);
        e.setAtraso(atraso);
        e.setInstante(instante);
        return e;
    }

    @Test
    void calculaPontualidadeEAtrasoPorLinhaEGlobal() {
        CalculadorIndicadores c = new CalculadorIndicadores(GTFS, 300, -60, 300);
        c.registar(estado("GUI1", "V001", 0, T0));        // pontual
        c.registar(estado("GUI1", "V002", 600, T0));      // atrasado
        c.registar(estado("GUI2", "V003", 120, T0));      // pontual
        c.registar(estado("GUI2", "V003", -30, T0 + 15)); // pontual, mesmo veículo

        Indicadores i = c.calcular("guimabus", T0 + 20);
        assertEquals(4, i.global().observacoes());
        assertEquals(3, i.global().veiculos());
        assertEquals(75.0, i.global().pontualidadePct());
        assertEquals(172.5, i.global().atrasoMedioS());

        IndicadorLinha pior = i.linhas().get(0);
        assertEquals("GUI1", pior.linha());
        assertEquals("003", pior.nomeCurto());
        assertEquals("339933", pior.cor());
        assertEquals(50.0, pior.pontualidadePct());
        assertEquals(100.0, i.linhas().get(1).pontualidadePct());
        assertEquals(1, i.linhas().get(1).veiculos());
    }

    @Test
    void esqueceObservacoesForaDaJanela() {
        CalculadorIndicadores c = new CalculadorIndicadores(GTFS, 300, -60, 300);
        c.registar(estado("GUI1", "V001", 900, T0));
        c.registar(estado("GUI1", "V001", 0, T0 + 400));
        Indicadores i = c.calcular("guimabus", T0 + 410);
        assertEquals(1, i.global().observacoes());
        assertEquals(100.0, i.global().pontualidadePct());
    }

    @Test
    void redeSemDadosDaZeros() {
        CalculadorIndicadores c = new CalculadorIndicadores(GTFS, 300, -60, 300);
        Indicadores i = c.calcular("outra", T0);
        assertEquals(0, i.global().observacoes());
        assertTrue(i.linhas().isEmpty());
    }

    @Test
    void serializaParaJsonComOsNomesDoContrato() throws Exception {
        CalculadorIndicadores c = new CalculadorIndicadores(GTFS, 300, -60, 300);
        c.registar(estado("GUI1", "V001", 0, T0));
        String json = new ObjectMapper().writeValueAsString(c.calcular("guimabus", T0));
        assertTrue(json.contains("\"pontualidadePct\":100.0"), json);
        assertTrue(json.contains("\"nomeCurto\":\"003\""), json);
        assertTrue(json.contains("\"janelaS\":300"), json);
    }
}
