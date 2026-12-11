package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.Exchange;
import org.apache.camel.LoggingLevel;
import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao;

/**
 * Filtro gestor de fontes (P6).
 * Valida e normaliza posições simuladas ou reais.
 *
 * Válidas -> posicoes.normalizadas.
 * Inválidas -> posicoes.rejeitadas com motivo (M12).
 */
@Component
public class GestorFontesRoute extends RouteBuilder {

    private final ValidadorPosicao validador;

    public GestorFontesRoute(ValidadorPosicao validador) {
        this.validador = validador;
    }

    @Override
    public void configure() {

        from(Topicos.kafka(Topicos.POSICOES_BRUTAS)
                + "?groupId=gestor-fontes")

                .routeId("gestor-fontes")

                .convertBodyTo(String.class)
                .setProperty("original", body())

                .doTry()

                    .unmarshal()
                    .json(JsonLibrary.Jackson, EstadoVeiculo.class)

                    .process(ex -> ex.getIn().setBody(
                            validador.validar(
                                    ex.getIn().getBody(EstadoVeiculo.class))))

                    .marshal()
                    .json(JsonLibrary.Jackson)

                    .convertBodyTo(String.class)

                    .to(Topicos.kafka(Topicos.POSICOES_NORMALIZADAS))

                .doCatch(Exception.class)

                    .setBody(exchangeProperty("original"))

                    .process(ex -> {
                        Exception erro = ex.getProperty(
                                Exchange.EXCEPTION_CAUGHT,
                                Exception.class);

                        String motivo = erro != null
                                && erro.getMessage() != null
                                ? erro.getMessage()
                                : "mensagem inválida";

                        ex.getIn().setHeader("motivo", motivo);
                    })

                    .log(LoggingLevel.WARN,
                            "mensagem rejeitada: ${header.motivo}")

                    .to(Topicos.kafka(Topicos.POSICOES_REJEITADAS))

                .end();
    }
}
