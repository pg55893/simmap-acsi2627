package pt.uminho.simmap.pipeline.simulacao;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import java.util.List;

/**
 * Lê o cenário ativo de cada rede (tabela cenario). É consultado em cada ciclo, por isso mudar de cenário
 * tem efeito no ciclo seguinte sem reiniciar o pipeline. Se a base de dados falhar, mantém o último cenário lido.
 */
@Component
public class CenarioRepositorio {

    private static final Logger LOG = LoggerFactory.getLogger(CenarioRepositorio.class);
    private static final String ATIVO = """
            SELECT id, nome, parametros::text AS parametros
            FROM cenario WHERE rede = ? AND ativo
            ORDER BY id LIMIT 1
            """;

    private final JdbcTemplate jdbc;
    private final ObjectMapper json = new ObjectMapper();
    private Cenario ultimo = Cenario.padrao();

    public CenarioRepositorio(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Cenario ativo(String rede) {
        try {
            List<Cenario> lista = jdbc.query(ATIVO, (rs, i) -> new Cenario(
                    rs.getLong("id"), rs.getString("nome"), ler(rs.getString("parametros"))), rede);
            Cenario atual = lista.isEmpty() ? Cenario.padrao() : lista.get(0);
            if (atual.id() != ultimo.id()) {
                LOG.info("Rede {}: cenário ativo passa a '{}'", rede, atual.nome());
            }
            ultimo = atual;
        } catch (RuntimeException e) {
            LOG.warn("Não foi possível ler o cenário da rede {} ({}); mantém-se '{}'", rede, e.getMessage(), ultimo.nome());
        }
        return ultimo;
    }

    ParametrosCenario ler(String texto) {
        try {
            return json.readValue(texto, ParametrosCenario.class);
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException("parâmetros do cenário inválidos: " + e.getOriginalMessage(), e);
        }
    }
}
