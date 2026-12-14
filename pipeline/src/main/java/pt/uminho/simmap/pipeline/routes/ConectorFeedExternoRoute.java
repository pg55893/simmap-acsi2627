package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.LoggingLevel;
import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Rotas;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.ConectorFeedExterno;
import pt.uminho.simmap.pipeline.servicos.FonteAtiva;

@Component
public class ConectorFeedExternoRoute extends RouteBuilder {

    private final ConectorFeedExterno conector;
    private final FonteAtiva fontes;

    public ConectorFeedExternoRoute(ConectorFeedExterno conector, FonteAtiva fontes) {
        this.conector = conector;
        this.fontes = fontes;
    }

    @Override
    public void configure() {
        from("timer:fonte-real?period={{simmap.fonte-real.periodo-ms}}&delay=3000")
                .routeId("conector-feed-externo")
                .autoStartup(Rotas.ativa(getContext(), "conector-feed-externo"))
                .process(exchange -> exchange.getIn().setBody(conector.ciclo()))
                .split(body())
                    .filter(exchange -> {
                        EstadoVeiculo estado = exchange.getIn().getBody(EstadoVeiculo.class);
                        return fontes.real(estado.getRede());
                    })
                        .setHeader(KafkaConstants.KEY, simple("${body.chave()}"))
                        .log(LoggingLevel.INFO, FiltroBase.RASTREIO,
                                "id=${body.idMensagem} veiculo=${body.veiculo} criada em conector-feed-externo -> posicoes.brutas")
                        .marshal().json(JsonLibrary.Jackson)
                        .convertBodyTo(String.class)
                        .to(Topicos.kafka(Topicos.POSICOES_BRUTAS))
                    .end()
                .end();
    }
}