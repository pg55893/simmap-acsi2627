package pt.uminho.simmap.pipeline.indicadores;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;

/**
 * Destinos dos indicadores: Redis (indicadores:{rede}, lido pela API a cada pedido) e
 * PostgreSQL (tabela indicador_linha, uma linha por linha de autocarro e janela, para o histórico).
 */
@Component
public class IndicadoresRepositorio {

    private static final String INSERIR = """
            INSERT INTO indicador_linha (rede, linha, inicio, fim, observacoes, veiculos, atraso_medio_s, pontualidade_pct)
            VALUES (?, ?, to_timestamp(?), to_timestamp(?), ?, ?, ?, ?)
            """;

    private final StringRedisTemplate redis;
    private final JdbcTemplate jdbc;
    private final ObjectMapper json = new ObjectMapper();

    public IndicadoresRepositorio(StringRedisTemplate redis, JdbcTemplate jdbc) {
        this.redis = redis;
        this.jdbc = jdbc;
    }

    public void publicar(Indicadores i) throws JsonProcessingException {
        redis.opsForValue().set("indicadores:" + i.rede(), json.writeValueAsString(i));
    }

    public void gravar(Indicadores i) {
        if (i.global().observacoes() == 0) {
            return;
        }
        long inicio = i.instante() - i.janelaS();
        List<Object[]> linhas = new ArrayList<>();
        linhas.add(valores(i, i.global(), inicio));
        i.linhas().forEach(l -> linhas.add(valores(i, l, inicio)));
        jdbc.batchUpdate(INSERIR, linhas);
    }

    private static Object[] valores(Indicadores i, IndicadorLinha l, long inicio) {
        return new Object[] {i.rede(), l.linha(), inicio, i.instante(), l.observacoes(), l.veiculos(),
                l.atrasoMedioS(), l.pontualidadePct()};
    }
}
