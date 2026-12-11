package pt.uminho.simmap.pipeline.model;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;

import java.util.ArrayList;
import java.util.List;

/**
 * Formato comum das mensagens do pipeline (DC02). Igual para posições simuladas e reais,
 * para que a troca de fonte não mude o publicador (RF30, RNF17).
 * Contrato completo em docs/contratos.md.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
public class EstadoVeiculo {
    private String rede;
    private String veiculo;
    private String viagem;
    private String linha;
    private Double latitude;
    private Double longitude;
    /** Instante da posição, epoch em segundos. */
    private long instante;
    /** Atraso em segundos (positivo = atrasado). */
    private int atraso;
    private List<Previsao> previsoes = new ArrayList<>();
    /** "simulado" ou "real". */
    private String origem;
    /** Índice fracionário na forma, opcional (0 = início). */
    private Double progressoForma;

    public String getRede() { return rede; }
    public void setRede(String rede) { this.rede = rede; }
    public String getVeiculo() { return veiculo; }
    public void setVeiculo(String veiculo) { this.veiculo = veiculo; }
    public String getViagem() { return viagem; }
    public void setViagem(String viagem) { this.viagem = viagem; }
    public String getLinha() { return linha; }
    public void setLinha(String linha) { this.linha = linha; }
    public Double getLatitude() { return latitude; }
    public void setLatitude(Double latitude) { this.latitude = latitude; }
    public Double getLongitude() { return longitude; }
    public void setLongitude(Double longitude) { this.longitude = longitude; }
    public long getInstante() { return instante; }
    public void setInstante(long instante) { this.instante = instante; }
    public int getAtraso() { return atraso; }
    public void setAtraso(int atraso) { this.atraso = atraso; }
    public List<Previsao> getPrevisoes() { return previsoes; }
    public void setPrevisoes(List<Previsao> previsoes) { this.previsoes = previsoes; }
    public Double getProgressoForma() { return progressoForma; }
    public void setProgressoForma(Double progressoForma) { this.progressoForma = progressoForma; }
    public String getOrigem() { return origem; }
    public void setOrigem(String origem) { this.origem = origem; }
}
