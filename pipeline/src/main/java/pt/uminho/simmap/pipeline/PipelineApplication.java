package pt.uminho.simmap.pipeline;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Pipeline de tempo real do SimMAP (padrão Pipes and Filters).
 * Pipes: tópicos Kafka (ver {@link Topicos}). Filtros: uma rota Camel por filtro (pacote routes).
 */
@SpringBootApplication
public class PipelineApplication {
    public static void main(String[] args) {
        SpringApplication.run(PipelineApplication.class, args);
    }
}
