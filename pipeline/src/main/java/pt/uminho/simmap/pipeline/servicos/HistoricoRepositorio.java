package pt.uminho.simmap.pipeline.servicos;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

/** Gravador de histórico (P3): guarda cada estado em PostgreSQL/PostGIS (tabela historico_estado). */
@Component
public class HistoricoRepositorio {

    private static final String INSERIR = """
            INSERT INTO historico_estado (rede, veiculo, viagem, linha, instante, atraso, origem, posicao)
            VALUES (?, ?, ?, ?, to_timestamp(?), ?, ?, ST_SetSRID(ST_MakePoint(?, ?), 4326))
            """;

    private final JdbcTemplate jdbc;

    public HistoricoRepositorio(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void inserir(EstadoVeiculo e) {
        jdbc.update(INSERIR, e.getRede(), e.getVeiculo(), e.getViagem(), e.getLinha(), e.getInstante(),
                e.getAtraso(), e.getOrigem(), e.getLongitude(), e.getLatitude());
    }
}
