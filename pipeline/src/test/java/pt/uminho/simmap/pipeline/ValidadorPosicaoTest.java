package pt.uminho.simmap.pipeline;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao;
import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao.MensagemInvalidaException;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ValidadorPosicaoTest {

    private static final long AGORA = 1_800_000_000L;

    private GtfsRepositorio gtfs;
    private ValidadorPosicao validador;

    @BeforeEach
    void preparar() {
        gtfs = mock(GtfsRepositorio.class);

        when(gtfs.viagem("GUI56-1"))
                .thenReturn(new GtfsRepositorio.Viagem(
                        "GUI56-1", "GUI56", "FORMA1"));

        when(gtfs.dentroDaRede(anyDouble(), anyDouble()))
                .thenReturn(true);

        validador = new ValidadorPosicao(gtfs, "guimabus");
    }

    private EstadoVeiculo estadoValido() {
        EstadoVeiculo e = new EstadoVeiculo();

        e.setRede("guimabus");
        e.setVeiculo("V001");
        e.setViagem("GUI56-1");
        e.setLatitude(41.44);
        e.setLongitude(-8.29);
        e.setInstante(AGORA);
        e.setOrigem("simulado");

        return e.carimbar();
    }

    @Test
    void aceitaPosicaoValida() {
        EstadoVeiculo e = estadoValido();

        assertSame(e, validador.validar(e, AGORA));
    }

    @Test
    void rejeitaMensagemVazia() {
        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(null, AGORA));
    }

    @Test
    void rejeitaRedeDesconhecida() {
        EstadoVeiculo e = estadoValido();
        e.setRede("rede-inexistente");

        var erro = assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));

        assertEquals("rede desconhecida", erro.getMessage());
    }

    @Test
    void rejeitaLatitudeInvalida() {
        EstadoVeiculo e = estadoValido();
        e.setLatitude(123.0);

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaVeiculoEmFalta() {
        EstadoVeiculo e = estadoValido();
        e.setVeiculo("");

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaInstanteAntigo() {
        EstadoVeiculo e = estadoValido();
        e.setInstante(AGORA - 3601);

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaInstanteFuturo() {
        EstadoVeiculo e = estadoValido();
        e.setInstante(AGORA + 601);

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaViagemEmFalta() {
        EstadoVeiculo e = estadoValido();
        e.setViagem(null);

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaViagemDesconhecida() {
        EstadoVeiculo e = estadoValido();
        e.setViagem("INEXISTENTE");

        var erro = assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));

        assertEquals("viagem desconhecida", erro.getMessage());
    }

    @Test
    void rejeitaNaN() {
        EstadoVeiculo e = estadoValido();
        e.setLatitude(Double.NaN);

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaInfinito() {
        EstadoVeiculo e = estadoValido();
        e.setLongitude(Double.POSITIVE_INFINITY);

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void rejeitaPosicaoForaDaRede() {
        EstadoVeiculo e = estadoValido();

        when(gtfs.dentroDaRede(41.44, -8.29))
                .thenReturn(false);

        var erro = assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));

        assertEquals("posição fora da área da rede",
                erro.getMessage());
    }

    @Test
    void preencheLinhaEmFalta() {
        EstadoVeiculo e = estadoValido();
        e.setLinha(null);

        validador.validar(e, AGORA);

        assertEquals("GUI56", e.getLinha());
    }

    @Test
    void preservaLinhaExistente() {
        EstadoVeiculo e = estadoValido();
        e.setLinha("GUI56");

        validador.validar(e, AGORA);

        assertEquals("GUI56", e.getLinha());
    }

    @Test
    void rejeitaOrigemInvalida() {
        EstadoVeiculo e = estadoValido();
        e.setOrigem("desconhecida");

        assertThrows(MensagemInvalidaException.class,
                () -> validador.validar(e, AGORA));
    }

    @Test
    void normalizaCoordenadas() {
        EstadoVeiculo e = estadoValido();

        e.setLatitude(41.4423456789);
        e.setLongitude(-8.2951234567);

        validador.validar(e, AGORA);

        assertEquals(41.442346, e.getLatitude(), 0.000000001);
        assertEquals(-8.295123, e.getLongitude(), 0.000000001);
    }
}