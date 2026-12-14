package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.Rotas;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.indicadores.CalculadorIndicadores;
import pt.uminho.simmap.pipeline.indicadores.IndicadoresRepositorio;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

/**
 * Filtro "calculador de indicadores" (P4). Consome estado.enriquecido com o seu próprio grupo
 * (recebe todas as mensagens, como o publicador e o gravador), publica os indicadores em Redis
 * a cada simmap.indicadores.publicar-ms e grava uma fotografia em PostgreSQL a cada gravar-ms.
 */
@Component
public class CalculadorIndicadoresRoute extends FiltroBase {

    private final CalculadorIndicadores calculador;
    private final IndicadoresRepositorio repositorio;

    public CalculadorIndicadoresRoute(CalculadorIndicadores calculador, IndicadoresRepositorio repositorio) {
        this.calculador = calculador;
        this.repositorio = repositorio;
    }

    @Override
    public void configure() {
        lerSemRepetidas(filtro(Topicos.ENTRADA_INDICADORES, "indicadores", "indicadores-registo"),
                        "indicadores-registo")
                .process(ex -> calculador.registar(ex.getIn().getBody(EstadoVeiculo.class)));

        from("timer:indicadores-publicar?period={{simmap.indicadores.publicar-ms}}&delay=5000")
                .routeId("indicadores-publicar")
                .autoStartup(Rotas.ativa(getContext(), "indicadores-publicar"))
                .process(ex -> {
                    long agora = System.currentTimeMillis() / 1000;
                    for (String rede : calculador.redes()) {
                        repositorio.publicar(calculador.calcular(rede, agora));
                    }
                });

        from("timer:indicadores-gravar?period={{simmap.indicadores.gravar-ms}}&delay={{simmap.indicadores.gravar-ms}}")
                .routeId("indicadores-gravar")
                .autoStartup(Rotas.ativa(getContext(), "indicadores-gravar"))
                .process(ex -> {
                    long agora = System.currentTimeMillis() / 1000;
                    for (String rede : calculador.redes()) {
                        repositorio.gravar(calculador.calcular(rede, agora));
                    }
                })
                .log("indicadores gravados em indicador_linha");
    }
}
