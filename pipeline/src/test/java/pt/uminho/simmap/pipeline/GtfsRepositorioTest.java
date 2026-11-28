package pt.uminho.simmap.pipeline;

import org.junit.jupiter.api.Test;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.CalculadorPrevisoes;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;
import pt.uminho.simmap.pipeline.simulacao.MotorSimulacao;

import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Usa os dados reais da Guimabus em data/gtfs/guimabus. */
class GtfsRepositorioTest {

    private static final GtfsRepositorio GTFS;

    static {
        try {
            GTFS = new GtfsRepositorio(Path.of("..", "data", "gtfs", "guimabus"));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    @Test
    void carregaViagensComForma() {
        assertFalse(GTFS.viagens().isEmpty());
        GtfsRepositorio.Viagem v = GTFS.viagens().get(0);
        assertFalse(GTFS.forma(v.forma()).isEmpty());
        assertFalse(GTFS.horario(v.id()).isEmpty());
    }

    @Test
    void motorProduzUmEstadoPorVeiculo() {
        MotorSimulacao motor = new MotorSimulacao(GTFS, "guimabus", 10, 300, 6);
        List<EstadoVeiculo> estados = motor.ciclo();
        assertEquals(10, estados.size());
        estados.forEach(e -> {
            assertEquals("simulado", e.getOrigem());
            assertTrue(e.getLatitude() > 41 && e.getLatitude() < 42);
        });
    }

    @Test
    void calculadorProduzPrevisoesNoFuturo() {
        MotorSimulacao motor = new MotorSimulacao(GTFS, "guimabus", 5, 300, 6);
        CalculadorPrevisoes calc = new CalculadorPrevisoes(GTFS, 3);
        for (EstadoVeiculo e : motor.ciclo()) {
            calc.enriquecer(e);
            e.getPrevisoes().forEach(p -> assertTrue(p.getChegadaPrevista() >= e.getInstante()));
        }
    }
}
