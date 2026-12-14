package pt.uminho.simmap.pipeline.model;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

/**
 * Mensagem de erro do canal posicoes.rejeitadas (catálogo de mensagens, Rejeicao v1): a mensagem
 * original tal como chegou, o motivo, o componente (rota) que a rejeitou e o instante.
 */
@JsonInclude(JsonInclude.Include.NON_NULL)
@JsonPropertyOrder({"esquema", "versao", "idMensagem", "componente", "motivo", "instante", "original"})
public class Rejeicao {
    public static final String ESQUEMA = "Rejeicao";
    public static final int VERSAO = 1;

    private String esquema = ESQUEMA;
    private int versao = VERSAO;
    /** idMensagem da mensagem original, quando se conseguiu ler. */
    private String idMensagem;
    private String componente;
    private String motivo;
    /** Instante da rejeição, epoch em segundos. */
    private long instante;
    /** Mensagem original, sem alterações. */
    private String original;

    public Rejeicao() {
    }

    public Rejeicao(String idMensagem, String componente, String motivo, long instante, String original) {
        this.idMensagem = idMensagem;
        this.componente = componente;
        this.motivo = motivo;
        this.instante = instante;
        this.original = original;
    }

    public String getEsquema() { return esquema; }
    public void setEsquema(String esquema) { this.esquema = esquema; }
    public int getVersao() { return versao; }
    public void setVersao(int versao) { this.versao = versao; }
    public String getIdMensagem() { return idMensagem; }
    public void setIdMensagem(String idMensagem) { this.idMensagem = idMensagem; }
    public String getComponente() { return componente; }
    public void setComponente(String componente) { this.componente = componente; }
    public String getMotivo() { return motivo; }
    public void setMotivo(String motivo) { this.motivo = motivo; }
    public long getInstante() { return instante; }
    public void setInstante(long instante) { this.instante = instante; }
    public String getOriginal() { return original; }
    public void setOriginal(String original) { this.original = original; }
}
