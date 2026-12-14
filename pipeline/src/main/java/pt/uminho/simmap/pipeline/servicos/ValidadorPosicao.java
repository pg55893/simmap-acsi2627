package pt.uminho.simmap.pipeline.servicos;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;

/**
 * Regras de validação e normalização do gestor de fontes (P6).
 * As mensagens inválidas são encaminhadas para
 * posicoes.rejeitadas (M12).
 */
@Component
public class ValidadorPosicao {

    static final long FUTURO_MAX_S = 600;
    static final long PASSADO_MAX_S = 3600;
    static final double PRECISAO_COORDENADAS = 1_000_000.0;

    private final GtfsRepositorio gtfs;
    private final String rede;

    public ValidadorPosicao(
            GtfsRepositorio gtfs,
            @Value("${simmap.rede}") String rede) {

        this.gtfs = gtfs;
        this.rede = rede;
    }

    public EstadoVeiculo validar(EstadoVeiculo e) {
        return validar(e, System.currentTimeMillis() / 1000);
    }

    public EstadoVeiculo validar(EstadoVeiculo e, long agora) {

        // 1. Validar existência da mensagem
        if (e == null) {
            throw new MensagemInvalidaException("mensagem vazia");
        }

        // 1b. Validar esquema, versão e identificador (catálogo de mensagens)
        if (!EstadoVeiculo.ESQUEMA.equals(e.getEsquema())) {
            throw new MensagemInvalidaException("esquema desconhecido");
        }

        if (e.getVersao() == null || e.getVersao() != EstadoVeiculo.VERSAO) {
            throw new MensagemInvalidaException("versão do esquema não suportada");
        }

        if (vazio(e.getIdMensagem())) {
            throw new MensagemInvalidaException("idMensagem em falta");
        }

        // 2. Validar rede
        if (vazio(e.getRede())) {
            throw new MensagemInvalidaException("rede em falta");
        }

        if (!rede.equals(e.getRede())) {
            throw new MensagemInvalidaException("rede desconhecida");
        }

        // 3. Validar veículo
        if (vazio(e.getVeiculo())) {
            throw new MensagemInvalidaException("veículo em falta");
        }

        // 4. Validar viagem
        if (vazio(e.getViagem())) {
            throw new MensagemInvalidaException("viagem em falta");
        }

        GtfsRepositorio.Viagem viagem = gtfs.viagem(e.getViagem());

        if (viagem == null) {
            throw new MensagemInvalidaException("viagem desconhecida");
        }

        // 5. Validar existência das coordenadas
        if (e.getLatitude() == null || e.getLongitude() == null) {
            throw new MensagemInvalidaException("posição em falta");
        }

        // 6. Validar coordenadas não finitas
        if (!Double.isFinite(e.getLatitude())
                || !Double.isFinite(e.getLongitude())) {
            throw new MensagemInvalidaException("coordenadas inválidas");
        }

        // 7. Validar limites geográficos
        if (Math.abs(e.getLatitude()) > 90
                || Math.abs(e.getLongitude()) > 180) {
            throw new MensagemInvalidaException(
                    "posição fora do intervalo válido");
        }

        // 8. Validar área geográfica da rede
        if (!gtfs.dentroDaRede(e.getLatitude(), e.getLongitude())) {
            throw new MensagemInvalidaException(
                    "posição fora da área da rede");
        }

        // 9. Validar instante da mensagem
        if (e.getInstante() > agora + FUTURO_MAX_S
                || e.getInstante() < agora - PASSADO_MAX_S) {
            throw new MensagemInvalidaException(
                    "instante fora da janela aceite");
        }

        // 10. Validar origem dos dados
        if (!"simulado".equals(e.getOrigem())
                && !"real".equals(e.getOrigem())) {
            throw new MensagemInvalidaException(
                    "origem deve ser 'simulado' ou 'real'");
        }

        // 11. Preencher linha quando estiver em falta
        if (vazio(e.getLinha())) {
            e.setLinha(viagem.linha());
        }

        // 12. Normalizar coordenadas
        e.setLatitude(arredondar(e.getLatitude()));
        e.setLongitude(arredondar(e.getLongitude()));

        return e;
    }

    private static double arredondar(double valor) {
        return Math.round(valor * PRECISAO_COORDENADAS)
                / PRECISAO_COORDENADAS;
    }

    private static boolean vazio(String s) {
        return s == null || s.isBlank();
    }

    public static class MensagemInvalidaException
            extends RuntimeException {

        public MensagemInvalidaException(String motivo) {
            super(motivo);
        }
    }
}