package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.UltimoEstadoRepositorio;

/**
 * Filtro "publicador" (P5): grava o último estado em Redis, de onde a API serve o feed GTFS-RT
 * e a API REST (DC03). Grupo de consumidores próprio: recebe todas as mensagens, tal como o gravador.
 */
@Component
public class PublicadorRoute extends RouteBuilder {

    private final UltimoEstadoRepositorio ultimoEstado;

    public PublicadorRoute(UltimoEstadoRepositorio ultimoEstado) {
        this.ultimoEstado = ultimoEstado;
    }

    @Override
    public void configure() {
        from(Topicos.kafka(Topicos.ESTADO_ENRIQUECIDO) + "?groupId=publicador")
                .routeId("publicador")
                .unmarshal().json(JsonLibrary.Jackson, EstadoVeiculo.class)
                .process(ex -> ultimoEstado.guardar(ex.getIn().getBody(EstadoVeiculo.class)));
    }
}
