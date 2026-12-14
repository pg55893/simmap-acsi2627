package pt.uminho.simmap.pipeline.model;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * Formato comum das mensagens do pipeline (DC02). Igual para posições simuladas e reais,
 * para que a troca de fonte não mude o publicador (RF30, RNF17).
 * Contrato completo em docs/contratos.md.
 *
 * Cada mensagem leva o nome e a versão do esquema e um identificador único (idMensagem), atribuídos
 * pela fonte e mantidos ao longo do pipeline: o gestor de fontes recusa versões que não conhece, os
 * consumidores ignoram repetições pelo idMensagem (Idempotent Consumer) e os logs de todas as rotas
 * escrevem o idMensagem, para se seguir uma posição da fonte até ao destino.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
@JsonPropertyOrder({"esquema", "versao", "idMensagem", "rede", "veiculo", "viagem", "linha", "latitude", "longitude",
        "instante", "atraso", "origem", "progressoForma", "previsoes"})
public class EstadoVeiculo {
    public static final String ESQUEMA = "EstadoVeiculo";
    public static final int VERSAO = 1;

    private String esquema;
    private Integer versao;
    private String idMensagem;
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

    /** Marca a mensagem na fonte: esquema, versão e um idMensagem novo (se ainda não tiver). */
    public EstadoVeiculo carimbar() {
        esquema = ESQUEMA;
        versao = VERSAO;
        if (idMensagem == null || idMensagem.isBlank()) {
            idMensagem = UUID.randomUUID().toString();
        }
        return this;
    }

    /** Chave Kafka (DC04 revista): rede e veículo, para manter a ordem das posições de cada veículo. */
    public String chave() { return rede + "/" + veiculo; }

    public String getEsquema() { return esquema; }
    public void setEsquema(String esquema) { this.esquema = esquema; }
    public Integer getVersao() { return versao; }
    public void setVersao(Integer versao) { this.versao = versao; }
    public String getIdMensagem() { return idMensagem; }
    public void setIdMensagem(String idMensagem) { this.idMensagem = idMensagem; }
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
