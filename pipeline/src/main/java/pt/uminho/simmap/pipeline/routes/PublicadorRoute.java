package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.LoggingLevel;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.UltimoEstadoRepositorio;

/**
 * Filtro "publicador" (P5): grava o último estado em Redis, de onde a API serve o feed GTFS-RT
 * e a API REST (DC03). Grupo de consumidores próprio: recebe todas as mensagens, tal como o gravador.
 * Uma posição mais antiga do que a última publicada para o mesmo veículo (fora de ordem) é descartada
 * e fica no log: o feed nunca recua no tempo.
 */
@Component
public class PublicadorRoute extends FiltroBase {

    public static final String ID = "publicador";

    private final UltimoEstadoRepositorio ultimoEstado;

    public PublicadorRoute(UltimoEstadoRepositorio ultimoEstado) {
        this.ultimoEstado = ultimoEstado;
    }

    @Override
    public void configure() {
        lerSemRepetidas(filtro(Topicos.ENTRADA_PUBLICADOR, "publicador", ID), ID)
                .process(ex -> ex.setProperty("publicada",
                        ultimoEstado.guardar(ex.getIn().getBody(EstadoVeiculo.class))))
                .choice()
                    .when(exchangeProperty("publicada").isEqualTo(true))
                        .log(LoggingLevel.INFO, RASTREIO,
                                "id=${body.idMensagem} veiculo=${body.veiculo} publicada em Redis (" + ID + ")")
                    .otherwise()
                        .log(LoggingLevel.INFO, RASTREIO,
                                "id=${body.idMensagem} veiculo=${body.veiculo} fora de ordem, descartada em " + ID)
                .end();
    }
}
