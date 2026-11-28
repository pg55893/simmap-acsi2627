package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.HistoricoRepositorio;

/** Filtro "gravador de histórico" (P3): estado.enriquecido → PostgreSQL/PostGIS. */
@Component
public class GravadorRoute extends RouteBuilder {

    private final HistoricoRepositorio historico;

    public GravadorRoute(HistoricoRepositorio historico) {
        this.historico = historico;
    }

    @Override
    public void configure() {
        from(Topicos.kafka(Topicos.ESTADO_ENRIQUECIDO) + "?groupId=gravador")
                .routeId("gravador-historico")
                .unmarshal().json(JsonLibrary.Jackson, EstadoVeiculo.class)
                .process(ex -> historico.inserir(ex.getIn().getBody(EstadoVeiculo.class)));
    }
}
