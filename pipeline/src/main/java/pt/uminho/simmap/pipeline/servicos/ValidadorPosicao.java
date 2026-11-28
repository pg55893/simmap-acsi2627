package pt.uminho.simmap.pipeline.servicos;

import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

/**
 * Regras do gestor de fontes (P6). Uma mensagem inválida não pára o pipeline:
 * a rota envia-a para posicoes.rejeitadas (M12).
 */
@Component
public class ValidadorPosicao {

    /** Instantes mais de 10 min no futuro ou mais de 1 h no passado são rejeitados. */
    static final long FUTURO_MAX_S = 600;
    static final long PASSADO_MAX_S = 3600;

    public EstadoVeiculo validar(EstadoVeiculo e) {
        return validar(e, System.currentTimeMillis() / 1000);
    }

    public EstadoVeiculo validar(EstadoVeiculo e, long agora) {
        if (e == null) {
            throw new MensagemInvalidaException("mensagem vazia");
        }
        if (vazio(e.getRede())) {
            throw new MensagemInvalidaException("rede em falta");
        }
        if (vazio(e.getVeiculo())) {
            throw new MensagemInvalidaException("veículo em falta");
        }
        if (e.getLatitude() == null || e.getLongitude() == null) {
            throw new MensagemInvalidaException("posição em falta");
        }
        if (Math.abs(e.getLatitude()) > 90 || Math.abs(e.getLongitude()) > 180) {
            throw new MensagemInvalidaException("posição fora do intervalo válido");
        }
        if (e.getInstante() > agora + FUTURO_MAX_S || e.getInstante() < agora - PASSADO_MAX_S) {
            throw new MensagemInvalidaException("instante fora da janela aceite");
        }
        if (!"simulado".equals(e.getOrigem()) && !"real".equals(e.getOrigem())) {
            throw new MensagemInvalidaException("origem deve ser 'simulado' ou 'real'");
        }
        return e;
    }

    private static boolean vazio(String s) {
        return s == null || s.isBlank();
    }

    public static class MensagemInvalidaException extends RuntimeException {
        public MensagemInvalidaException(String motivo) {
            super(motivo);
        }
    }
}
