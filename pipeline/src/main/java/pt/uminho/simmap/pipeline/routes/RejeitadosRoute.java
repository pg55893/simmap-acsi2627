package pt.uminho.simmap.pipeline.routes;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.apache.camel.Exchange;
import org.apache.camel.LoggingLevel;
import org.apache.camel.builder.RouteBuilder;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.Rejeicao;

/**
 * Canal de rejeitados (Dead Letter Channel, M12). Recebe de qualquer filtro a mensagem original e a
 * exceção, monta uma Rejeicao v1 (original, motivo, componente, instante) e publica-a em
 * posicoes.rejeitadas, com a mesma chave Kafka da original. O cabeçalho "motivo" mantém-se para
 * leitura rápida na consola do Kafka.
 */
@Component
public class RejeitadosRoute extends RouteBuilder {

    private static final ObjectMapper JSON = new ObjectMapper();

    @Override
    public void configure() {
        from(FiltroBase.REJEITAR)
                .routeId("rejeitar")
                .process(this::montar)
                .log(LoggingLevel.WARN, FiltroBase.RASTREIO,
                        "id=${exchangeProperty.idRejeitada} rejeitada por ${exchangeProperty.componente}: ${header.motivo}")
                .to(Topicos.kafka(Topicos.POSICOES_REJEITADAS)).id("para-rejeitadas");
    }

    private void montar(Exchange ex) throws Exception {
        Exception erro = ex.getProperty(Exchange.EXCEPTION_CAUGHT, Exception.class);
        String componente = ex.getProperty(FiltroBase.COMPONENTE, String.class);
        if (componente == null) {
            componente = ex.getProperty(Exchange.FAILURE_ROUTE_ID, String.class);
        }
        String original = ex.getIn().getBody(String.class);
        String motivo = motivo(erro);
        String id = idMensagem(original);

        Rejeicao r = new Rejeicao(id, componente, motivo, System.currentTimeMillis() / 1000, original);
        ex.setProperty(FiltroBase.COMPONENTE, componente);
        ex.setProperty("idRejeitada", id);
        ex.getIn().setHeader("motivo", motivo);
        ex.getIn().setBody(JSON.writeValueAsString(r));
    }

    /** Primeira linha da mensagem da exceção (as do Jackson trazem um excerto do JSON nas seguintes). */
    static String motivo(Exception erro) {
        if (erro == null || erro.getMessage() == null || erro.getMessage().isBlank()) {
            return "mensagem inválida";
        }
        String m = erro.getMessage().lines().findFirst().orElse("").trim();
        return m.length() > 300 ? m.substring(0, 300) : m;
    }

    /** idMensagem da original, se for JSON legível; senão fica vazio. */
    static String idMensagem(String original) {
        if (original == null) {
            return null;
        }
        try {
            JsonNode n = JSON.readTree(original);
            return n.hasNonNull("idMensagem") ? n.get("idMensagem").asText() : null;
        } catch (Exception e) {
            return null;
        }
    }
}
