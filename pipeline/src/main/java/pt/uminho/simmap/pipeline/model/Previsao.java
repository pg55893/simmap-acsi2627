package pt.uminho.simmap.pipeline.model;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

/** Previsão de chegada de um veículo a uma paragem (epoch em segundos). */
@JsonIgnoreProperties(ignoreUnknown = true)
public class Previsao {
    private String paragem;
    private int sequencia;
    private long chegadaPrevista;

    public Previsao() {
    }

    public Previsao(String paragem, int sequencia, long chegadaPrevista) {
        this.paragem = paragem;
        this.sequencia = sequencia;
        this.chegadaPrevista = chegadaPrevista;
    }

    public String getParagem() { return paragem; }
    public void setParagem(String paragem) { this.paragem = paragem; }
    public int getSequencia() { return sequencia; }
    public void setSequencia(int sequencia) { this.sequencia = sequencia; }
    public long getChegadaPrevista() { return chegadaPrevista; }
    public void setChegadaPrevista(long chegadaPrevista) { this.chegadaPrevista = chegadaPrevista; }
}
