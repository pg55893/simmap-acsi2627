package pt.uminho.simmap.pipeline.indicadores;

/**
 * Indicadores de uma linha (ou de toda a rede, com linha = "*") numa janela de tempo.
 *
 * @param observacoes     número de estados recebidos na janela
 * @param veiculos        veículos distintos na janela
 * @param atrasoMedioS    atraso médio das observações, em segundos
 * @param pontualidadePct percentagem de observações com atraso dentro do critério de pontualidade
 */
public record IndicadorLinha(String linha, String nomeCurto, String cor, int observacoes, int veiculos,
                             double atrasoMedioS, double pontualidadePct) {
}
