package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.component.mock.MockEndpoint;
import org.junit.jupiter.api.Test;

import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.CalculadorPrevisoes;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

/** Filtro calculador-previsoes: posicoes.normalizadas → estado.enriquecido. */
class CalculadorRouteTest extends RotaTesteBase {

    @Test
    void enriqueceComPrevisoesEMantemIdEChave() throws Exception {
        arrancar(new CalculadorRoute(new CalculadorPrevisoes(GTFS, 3)), CalculadorRoute.ID, "para-enriquecido");
        EstadoVeiculo e = posicao();

        saida().expectedMessageCount(1);
        saida().expectedHeaderReceived(KafkaConstants.KEY, e.chave());
        rejeitadas().expectedMessageCount(0);
        enviar(e);
        MockEndpoint.assertIsSatisfied(contexto);

        EstadoVeiculo r = JSON.readValue(saida().getExchanges().get(0).getMessage().getBody(String.class),
                EstadoVeiculo.class);
        assertEquals(e.getIdMensagem(), r.getIdMensagem());
        assertEquals("EstadoVeiculo", r.getEsquema());
        assertEquals(1, r.getVersao());
        assertFalse(r.getPrevisoes().isEmpty(), "devia ter previsões de chegada");
    }

    @Test
    void ignoraRepetida() throws Exception {
        arrancar(new CalculadorRoute(new CalculadorPrevisoes(GTFS, 3)), CalculadorRoute.ID, "para-enriquecido");
        String m = JSON.writeValueAsString(posicao());

        saida().expectedMessageCount(1);
        enviar(m);
        enviar(m);
        MockEndpoint.assertIsSatisfied(contexto);
    }

    @Test
    void jsonInvalidoVaiParaRejeitadas() throws Exception {
        arrancar(new CalculadorRoute(new CalculadorPrevisoes(GTFS, 3)), CalculadorRoute.ID, "para-enriquecido");

        saida().expectedMessageCount(0);
        rejeitadas().expectedMessageCount(1);
        enviar("{isto não é json");
        MockEndpoint.assertIsSatisfied(contexto);

        assertEquals(CalculadorRoute.ID, rejeicao(0).getComponente());
        assertEquals("{isto não é json", rejeicao(0).getOriginal());
    }

    @Test
    void erroInesperadoEhTentadoDeNovoEDepoisRejeitado() throws Exception {
        CalculadorPrevisoes falha = mock(CalculadorPrevisoes.class);
        when(falha.enriquecer(any())).thenThrow(new IllegalStateException("GTFS indisponível"));
        arrancar(new CalculadorRoute(falha), CalculadorRoute.ID, "para-enriquecido");
        EstadoVeiculo e = posicao();
        String original = JSON.writeValueAsString(e);

        saida().expectedMessageCount(0);
        rejeitadas().expectedMessageCount(1);
        enviar(original);
        MockEndpoint.assertIsSatisfied(contexto);

        assertEquals("GTFS indisponível", rejeicao(0).getMotivo());
        assertEquals(CalculadorRoute.ID, rejeicao(0).getComponente());
        assertEquals(e.getIdMensagem(), rejeicao(0).getIdMensagem());
        assertEquals(original, rejeicao(0).getOriginal(), "a original segue sem alterações");
        org.mockito.Mockito.verify(falha, org.mockito.Mockito.times(3)).enriquecer(any());
    }
}
