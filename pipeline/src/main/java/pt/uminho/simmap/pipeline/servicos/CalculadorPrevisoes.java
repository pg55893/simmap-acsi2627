package pt.uminho.simmap.pipeline.servicos;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.model.Previsao;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio.PassagemParagem;

import java.util.ArrayList;
import java.util.List;

/**
 * Calculador de atrasos e previsões (P3). Versão inicial: encontra a paragem da viagem mais próxima
 * da posição atual e prevê a chegada às seguintes com os tempos do horário.
 * Melhorias na issue "Calculador: previsões com progresso na forma e atraso".
 */
@Component
public class CalculadorPrevisoes {

    private final GtfsRepositorio gtfs;
    private final int quantas;

    public CalculadorPrevisoes(GtfsRepositorio gtfs, @Value("${simmap.previsoes-por-veiculo:3}") int quantas) {
        this.gtfs = gtfs;
        this.quantas = quantas;
    }

    public EstadoVeiculo enriquecer(EstadoVeiculo e) {
        List<PassagemParagem> horario = gtfs.horario(e.getViagem());
        List<Previsao> previsoes = new ArrayList<>();
        if (!horario.isEmpty() && e.getLatitude() != null && e.getLongitude() != null) {
            int maisProxima = 0;
            double melhor = Double.MAX_VALUE;
            for (int i = 0; i < horario.size(); i++) {
                double[] p = gtfs.paragem(horario.get(i).paragem());
                if (p == null) {
                    continue;
                }
                double d = GtfsRepositorio.distancia(e.getLatitude(), e.getLongitude(), p[0], p[1]);
                if (d < melhor) {
                    melhor = d;
                    maisProxima = i;
                }
            }
            int base = horario.get(maisProxima).chegadaSegundos();
            for (int k = maisProxima + 1; k < horario.size() && previsoes.size() < quantas; k++) {
                PassagemParagem seguinte = horario.get(k);
                long chegada = e.getInstante() + (seguinte.chegadaSegundos() - base);
                previsoes.add(new Previsao(seguinte.paragem(), seguinte.sequencia(), chegada));
            }
        }
        e.setPrevisoes(previsoes);
        return e;
    }
}
