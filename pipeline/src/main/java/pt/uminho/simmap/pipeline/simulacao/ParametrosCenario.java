package pt.uminho.simmap.pipeline.simulacao;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Parâmetros de um cenário (P2), guardados em JSON na coluna cenario.parametros.
 * Campos em falta ficam com o valor por omissão. Exemplo em docs/contratos.md.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
public class ParametrosCenario {
    /** Número de veículos em circulação; null = valor de simmap.veiculos. */
    private Integer veiculos;
    /** Atraso médio para onde os veículos tendem, em segundos. */
    private int atrasoMedioS = 0;
    /** Variação máxima do atraso em cada ciclo, em segundos. */
    private int variacaoAtrasoS = 12;
    /** Fator de velocidade (1.0 = normal; 0.7 = trânsito lento). */
    private double velocidade = 1.0;
    /** Linhas (route_id) sem serviço: os veículos dessas linhas saem de circulação. */
    private List<String> linhasSuspensas = new ArrayList<>();
    /** Atraso adicional por linha (route_id → segundos), por exemplo numa perturbação. */
    private Map<String, Integer> atrasoExtraLinhas = new HashMap<>();

    public Integer getVeiculos() { return veiculos; }
    public void setVeiculos(Integer veiculos) { this.veiculos = veiculos; }
    public int getAtrasoMedioS() { return atrasoMedioS; }
    public void setAtrasoMedioS(int atrasoMedioS) { this.atrasoMedioS = atrasoMedioS; }
    public int getVariacaoAtrasoS() { return variacaoAtrasoS; }
    public void setVariacaoAtrasoS(int variacaoAtrasoS) { this.variacaoAtrasoS = variacaoAtrasoS; }
    public double getVelocidade() { return velocidade; }
    public void setVelocidade(double velocidade) { this.velocidade = velocidade; }
    public List<String> getLinhasSuspensas() { return linhasSuspensas; }
    public void setLinhasSuspensas(List<String> linhasSuspensas) {
        this.linhasSuspensas = linhasSuspensas == null ? new ArrayList<>() : linhasSuspensas;
    }
    public Map<String, Integer> getAtrasoExtraLinhas() { return atrasoExtraLinhas; }
    public void setAtrasoExtraLinhas(Map<String, Integer> atrasoExtraLinhas) {
        this.atrasoExtraLinhas = atrasoExtraLinhas == null ? new HashMap<>() : atrasoExtraLinhas;
    }
}
