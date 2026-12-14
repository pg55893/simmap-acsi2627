package pt.uminho.simmap.pipeline;

import com.fasterxml.jackson.databind.ObjectMapper;

import org.apache.camel.CamelContext;
import org.apache.camel.ProducerTemplate;
import org.apache.camel.builder.AdviceWith;
import org.apache.camel.component.mock.MockEndpoint;
import org.apache.camel.impl.DefaultCamelContext;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.routes.GestorFontesRoute;
import pt.uminho.simmap.pipeline.routes.RejeitadosRoute;
import pt.uminho.simmap.pipeline.model.Rejeicao;
import org.apache.camel.component.kafka.KafkaConstants;
import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;
import pt.uminho.simmap.pipeline.simulacao.MotorSimulacao;

import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class GestorFontesRouteTest {

    private static final ObjectMapper JSON = new ObjectMapper();

    private CamelContext contexto;
    private ProducerTemplate produtor;
    private GtfsRepositorio gtfs;

    @BeforeEach
    void preparar() throws Exception {

        gtfs = new GtfsRepositorio(
                Path.of("..", "data", "gtfs", "guimabus"));

        ValidadorPosicao validador =
                new ValidadorPosicao(gtfs, "guimabus");

        contexto = new DefaultCamelContext();

        contexto.addRoutes(new GestorFontesRoute(validador));
        contexto.addRoutes(new RejeitadosRoute());

        AdviceWith.adviceWith(contexto, "gestor-fontes", rota -> {
            rota.replaceFromWith("direct:entrada");
            rota.weaveById("para-normalizadas").replace().to("mock:normalizadas");
        });

        AdviceWith.adviceWith(contexto, "rejeitar", rota ->
            rota.weaveById("para-rejeitadas").replace().to("mock:rejeitadas"));

        contexto.start();

        produtor = contexto.createProducerTemplate();
    }

    @AfterEach
    void terminar() throws Exception {

        if (produtor != null) {
            produtor.stop();
        }

        if (contexto != null) {
            contexto.stop();
        }
    }

    private EstadoVeiculo estadoValido() {

        MotorSimulacao motor =
                new MotorSimulacao(gtfs, "guimabus", 1, 300, 6);

        EstadoVeiculo estado = motor.ciclo().get(0);

        estado.setInstante(System.currentTimeMillis() / 1000);

        return estado;
    }

    private MockEndpoint normalizadas() {

        return contexto.getEndpoint(
                "mock:normalizadas", MockEndpoint.class);
    }

    private MockEndpoint rejeitadas() {

        return contexto.getEndpoint(
                "mock:rejeitadas", MockEndpoint.class);
    }

    @Test
    void encaminhaMensagemValida() throws Exception {

        normalizadas().expectedMessageCount(1);
        rejeitadas().expectedMessageCount(0);

        produtor.sendBody("direct:entrada",
                JSON.writeValueAsString(estadoValido()));

        MockEndpoint.assertIsSatisfied(contexto);
    }

    @Test
    void rejeitaMensagemForaDaRede() throws Exception {

        EstadoVeiculo estado = estadoValido();

        estado.setLatitude(0.0);
        estado.setLongitude(0.0);

        String original = JSON.writeValueAsString(estado);

        normalizadas().expectedMessageCount(0);
        rejeitadas().expectedMessageCount(1);

        rejeitadas().expectedHeaderReceived(
                "motivo", "posição fora da área da rede");

        produtor.sendBody("direct:entrada", original);

        MockEndpoint.assertIsSatisfied(contexto);

        Rejeicao r = rejeicao(0);
        assertEquals("Rejeicao", r.getEsquema());
        assertEquals(1, r.getVersao());
        assertEquals("gestor-fontes", r.getComponente());
        assertEquals("posição fora da área da rede", r.getMotivo());
        assertEquals(original, r.getOriginal());
        assertEquals(estado.getIdMensagem(), r.getIdMensagem());
        assertTrue(r.getInstante() > 0);
    }

    @Test
    void rejeitaMensagemComInstanteAntigo() throws Exception {

        EstadoVeiculo estado = estadoValido();

        estado.setInstante(
                System.currentTimeMillis() / 1000 - 7200);

        normalizadas().expectedMessageCount(0);
        rejeitadas().expectedMessageCount(1);

        produtor.sendBody("direct:entrada",
                JSON.writeValueAsString(estado));

        MockEndpoint.assertIsSatisfied(contexto);

        String motivo = rejeitadas()
                .getExchanges().get(0)
                .getMessage()
                .getHeader("motivo", String.class);

        assertNotNull(motivo);
        assertFalse(motivo.isBlank());
    }

    @Test
    void rejeitaJsonMalformado() throws Exception {

        String original = "{json invalido";

        normalizadas().expectedMessageCount(0);
        rejeitadas().expectedMessageCount(1);

        produtor.sendBody("direct:entrada", original);

        MockEndpoint.assertIsSatisfied(contexto);

        String motivo = rejeitadas()
                .getExchanges().get(0)
                .getMessage()
                .getHeader("motivo", String.class);

        assertNotNull(motivo);
        assertFalse(motivo.isBlank());
        assertEquals(original, rejeicao(0).getOriginal());
        assertNull(rejeicao(0).getIdMensagem());
    }

    @Test
    void preencheLinhaEmFalta() throws Exception {

        EstadoVeiculo estado = estadoValido();

        String linhaEsperada =
                gtfs.viagem(estado.getViagem()).linha();

        estado.setLinha(null);

        normalizadas().expectedMessageCount(1);
        rejeitadas().expectedMessageCount(0);

        produtor.sendBody("direct:entrada",
                JSON.writeValueAsString(estado));

        MockEndpoint.assertIsSatisfied(contexto);

        String resultado = normalizadas()
                .getExchanges().get(0)
                .getMessage()
                .getBody(String.class);

        EstadoVeiculo normalizado =
                JSON.readValue(resultado, EstadoVeiculo.class);

        assertEquals(linhaEsperada, normalizado.getLinha());
    }

    @Test
    void continuaAProcessarDepoisDeRejeicao() throws Exception {

        normalizadas().expectedMessageCount(1);
        rejeitadas().expectedMessageCount(1);

        produtor.sendBody("direct:entrada", "{json invalido");

        produtor.sendBody("direct:entrada",
                JSON.writeValueAsString(estadoValido()));

        MockEndpoint.assertIsSatisfied(contexto);
    }

    @Test
    void rejeitaVersaoDeEsquemaDesconhecida() throws Exception {

        EstadoVeiculo estado = estadoValido();
        estado.setVersao(2);

        normalizadas().expectedMessageCount(0);
        rejeitadas().expectedMessageCount(1);
        rejeitadas().expectedHeaderReceived("motivo", "versão do esquema não suportada");

        produtor.sendBody("direct:entrada", JSON.writeValueAsString(estado));

        MockEndpoint.assertIsSatisfied(contexto);
    }

    @Test
    void ignoraMensagemRepetida() throws Exception {

        String mensagem = JSON.writeValueAsString(estadoValido());

        normalizadas().expectedMessageCount(1);
        rejeitadas().expectedMessageCount(0);

        produtor.sendBody("direct:entrada", mensagem);
        produtor.sendBody("direct:entrada", mensagem);

        MockEndpoint.assertIsSatisfied(contexto);
    }

    @Test
    void chaveKafkaEhRedeEVeiculo() throws Exception {

        EstadoVeiculo estado = estadoValido();

        normalizadas().expectedMessageCount(1);
        normalizadas().expectedHeaderReceived(KafkaConstants.KEY,
                estado.getRede() + "/" + estado.getVeiculo());

        produtor.sendBody("direct:entrada", JSON.writeValueAsString(estado));

        MockEndpoint.assertIsSatisfied(contexto);
    }

    private Rejeicao rejeicao(int i) throws Exception {
        return JSON.readValue(
                rejeitadas().getExchanges().get(i).getMessage().getBody(String.class),
                Rejeicao.class);
    }
}
