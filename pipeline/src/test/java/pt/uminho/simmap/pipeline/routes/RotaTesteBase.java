package pt.uminho.simmap.pipeline.routes;

import com.fasterxml.jackson.databind.ObjectMapper;

import org.apache.camel.CamelContext;
import org.apache.camel.ProducerTemplate;
import org.apache.camel.builder.AdviceWith;
import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.component.mock.MockEndpoint;
import org.apache.camel.impl.DefaultCamelContext;
import org.junit.jupiter.api.AfterEach;

import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.model.Rejeicao;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;
import pt.uminho.simmap.pipeline.simulacao.MotorSimulacao;

import java.nio.file.Path;
import java.util.Properties;

/**
 * Base dos testes de rota (camel-test com endpoints mock, guião M3 §7): a rota corre num CamelContext
 * próprio, com a entrada Kafka trocada por direct:entrada e as saídas Kafka por mock:saida e
 * mock:rejeitadas. Os testes usam mensagens geradas pelo motor sobre a rede GTFS real (Guimabus).
 */
abstract class RotaTesteBase {

    static final ObjectMapper JSON = new ObjectMapper();
    static final GtfsRepositorio GTFS = carregarGtfs();

    CamelContext contexto;
    ProducerTemplate produtor;

    private static GtfsRepositorio carregarGtfs() {
        try {
            return new GtfsRepositorio(Path.of("..", "data", "gtfs", "guimabus"));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    /** Arranca a rota routeId com a entrada em direct:entrada e a saída com o id dado em mock:saida. */
    void arrancar(RouteBuilder rota, String routeId, String idSaida) throws Exception {
        contexto = new DefaultCamelContext();
        Properties p = new Properties();
        p.setProperty("simmap.indicadores.publicar-ms", "600000");
        p.setProperty("simmap.indicadores.gravar-ms", "600000");
        p.setProperty("simmap.ciclo-ms", "600000");
        contexto.getPropertiesComponent().setInitialProperties(p);
        contexto.addRoutes(rota);
        contexto.addRoutes(new RejeitadosRoute());
        AdviceWith.adviceWith(contexto, routeId, r -> {
            r.replaceFromWith("direct:entrada");
            if (idSaida != null) {
                r.weaveById(idSaida).replace().to("mock:saida");
            }
        });
        AdviceWith.adviceWith(contexto, "rejeitar", r ->
                r.weaveById("para-rejeitadas").replace().to("mock:rejeitadas"));
        contexto.start();
        produtor = contexto.createProducerTemplate();
    }

    @AfterEach
    void parar() throws Exception {
        if (produtor != null) {
            produtor.stop();
        }
        if (contexto != null) {
            contexto.stop();
        }
    }

    MockEndpoint saida() {
        return contexto.getEndpoint("mock:saida", MockEndpoint.class);
    }

    MockEndpoint rejeitadas() {
        return contexto.getEndpoint("mock:rejeitadas", MockEndpoint.class);
    }

    /** Posição válida, como sai do motor (com esquema, versão e idMensagem novos). */
    static EstadoVeiculo posicao() {
        EstadoVeiculo e = new MotorSimulacao(GTFS, "guimabus", 1, 300, 6).ciclo().get(0);
        e.setInstante(System.currentTimeMillis() / 1000);
        return e;
    }

    void enviar(Object corpo) throws Exception {
        produtor.sendBody("direct:entrada", corpo instanceof String s ? s : JSON.writeValueAsString(corpo));
    }

    Rejeicao rejeicao(int i) throws Exception {
        return JSON.readValue(rejeitadas().getExchanges().get(i).getMessage().getBody(String.class), Rejeicao.class);
    }
}
