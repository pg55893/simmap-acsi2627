package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.LoggingLevel;
import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Rotas;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.FonteAtiva;
import pt.uminho.simmap.pipeline.simulacao.CenarioRepositorio;
import pt.uminho.simmap.pipeline.simulacao.MotorSimulacao;

/**
 * Publica um ciclo de posições simuladas quando a rede usa a fonte simulada.
 * O cenário e a fonte ativa são consultados em cada ciclo.
 */
@Component
public class MotorSimulacaoRoute extends RouteBuilder {

    private final MotorSimulacao motor;
    private final CenarioRepositorio cenarios;
    private final FonteAtiva fontes;

    public MotorSimulacaoRoute(MotorSimulacao motor, CenarioRepositorio cenarios,
                              FonteAtiva fontes) {
        this.motor = motor;
        this.cenarios = cenarios;
        this.fontes = fontes;
    }

    @Override
    public void configure() {
        from("timer:motor-simulacao?period={{simmap.ciclo-ms}}&delay=2000")
                .routeId("motor-simulacao")
                .autoStartup(Rotas.ativa(getContext(), "motor-simulacao"))
                .filter(ex -> !fontes.real(motor.rede()))
                    .process(ex -> ex.getIn().setBody(motor.ciclo(cenarios.ativo(motor.rede()))))
                    .split(body())
                        .setHeader(KafkaConstants.KEY, simple("${body.chave()}"))
                        .log(LoggingLevel.INFO, FiltroBase.RASTREIO,
                                "id=${body.idMensagem} veiculo=${body.veiculo} criada em motor-simulacao -> posicoes.brutas")
                        .marshal().json(JsonLibrary.Jackson)
                        .convertBodyTo(String.class)
                        .to(Topicos.kafka(Topicos.POSICOES_BRUTAS))
                    .end()
                    .log("ciclo de simulação publicado em posicoes.brutas")
                .end();
    }
}