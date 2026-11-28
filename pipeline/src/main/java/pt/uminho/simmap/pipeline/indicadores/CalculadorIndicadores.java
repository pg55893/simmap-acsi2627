package pt.uminho.simmap.pipeline.indicadores;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

/**
 * Calculador de indicadores (P4): guarda as observações de estado.enriquecido dos últimos
 * {@code janelaS} segundos e calcula, por linha e para a rede, a pontualidade e o atraso médio.
 */
@Component
public class CalculadorIndicadores {

    private record Observacao(String linha, String veiculo, int atraso, long instante) { }

    private final GtfsRepositorio gtfs;
    private final int janelaS;
    private final int pontualMinS;
    private final int pontualMaxS;
    private final Map<String, Deque<Observacao>> porRede = new HashMap<>();

    public CalculadorIndicadores(GtfsRepositorio gtfs,
                                 @Value("${simmap.indicadores.janela-s:300}") int janelaS,
                                 @Value("${simmap.indicadores.pontual-min-s:-60}") int pontualMinS,
                                 @Value("${simmap.indicadores.pontual-max-s:300}") int pontualMaxS) {
        this.gtfs = gtfs;
        this.janelaS = janelaS;
        this.pontualMinS = pontualMinS;
        this.pontualMaxS = pontualMaxS;
    }

    public synchronized void registar(EstadoVeiculo e) {
        if (e.getRede() == null || e.getLinha() == null) {
            return;
        }
        porRede.computeIfAbsent(e.getRede(), r -> new ArrayDeque<>())
                .addLast(new Observacao(e.getLinha(), e.getVeiculo(), e.getAtraso(), e.getInstante()));
    }

    public synchronized Set<String> redes() {
        return new HashSet<>(porRede.keySet());
    }

    public synchronized Indicadores calcular(String rede, long agora) {
        Deque<Observacao> obs = porRede.getOrDefault(rede, new ArrayDeque<>());
        long limite = agora - janelaS;
        obs.removeIf(o -> o.instante() < limite);

        Map<String, List<Observacao>> porLinha = new TreeMap<>();
        for (Observacao o : obs) {
            porLinha.computeIfAbsent(o.linha(), l -> new ArrayList<>()).add(o);
        }
        List<IndicadorLinha> linhas = new ArrayList<>();
        porLinha.forEach((linha, lista) -> {
            GtfsRepositorio.Linha l = gtfs.linha(linha);
            linhas.add(indicador(linha, l.nomeCurto(), l.cor(), lista));
        });
        linhas.sort(Comparator.comparingDouble(IndicadorLinha::pontualidadePct)
                .thenComparing(IndicadorLinha::nomeCurto, Comparator.nullsLast(Comparator.naturalOrder())));
        IndicadorLinha global = indicador("*", "rede", null, new ArrayList<>(obs));
        return new Indicadores(rede, agora, janelaS, pontualMinS, pontualMaxS, global, linhas);
    }

    private IndicadorLinha indicador(String linha, String nomeCurto, String cor, List<Observacao> lista) {
        int n = lista.size();
        if (n == 0) {
            return new IndicadorLinha(linha, nomeCurto, cor, 0, 0, 0, 0);
        }
        long soma = 0;
        int pontuais = 0;
        Set<String> veiculos = new HashSet<>();
        for (Observacao o : lista) {
            soma += o.atraso();
            if (o.atraso() >= pontualMinS && o.atraso() <= pontualMaxS) {
                pontuais++;
            }
            veiculos.add(o.veiculo());
        }
        return new IndicadorLinha(linha, nomeCurto, cor, n, veiculos.size(),
                arredondar((double) soma / n), arredondar(100.0 * pontuais / n));
    }

    private static double arredondar(double v) {
        return Math.round(v * 10) / 10.0;
    }
}
