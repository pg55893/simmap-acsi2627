package pt.uminho.simmap.pipeline.servicos;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.model.Previsao;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Último estado publicado (DC03, M03), lido pela API e pelo feed GTFS-RT.
 * Chaves Redis documentadas em docs/contratos.md.
 */
@Component
public class UltimoEstadoRepositorio {

    private final StringRedisTemplate redis;
    private final ObjectMapper json = new ObjectMapper();

    public UltimoEstadoRepositorio(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void guardar(EstadoVeiculo e) throws JsonProcessingException {
        String rede = e.getRede();
        redis.opsForHash().put("estado:" + rede, e.getVeiculo(), json.writeValueAsString(e));
        redis.opsForValue().set("ciclo:" + rede, Long.toString(e.getInstante()));
        for (Previsao p : e.getPrevisoes()) {
            Map<String, Object> v = new LinkedHashMap<>();
            v.put("veiculo", e.getVeiculo());
            v.put("linha", e.getLinha());
            v.put("viagem", e.getViagem());
            v.put("chegadaPrevista", p.getChegadaPrevista());
            v.put("atraso", e.getAtraso());
            v.put("instante", e.getInstante());
            redis.opsForHash().put("previsoes:" + rede + ":" + p.getParagem(), e.getVeiculo(), json.writeValueAsString(v));
        }
    }
}
