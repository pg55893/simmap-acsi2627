package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.Exchange;
import org.apache.camel.LoggingLevel;
import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.model.ProcessorDefinition;
import org.apache.camel.model.RouteDefinition;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.apache.camel.support.processor.idempotent.MemoryIdempotentRepository;

import pt.uminho.simmap.pipeline.Rotas;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

/**
 * Base dos filtros que consomem um pipe (tópico Kafka). Junta o que todos os filtros fazem da mesma
 * maneira, para que cada rota só descreva a sua transformação:
 * <ul>
 *   <li>arranque condicionado a simmap.rotas.* ({@link Rotas}), para correr réplicas de um só filtro;</li>
 *   <li>Dead Letter Channel: um erro inesperado é tentado mais 2 vezes e, se persistir, a mensagem
 *       original vai para posicoes.rejeitadas no formato Rejeicao v1 (nenhuma mensagem se perde em
 *       silêncio e não há exceções apanhadas sem tratamento);</li>
 *   <li>Idempotent Consumer pelo idMensagem: uma mensagem entregue de novo pelo Kafka (por exemplo,
 *       depois de um reequilíbrio do grupo) é ignorada e fica registada no log;</li>
 *   <li>log de rastreio (logger simmap.rastreio) com o idMensagem em cada passo.</li>
 * </ul>
 */
public abstract class FiltroBase extends RouteBuilder {

    public static final String REJEITAR = "direct:rejeitar";
    public static final String RASTREIO = "simmap.rastreio";
    /** Propriedade da troca com o nome do componente que rejeitou, quando não é a rota que falhou. */
    public static final String COMPONENTE = "componente";

    /** Início de um filtro: consome o tópico de entrada no grupo indicado, com o tratamento de erros comum. */
    protected RouteDefinition filtro(String topicoEntrada, String grupo, String routeId) {
        return from(Topicos.kafka(topicoEntrada) + "?groupId=" + grupo)
                .routeId(routeId)
                .autoStartup(Rotas.ativa(getContext(), routeId))
                .errorHandler(deadLetterChannel(REJEITAR)
                        .useOriginalMessage()
                        .maximumRedeliveries(2)
                        .redeliveryDelay(500)
                        .logExhausted(false));
    }

    /** Lê o EstadoVeiculo e ignora repetições pelo idMensagem (repositório próprio de cada rota). */
    protected ProcessorDefinition<?> lerSemRepetidas(RouteDefinition rota, String routeId) {
        return semRepetidas(rota.unmarshal().json(JsonLibrary.Jackson, EstadoVeiculo.class), routeId);
    }

    /** Idempotent Consumer pelo idMensagem do EstadoVeiculo que está no corpo. */
    protected ProcessorDefinition<?> semRepetidas(ProcessorDefinition<?> rota, String routeId) {
        return rota
                .idempotentConsumer(simple("${body.idMensagem}"),
                        MemoryIdempotentRepository.memoryIdempotentRepository(tamanhoIdempotente()))
                    .skipDuplicate(false)
                    .filter(exchangeProperty(Exchange.DUPLICATE_MESSAGE).isEqualTo(true))
                        .log(LoggingLevel.INFO, RASTREIO,
                                "id=${body.idMensagem} repetida, ignorada em " + routeId)
                        .stop()
                    .end()
                .end();
    }

    protected int tamanhoIdempotente() {
        return getContext().getPropertiesComponent()
                .resolveProperty("simmap.idempotencia.tamanho").map(Integer::parseInt).orElse(10_000);
    }
}
