package pt.uminho.simmap.pipeline.servicos;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

@Component
public class ConectorFeedExterno {

    private static final Logger LOG = LoggerFactory.getLogger(ConectorFeedExterno.class);
    private static final int LIMITE_FEED_BYTES = 10_000_000;

    private final FonteAtiva fontes;
    private final ConversorGtfsRt conversor;
    private final String rede;
    private final String url;

    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(4))
            .build();

    private final CircuitBreaker circuito = CircuitBreaker.of(
            "feed-externo",
            CircuitBreakerConfig.custom()
                    .slidingWindowSize(4)
                    .minimumNumberOfCalls(2)
                    .failureRateThreshold(50)
                    .waitDurationInOpenState(Duration.ofSeconds(30))
                    .permittedNumberOfCallsInHalfOpenState(1)
                    .build()
    );

    public ConectorFeedExterno(
            FonteAtiva fontes,
            ConversorGtfsRt conversor,
            @Value("${simmap.rede}") String rede,
            @Value("${simmap.fonte-real.url:}") String url
    ) {
        this.fontes = fontes;
        this.conversor = conversor;
        this.rede = rede;
        this.url = url;

        circuito.getEventPublisher().onStateTransition(evento ->
                LOG.info("Feed da rede {}: {}", rede, evento.getStateTransition()));
    }

    public List<EstadoVeiculo> ciclo() {
        if (!fontes.real(rede)) {
            circuito.reset();
            fontes.estado(rede, circuito.getState().name(), null);
            return List.of();
        }

        List<EstadoVeiculo> estados;
        try {
            estados = circuito.executeCallable(this::lerFeed);
        } catch (Exception erro) {
            if (erro instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            String alerta = "Fonte real indisponível: " + erro.getClass().getSimpleName();
            LOG.warn("{} na rede {} (circuito {})", alerta, rede, circuito.getState());
            fontes.estado(rede, circuito.getState().name(), alerta);
            return List.of();
        }

        fontes.estado(rede, circuito.getState().name(), null);
        return fontes.real(rede) ? estados : List.of();
    }

    private List<EstadoVeiculo> lerFeed() throws IOException, InterruptedException {
        if (url.isBlank()) {
            throw new IOException("URL do feed em falta");
        }

        URI endereco = URI.create(url);
        if (!"http".equalsIgnoreCase(endereco.getScheme())
                && !"https".equalsIgnoreCase(endereco.getScheme())) {
            throw new IOException("O URL do feed deve usar HTTP ou HTTPS");
        }

        HttpRequest pedido = HttpRequest.newBuilder(endereco)
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

        HttpResponse<byte[]> resposta = http.send(pedido, HttpResponse.BodyHandlers.ofByteArray());
        if (resposta.statusCode() != 200) {
            throw new IOException("O feed respondeu com HTTP " + resposta.statusCode());
        }

        byte[] dados = resposta.body();
        if (dados.length > LIMITE_FEED_BYTES) {
            throw new IOException("Feed acima do limite de tamanho");
        }

        return conversor.converter(dados, rede, Instant.now().getEpochSecond());
    }
}