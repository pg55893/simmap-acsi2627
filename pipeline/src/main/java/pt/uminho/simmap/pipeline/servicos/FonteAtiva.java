package pt.uminho.simmap.pipeline.servicos;

import java.util.Objects;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
public class FonteAtiva {

    private final StringRedisTemplate redis;

    public FonteAtiva(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean real(String rede) {
        String fonte = redis.opsForValue().get("fonte:" + rede);
        return "real".equals(fonte);
    }

    public void estado(String rede, String circuito, String alerta) {
        redis.opsForValue().set(
        "fonte:circuito:" + rede,
        Objects.requireNonNull(circuito, "O estado do circuito é obrigatório")
);

        String chaveAlerta = "fonte:alerta:" + rede;
        if (alerta == null) {
            redis.delete(chaveAlerta);
        } else {
            redis.opsForValue().set(chaveAlerta, alerta);
        }
    }
}