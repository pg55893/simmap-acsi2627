package pt.uminho.simmap.pipeline.servicos;

import com.google.transit.realtime.GtfsRealtime;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

@Component
public class ConversorGtfsRt {

    private final GtfsRepositorio gtfs;

    public ConversorGtfsRt(GtfsRepositorio gtfs) {
        this.gtfs = gtfs;
    }

    public List<EstadoVeiculo> converter(byte[] dados, String rede, long agora)
            throws IOException {
        var feed = GtfsRealtime.FeedMessage.parseFrom(dados);
        var cabecalho = feed.getHeader();

        if (cabecalho.getIncrementality()
                != GtfsRealtime.FeedHeader.Incrementality.FULL_DATASET) {
            throw new IOException("Feed incremental não suportado");
        }

        List<EstadoVeiculo> estados = new ArrayList<>();

        for (var entidade : feed.getEntityList()) {
            if (entidade.getIsDeleted() || !entidade.hasVehicle()) {
                continue;
            }

            var veiculo = entidade.getVehicle();
            if (!veiculo.hasVehicle() || !veiculo.hasTrip() || !veiculo.hasPosition()) {
                continue;
            }

            String idVeiculo = veiculo.getVehicle().getId();
            var viagem = gtfs.viagem(veiculo.getTrip().getTripId());
            if (idVeiculo.isBlank() || viagem == null) {
                continue;
            }

            double latitude = veiculo.getPosition().getLatitude();
            double longitude = veiculo.getPosition().getLongitude();
            if (!Double.isFinite(latitude) || !Double.isFinite(longitude)
                    || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) {
                continue;
            }

            long instante = veiculo.hasTimestamp()
                    ? veiculo.getTimestamp()
                    : cabecalho.getTimestamp();
            if (instante < agora - 120 || instante > agora + 60) {
                continue;
            }

            var estado = new EstadoVeiculo();
            estado.setRede(rede);
            estado.setVeiculo(idVeiculo);
            estado.setViagem(viagem.id());
            estado.setLinha(viagem.linha());
            estado.setLatitude(latitude);
            estado.setLongitude(longitude);
            estado.setInstante(instante);
            estado.setOrigem("real");
            estado.setAtraso(0);
            estados.add(estado.carimbar());
        }

        return estados;
    }
}