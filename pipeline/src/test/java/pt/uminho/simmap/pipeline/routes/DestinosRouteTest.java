package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.component.mock.MockEndpoint;
import org.junit.jupiter.api.Test;

import pt.uminho.simmap.pipeline.indicadores.CalculadorIndicadores;
import pt.uminho.simmap.pipeline.indicadores.IndicadoresRepositorio;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.HistoricoRepositorio;
import pt.uminho.simmap.pipeline.servicos.UltimoEstadoRepositorio;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

/** Filtros que consomem estado.enriquecido: publicador, gravador e calculador de indicadores. */
class DestinosRouteTest extends RotaTesteBase {

    @Test
    void publicadorGuardaNoRedisUmaVezPorMensagem() throws Exception {
        UltimoEstadoRepositorio redis = mock(UltimoEstadoRepositorio.class);
        when(redis.guardar(any())).thenReturn(true);
        arrancar(new PublicadorRoute(redis), PublicadorRoute.ID, null);
        String m = JSON.writeValueAsString(posicao());

        rejeitadas().expectedMessageCount(0);
        enviar(m);
        enviar(m);
        MockEndpoint.assertIsSatisfied(contexto);
        verify(redis, times(1)).guardar(any());
    }

    @Test
    void publicadorComRedisEmBaixoNaoPerdeAMensagem() throws Exception {
        UltimoEstadoRepositorio redis = mock(UltimoEstadoRepositorio.class);
        when(redis.guardar(any())).thenThrow(new IllegalStateException("Redis indisponível"));
        arrancar(new PublicadorRoute(redis), PublicadorRoute.ID, null);

        rejeitadas().expectedMessageCount(1);
        enviar(posicao());
        MockEndpoint.assertIsSatisfied(contexto);
        assertEquals(PublicadorRoute.ID, rejeicao(0).getComponente());
        assertEquals("Redis indisponível", rejeicao(0).getMotivo());
    }

    @Test
    void gravadorInsereNoHistorico() throws Exception {
        HistoricoRepositorio historico = mock(HistoricoRepositorio.class);
        arrancar(new GravadorRoute(historico), GravadorRoute.ID, null);
        EstadoVeiculo e = posicao();

        rejeitadas().expectedMessageCount(0);
        enviar(e);
        MockEndpoint.assertIsSatisfied(contexto);
        verify(historico).inserir(argThat(x -> e.getIdMensagem().equals(x.getIdMensagem())));
    }

    @Test
    void gravadorComBaseDeDadosEmBaixoRejeita() throws Exception {
        HistoricoRepositorio historico = mock(HistoricoRepositorio.class);
        doThrow(new IllegalStateException("PostgreSQL indisponível")).when(historico).inserir(any());
        arrancar(new GravadorRoute(historico), GravadorRoute.ID, null);

        rejeitadas().expectedMessageCount(1);
        enviar(posicao());
        MockEndpoint.assertIsSatisfied(contexto);
        assertEquals(GravadorRoute.ID, rejeicao(0).getComponente());
    }

    @Test
    void indicadoresRegistamValidasERejeitamInvalidas() throws Exception {
        CalculadorIndicadores calculador = new CalculadorIndicadores(GTFS, 300, -60, 300);
        arrancar(new CalculadorIndicadoresRoute(calculador, mock(IndicadoresRepositorio.class)),
                "indicadores-registo", null);

        rejeitadas().expectedMessageCount(1);
        enviar(posicao());
        enviar("{inválida");
        MockEndpoint.assertIsSatisfied(contexto);
        assertTrue(calculador.redes().contains("guimabus"));
        assertEquals("indicadores-registo", rejeicao(0).getComponente());
    }
}
