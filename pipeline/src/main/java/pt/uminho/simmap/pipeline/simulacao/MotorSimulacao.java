package pt.uminho.simmap.pipeline.simulacao;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * Motor de simulação (P3): em cada ciclo move cada veículo ao longo da forma (shape) da sua viagem
 * e produz um {@link EstadoVeiculo} por veículo. Os cenários (P2) ainda não estão ligados:
 * ver issue "Motor: aplicar cenários (atrasos, perturbações)".
 */
@Component
public class MotorSimulacao {

    private final GtfsRepositorio gtfs;
    private final String rede;
    private final int atrasoMax;
    private final double pontosPorCiclo;
    private final Random aleatorio = new Random(42);
    private final List<Veiculo> frota = new ArrayList<>();

    private static final class Veiculo {
        String id;
        GtfsRepositorio.Viagem viagem;
        List<double[]> forma;
        double posicao;
        int atraso;
    }

    public MotorSimulacao(GtfsRepositorio gtfs,
                          @Value("${simmap.rede}") String rede,
                          @Value("${simmap.veiculos}") int veiculos,
                          @Value("${simmap.atraso-max-s}") int atrasoMax,
                          @Value("${simmap.pontos-por-ciclo}") double pontosPorCiclo) {
        this.gtfs = gtfs;
        this.rede = rede;
        this.atrasoMax = atrasoMax;
        this.pontosPorCiclo = pontosPorCiclo;
        for (int i = 1; i <= veiculos; i++) {
            Veiculo v = new Veiculo();
            v.id = String.format("V%03d", i);
            novaViagem(v);
            v.posicao = aleatorio.nextDouble() * Math.max(1, v.forma.size() - 1);
            frota.add(v);
        }
    }

    private void novaViagem(Veiculo v) {
        List<GtfsRepositorio.Viagem> todas = gtfs.viagens();
        if (todas.isEmpty()) {
            throw new IllegalStateException("GTFS sem viagens com forma: verificar simmap.gtfs-dir");
        }
        v.viagem = todas.get(aleatorio.nextInt(todas.size()));
        v.forma = gtfs.forma(v.viagem.forma());
        v.posicao = 0;
        v.atraso = 0;
    }

    /** Um ciclo de simulação: devolve o estado de toda a frota. */
    public synchronized List<EstadoVeiculo> ciclo() {
        long agora = Instant.now().getEpochSecond();
        List<EstadoVeiculo> estados = new ArrayList<>(frota.size());
        for (Veiculo v : frota) {
            v.posicao += pontosPorCiclo * (0.6 + aleatorio.nextDouble() * 0.8);
            if (v.posicao >= v.forma.size() - 1) {
                novaViagem(v);
            }
            v.atraso = Math.max(-60, Math.min(atrasoMax, v.atraso + aleatorio.nextInt(25) - 12));

            int i = (int) Math.floor(v.posicao);
            int j = Math.min(i + 1, v.forma.size() - 1);
            double f = v.posicao - i;
            double[] a = v.forma.get(i);
            double[] b = v.forma.get(j);

            EstadoVeiculo e = new EstadoVeiculo();
            e.setRede(rede);
            e.setVeiculo(v.id);
            e.setViagem(v.viagem.id());
            e.setLinha(v.viagem.linha());
            e.setLatitude(a[0] + (b[0] - a[0]) * f);
            e.setLongitude(a[1] + (b[1] - a[1]) * f);
            e.setInstante(agora);
            e.setAtraso(v.atraso);
            e.setOrigem("simulado");
            estados.add(e);
        }
        return estados;
    }
}
