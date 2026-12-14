package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.LoggingLevel;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.HistoricoRepositorio;

/** Filtro "gravador de histórico" (P3): estado.enriquecido → PostgreSQL/PostGIS (dono da tabela historico). */
@Component
public class GravadorRoute extends FiltroBase {

    public static final String ID = "gravador-historico";

    private final HistoricoRepositorio historico;

    public GravadorRoute(HistoricoRepositorio historico) {
        this.historico = historico;
    }

    @Override
    public void configure() {
        lerSemRepetidas(filtro(Topicos.ENTRADA_GRAVADOR, "gravador", ID), ID)
                .process(ex -> historico.inserir(ex.getIn().getBody(EstadoVeiculo.class)))
                .log(LoggingLevel.DEBUG, RASTREIO, "id=${body.idMensagem} gravada no histórico (" + ID + ")");
    }
}
