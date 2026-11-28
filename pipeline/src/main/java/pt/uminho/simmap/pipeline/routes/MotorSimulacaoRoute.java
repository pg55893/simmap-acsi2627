package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.simulacao.MotorSimulacao;

/** Fonte de dados simulada: um ciclo a cada simmap.ciclo-ms (RNF13), um estado por veículo → posicoes.brutas. */
@Component
public class MotorSimulacaoRoute extends RouteBuilder {

    private final MotorSimulacao motor;

    public MotorSimulacaoRoute(MotorSimulacao motor) {
        this.motor = motor;
    }

    @Override
    public void configure() {
        from("timer:motor-simulacao?period={{simmap.ciclo-ms}}&delay=2000")
                .routeId("motor-simulacao")
                .process(ex -> ex.getIn().setBody(motor.ciclo()))
                .split(body())
                    .process(ex -> ex.getIn().setHeader(KafkaConstants.KEY,
                            ex.getIn().getBody(EstadoVeiculo.class).getRede()))
                    .marshal().json(JsonLibrary.Jackson)
                    .convertBodyTo(String.class)
                    .to(Topicos.kafka(Topicos.POSICOES_BRUTAS))
                .end()
                .log("ciclo de simulação publicado em " + Topicos.POSICOES_BRUTAS);
    }
}
