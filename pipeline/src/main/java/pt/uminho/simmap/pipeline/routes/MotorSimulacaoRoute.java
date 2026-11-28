package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.simulacao.CenarioRepositorio;
import pt.uminho.simmap.pipeline.simulacao.MotorSimulacao;

/**
 * Fonte de dados simulada: um ciclo a cada simmap.ciclo-ms (RNF13), um estado por veículo → posicoes.brutas.
 * O cenário ativo é lido em cada ciclo (P2), por isso uma mudança tem efeito no ciclo seguinte.
 */
@Component
public class MotorSimulacaoRoute extends RouteBuilder {

    private final MotorSimulacao motor;
    private final CenarioRepositorio cenarios;

    public MotorSimulacaoRoute(MotorSimulacao motor, CenarioRepositorio cenarios) {
        this.motor = motor;
        this.cenarios = cenarios;
    }

    @Override
    public void configure() {
        from("timer:motor-simulacao?period={{simmap.ciclo-ms}}&delay=2000")
                .routeId("motor-simulacao")
                .process(ex -> ex.getIn().setBody(motor.ciclo(cenarios.ativo(motor.rede()))))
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
