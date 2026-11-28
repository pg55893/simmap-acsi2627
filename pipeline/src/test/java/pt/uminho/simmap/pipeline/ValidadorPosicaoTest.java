package pt.uminho.simmap.pipeline;

import org.junit.jupiter.api.Test;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao;
import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao.MensagemInvalidaException;

import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ValidadorPosicaoTest {

    private final ValidadorPosicao validador = new ValidadorPosicao();
    private static final long AGORA = 1_800_000_000L;

    private EstadoVeiculo valido() {
        EstadoVeiculo e = new EstadoVeiculo();
        e.setRede("guimabus");
        e.setVeiculo("V001");
        e.setLatitude(41.44);
        e.setLongitude(-8.29);
        e.setInstante(AGORA);
        e.setOrigem("simulado");
        return e;
    }

    @Test
    void aceitaMensagemValida() {
        EstadoVeiculo e = valido();
        assertSame(e, validador.validar(e, AGORA));
    }

    @Test
    void rejeitaPosicaoForaDoIntervalo() {
        EstadoVeiculo e = valido();
        e.setLatitude(123.0);
        assertThrows(MensagemInvalidaException.class, () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaSemVeiculo() {
        EstadoVeiculo e = valido();
        e.setVeiculo(" ");
        assertThrows(MensagemInvalidaException.class, () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaInstanteMuitoAntigo() {
        EstadoVeiculo e = valido();
        e.setInstante(AGORA - 7200);
        assertThrows(MensagemInvalidaException.class, () -> validador.validar(e, AGORA));
    }
}
