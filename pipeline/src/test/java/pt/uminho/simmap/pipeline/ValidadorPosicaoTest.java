package pt.uminho.simmap.pipeline;

import org.junit.jupiter.api.Test;

import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao;

import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao.MensagemInvalidaException;

import static org.junit.jupiter.api.Assertions.*;

class ValidadorPosicaoTest {

    private final ValidadorPosicao validador =

            new ValidadorPosicao();

    private static final long AGORA = 1_800_000_000L;

    private EstadoVeiculo valido() {

        EstadoVeiculo e = new EstadoVeiculo();

        e.setRede("guimabus");

        e.setVeiculo("V001");

        e.setViagem("GUI56-1");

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

        assertThrows(MensagemInvalidaException.class,

                () -> validador.validar(e, AGORA));

    }

    @Test

    void rejeitaSemVeiculo() {

        EstadoVeiculo e = valido();

        e.setVeiculo(" ");

        assertThrows(MensagemInvalidaException.class,

                () -> validador.validar(e, AGORA));

    }

    @Test

    void rejeitaInstanteMuitoAntigo() {

        EstadoVeiculo e = valido();

        e.setInstante(AGORA - 7200);

        assertThrows(MensagemInvalidaException.class,

                () -> validador.validar(e, AGORA));

    }

    @Test

    void rejeitaSemViagem() {

        EstadoVeiculo e = valido();

        e.setViagem(null);

        assertThrows(MensagemInvalidaException.class,

                () -> validador.validar(e, AGORA));

    }

    @Test

    void rejeitaCoordenadaNaN() {

        EstadoVeiculo e = valido();

        e.setLatitude(Double.NaN);

        assertThrows(MensagemInvalidaException.class,

                () -> validador.validar(e, AGORA));

    }

    @Test

    void rejeitaCoordenadaInfinita() {

        EstadoVeiculo e = valido();

        e.setLongitude(Double.POSITIVE_INFINITY);

        assertThrows(MensagemInvalidaException.class,

                () -> validador.validar(e, AGORA));

    }

    @Test

    void normalizaCoordenadas() {

        EstadoVeiculo e = valido();

        e.setLatitude(41.4423456789);

        e.setLongitude(-8.2951234567);

        EstadoVeiculo resultado =

                validador.validar(e, AGORA);

        assertEquals(41.442346,

                resultado.getLatitude(), 0.0000001);

        assertEquals(-8.295123,

                resultado.getLongitude(), 0.0000001);

    }

}