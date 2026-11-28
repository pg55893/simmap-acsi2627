package pt.uminho.simmap.pipeline.indicadores;

import java.util.List;

/**
 * Indicadores de pontualidade de uma rede, calculados sobre os últimos {@code janelaS} segundos.
 * Uma observação é pontual se {@code pontualMinS <= atraso <= pontualMaxS}.
 * As linhas vêm ordenadas da menos para a mais pontual.
 */
public record Indicadores(String rede, long instante, int janelaS, int pontualMinS, int pontualMaxS,
                          IndicadorLinha global, List<IndicadorLinha> linhas) {
}
