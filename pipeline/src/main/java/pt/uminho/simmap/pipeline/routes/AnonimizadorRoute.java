package pt.uminho.simmap.pipeline.routes;

import org.apache.camel.LoggingLevel;
import org.apache.camel.component.kafka.KafkaConstants;
import org.apache.camel.model.dataformat.JsonLibrary;
import org.springframework.stereotype.Component;

import pt.uminho.simmap.pipeline.Rotas;
import pt.uminho.simmap.pipeline.Topicos;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

/**
 * Filtro "anonimizador" (teste de recombinação do M3): troca o identificador de cada veículo por um
 * pseudónimo estável (A + 6 carateres do SHA-256), para publicar dados abertos sem expor a frota.
 *
 * Insere-se entre o gestor de fontes e o calculador só por configuração, sem alterar nenhuma das duas
 * rotas: SIMMAP_ANONIMIZADOR=true e SIMMAP_ENTRADA_CALCULADOR=posicoes.anonimizadas. Desligado por omissão.
 */
@Component
public class AnonimizadorRoute extends FiltroBase {

    public static final String ID = "anonimizador";

    @Override
    public void configure() {
        boolean ligado = Boolean.parseBoolean(getContext().getPropertiesComponent()
                .resolveProperty("simmap.anonimizador.ativo").orElse("false"));

        lerSemRepetidas(filtro("{{simmap.entradas.anonimizador:posicoes.normalizadas}}", "anonimizador", ID)
                        .autoStartup(ligado && Rotas.ativa(getContext(), ID)), ID)
                .process(ex -> {
                    EstadoVeiculo e = ex.getIn().getBody(EstadoVeiculo.class);
                    e.setVeiculo(pseudonimo(e.getVeiculo()));
                })
                .setHeader(KafkaConstants.KEY, simple("${body.chave()}"))
                .log(LoggingLevel.INFO, RASTREIO,
                        "id=${body.idMensagem} veiculo=${body.veiculo} anonimizada em " + ID + " -> posicoes.anonimizadas")
                .marshal().json(JsonLibrary.Jackson)
                .convertBodyTo(String.class)
                .to(Topicos.kafka("{{simmap.topicos.posicoes-anonimizadas:posicoes.anonimizadas}}")).id("para-anonimizadas");
    }

    static String pseudonimo(String veiculo) throws Exception {
        byte[] h = MessageDigest.getInstance("SHA-256").digest(veiculo.getBytes(StandardCharsets.UTF_8));
        return "A" + HexFormat.of().formatHex(h).substring(0, 6).toUpperCase();
    }
}
