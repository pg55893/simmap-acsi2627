package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.CalculadorPrevisoes;

/** Filtro "calculador de atrasos e previsões" (P3): posicoes.normalizadas → estado.enriquecido. */
@Component
public class CalculadorRoute extends RouteBuilder {

    private final CalculadorPrevisoes calculador;

    public CalculadorRoute(CalculadorPrevisoes calculador) {
        this.calculador = calculador;
    }

    @Override
    public void configure() {
        from(Topicos.kafka(Topicos.POSICOES_NORMALIZADAS) + "?groupId=calculador")
                .routeId("calculador-previsoes")
                .unmarshal().json(JsonLibrary.Jackson, EstadoVeiculo.class)
                .process(ex -> ex.getIn().setBody(calculador.enriquecer(ex.getIn().getBody(EstadoVeiculo.class))))
                .marshal().json(JsonLibrary.Jackson)
                .convertBodyTo(String.class)
                .to(Topicos.kafka(Topicos.ESTADO_ENRIQUECIDO));
    }
}
