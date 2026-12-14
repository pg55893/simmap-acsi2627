package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.LoggingLevel;
import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.CalculadorPrevisoes;

/**
 * Filtro "calculador de atrasos e previsões" (P3): posicoes.normalizadas → estado.enriquecido
 * (Content Enricher). Não guarda estado entre mensagens, por isso corre em várias réplicas no mesmo
 * grupo de consumidores (serviço calculador do docker-compose): cada réplica fica com uma ou mais
 * das 3 partições do tópico.
 */
@Component
public class CalculadorRoute extends FiltroBase {

    public static final String ID = "calculador-previsoes";

    private final CalculadorPrevisoes calculador;

    public CalculadorRoute(CalculadorPrevisoes calculador) {
        this.calculador = calculador;
    }

    @Override
    public void configure() {
        lerSemRepetidas(filtro(Topicos.ENTRADA_CALCULADOR, "calculador", ID), ID)
                .process(ex -> ex.getIn().setBody(calculador.enriquecer(ex.getIn().getBody(EstadoVeiculo.class))))
                .setHeader(KafkaConstants.KEY, simple("${body.chave()}"))
                .log(LoggingLevel.INFO, RASTREIO,
                        "id=${body.idMensagem} veiculo=${body.veiculo} atraso=${body.atraso} enriquecida em " + ID
                                + " -> estado.enriquecido")
                .marshal().json(JsonLibrary.Jackson)
                .convertBodyTo(String.class)
                .to(Topicos.kafka(Topicos.ESTADO_ENRIQUECIDO)).id("para-enriquecido");
    }
}
