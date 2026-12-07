package pt.uminho.simmap.pipeline.simulacao;

import org.junit.jupiter.api.Test;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Cenários aplicados ao motor, com os dados reais da Guimabus. */
class MotorCenariosTest {

    private static final GtfsRepositorio GTFS;

    static {
        try {
            GTFS = new GtfsRepositorio(Path.of("..", "data", "gtfs", "guimabus"));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private static Cenario cenario(ParametrosCenario p) {
        return new Cenario(1, "teste", p);
    }

    private static MotorSimulacao motor() {
        return new MotorSimulacao(GTFS, "guimabus", 10, 900, 6);
    }

    @Test
    void numeroDeVeiculosSegueOCenarioDeUmCicloParaOOutro() {
        MotorSimulacao m = motor();
        assertEquals(10, m.ciclo().size());

        ParametrosCenario p = new ParametrosCenario();
        p.setVeiculos(60);
        assertEquals(60, m.ciclo(cenario(p)).size());

        p.setVeiculos(5);
        List<EstadoVeiculo> estados = m.ciclo(cenario(p));
        assertEquals(5, estados.size());
        assertEquals("V001", estados.get(0).getVeiculo());
    }

    @Test
    void linhaSuspensaDeixaDeTerVeiculos() {
        MotorSimulacao m = motor();
        ParametrosCenario p = new ParametrosCenario();
        p.setVeiculos(200);
        assertTrue(m.ciclo(cenario(p)).stream().anyMatch(e -> e.getLinha().equals("GUI1")),
                "com 200 veículos espera-se pelo menos um na linha GUI1");

        p.setLinhasSuspensas(List.of("GUI1"));
        assertTrue(m.ciclo(cenario(p)).stream().noneMatch(e -> e.getLinha().equals("GUI1")));
    }

    @Test
    void atrasoTendeParaOAtrasoMedioDoCenario() {
        MotorSimulacao m = motor();
        ParametrosCenario p = new ParametrosCenario();
        p.setVeiculos(50);
        p.setAtrasoMedioS(240);
        List<EstadoVeiculo> estados = List.of();
        for (int i = 0; i < 40; i++) {
            estados = m.ciclo(cenario(p));
        }
        double media = estados.stream().mapToInt(EstadoVeiculo::getAtraso).average().orElse(0);
        assertTrue(media > 180 && media < 300, "atraso médio " + media);
    }

    @Test
    void atrasoExtraSoAfetaALinhaIndicada() {
        MotorSimulacao m = motor();
        ParametrosCenario p = new ParametrosCenario();
        p.setVeiculos(200);
        p.setVariacaoAtrasoS(0);
        p.setAtrasoExtraLinhas(Map.of("GUI2", 600));
        List<EstadoVeiculo> estados = List.of();
        for (int i = 0; i < 40; i++) {
            estados = m.ciclo(cenario(p));
        }
        double gui2 = estados.stream().filter(e -> e.getLinha().equals("GUI2"))
                .mapToInt(EstadoVeiculo::getAtraso).average().orElse(600);
        double outras = estados.stream().filter(e -> !e.getLinha().equals("GUI2"))
                .mapToInt(EstadoVeiculo::getAtraso).average().orElse(0);
        assertTrue(gui2 > 400, "GUI2 " + gui2);
        assertTrue(outras < 100, "outras linhas " + outras);
    }

    @Test
    void cadaViagemTemNoMaximoUmVeiculo() {
        MotorSimulacao m = motor();
        ParametrosCenario p = new ParametrosCenario();
        p.setVeiculos(300);
        p.setVelocidade(20.0);   // acaba viagens depressa para forçar muitas trocas de viagem
        for (int i = 0; i < 30; i++) {
            List<EstadoVeiculo> estados = m.ciclo(cenario(p));
            long distintas = estados.stream().map(EstadoVeiculo::getViagem).distinct().count();
            assertEquals(estados.size(), distintas, "ciclo " + i + ": viagem com mais de um veículo (E047)");
        }
    }

    @Test
    void parametrosEmJsonComValoresPorOmissao() {
        CenarioRepositorio repo = new CenarioRepositorio(null);
        ParametrosCenario p = repo.ler("{\"veiculos\": 60, \"velocidade\": 0.7, \"linhasSuspensas\": [\"GUI1\"], \"novoCampo\": 1}");
        assertEquals(60, p.getVeiculos());
        assertEquals(0.7, p.getVelocidade());
        assertEquals(List.of("GUI1"), p.getLinhasSuspensas());
        assertEquals(12, p.getVariacaoAtrasoS());
        assertNotNull(p.getAtrasoExtraLinhas());
        assertEquals(null, repo.ler("{}").getVeiculos());
    }
}
