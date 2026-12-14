package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.LoggingLevel;
import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.ValidadorPosicao;

/**
 * Filtro gestor de fontes (P6, objeto de controlo do 4SRS). Valida e normaliza posições simuladas ou
 * reais (Message Translator + Message Filter).
 *
 * Válidas -> posicoes.normalizadas.
 * Inválidas -> posicoes.rejeitadas, em Rejeicao v1 com o motivo (M12).
 * Repetidas (mesmo idMensagem) -> ignoradas (Idempotent Consumer).
 */
@Component
public class GestorFontesRoute extends FiltroBase {

    public static final String ID = "gestor-fontes";

    private final ValidadorPosicao validador;

    public GestorFontesRoute(ValidadorPosicao validador) {
        this.validador = validador;
    }

    @Override
    public void configure() {

        semRepetidas(
            filtro(Topicos.ENTRADA_GESTOR, "gestor-fontes", ID)
                .convertBodyTo(String.class)
                .setProperty("original", body())

                .doTry()
                    .unmarshal().json(JsonLibrary.Jackson, EstadoVeiculo.class)
                    .process(ex -> ex.getIn().setBody(
                            validador.validar(ex.getIn().getBody(EstadoVeiculo.class))))
                .doCatch(Exception.class)
                    // Mensagem inválida: segue para o canal de rejeitados com o motivo e o componente.
                    .setBody(exchangeProperty("original"))
                    .setProperty(COMPONENTE, constant(ID))
                    .to(REJEITAR)
                    .stop()
                .end(), ID)

            .setHeader(KafkaConstants.KEY, simple("${body.chave()}"))
            .log(LoggingLevel.INFO, RASTREIO,
                    "id=${body.idMensagem} veiculo=${body.veiculo} validada em " + ID + " -> posicoes.normalizadas")
            .marshal().json(JsonLibrary.Jackson)
            .convertBodyTo(String.class)
            .to(Topicos.kafka(Topicos.POSICOES_NORMALIZADAS)).id("para-normalizadas");
    }
}
