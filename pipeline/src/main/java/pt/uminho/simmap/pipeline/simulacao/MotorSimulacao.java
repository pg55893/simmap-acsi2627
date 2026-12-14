package pt.uminho.simmap.pipeline.simulacao;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;

import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Random;
import java.util.Set;

/**
 * Motor de simulação (P3): em cada ciclo move cada veículo ao longo da forma (shape) da sua viagem
 * e produz um {@link EstadoVeiculo} por veículo, segundo o cenário ativo (P2):
 * número de veículos, velocidade, atraso médio, linhas suspensas e atraso extra por linha.
 */
@Component
public class MotorSimulacao {

    /** Fração da diferença para o atraso-alvo corrigida em cada ciclo. */
    private static final double APROXIMACAO = 0.2;
    private static final int ATRASO_MIN = -60;

    private final GtfsRepositorio gtfs;
    private final String rede;
    private final int veiculosPadrao;
    private final int atrasoMax;
    private final double pontosPorCiclo;
    private final Random aleatorio = new Random(42);
    private final List<Veiculo> frota = new ArrayList<>();
    private int proximoId = 1;

    private static final class Veiculo {
        String id;
        GtfsRepositorio.Viagem viagem;
        List<double[]> forma;
        double posicao;
        int atraso;
    }

    public MotorSimulacao(GtfsRepositorio gtfs,
                          @Value("${simmap.rede}") String rede,
                          @Value("${simmap.veiculos}") int veiculos,
                          @Value("${simmap.atraso-max-s}") int atrasoMax,
                          @Value("${simmap.pontos-por-ciclo}") double pontosPorCiclo) {
        if (gtfs.viagens().isEmpty()) {
            throw new IllegalStateException("GTFS sem viagens com forma: verificar simmap.gtfs-dir");
        }
        this.gtfs = gtfs;
        this.rede = rede;
        this.veiculosPadrao = veiculos;
        this.atrasoMax = atrasoMax;
        this.pontosPorCiclo = pontosPorCiclo;
    }

    public String rede() {
        return rede;
    }

    /** Ciclo com o cenário por omissão. */
    public List<EstadoVeiculo> ciclo() {
        return ciclo(Cenario.padrao());
    }

    /** Um ciclo de simulação: devolve o estado de toda a frota segundo o cenário. */
    public synchronized List<EstadoVeiculo> ciclo(Cenario cenario) {
        ParametrosCenario p = cenario.parametros();
        Set<String> suspensas = new HashSet<>(p.getLinhasSuspensas());
        List<GtfsRepositorio.Viagem> disponiveis = gtfs.viagens().stream()
                .filter(v -> !suspensas.contains(v.linha()))
                .toList();
        if (disponiveis.isEmpty()) {
            frota.clear();
            return List.of();
        }
        ajustarFrota(p.getVeiculos() == null ? veiculosPadrao : Math.max(0, p.getVeiculos()), disponiveis);

        long agora = Instant.now().getEpochSecond();
        List<EstadoVeiculo> estados = new ArrayList<>(frota.size());
        for (Veiculo v : frota) {
            if (suspensas.contains(v.viagem.linha())) {
                novaViagem(v, disponiveis);
            }
            v.posicao += pontosPorCiclo * p.getVelocidade() * (0.6 + aleatorio.nextDouble() * 0.8);
            if (v.posicao >= v.forma.size() - 1) {
                novaViagem(v, disponiveis);
            }
            int alvo = p.getAtrasoMedioS() + p.getAtrasoExtraLinhas().getOrDefault(v.viagem.linha(), 0);
            int variacao = Math.max(0, p.getVariacaoAtrasoS());
            int ruido = variacao == 0 ? 0 : aleatorio.nextInt(2 * variacao + 1) - variacao;
            v.atraso += (int) Math.round((alvo - v.atraso) * APROXIMACAO) + ruido;
            v.atraso = Math.max(ATRASO_MIN, Math.min(atrasoMax, v.atraso));
            estados.add(estado(v, agora));
        }
        return estados;
    }

    private void ajustarFrota(int alvo, List<GtfsRepositorio.Viagem> disponiveis) {
        while (frota.size() < alvo) {
            Veiculo v = new Veiculo();
            v.id = String.format("V%03d", proximoId++);
            novaViagem(v, disponiveis);
            v.posicao = aleatorio.nextDouble() * Math.max(1, v.forma.size() - 1);
            frota.add(v);
        }
        Iterator<Veiculo> it = frota.listIterator(alvo);
        while (it.hasNext()) {
            it.next();
            it.remove();
        }
        if (frota.isEmpty()) {
            proximoId = 1;
        }
    }

    /**
     * Escolhe uma viagem que nenhum outro veículo esteja a fazer: no GTFS-RT cada viagem tem um só veículo
     * (regra E047 do validador). Só repete viagens se houver mais veículos do que viagens disponíveis.
     */
    private void novaViagem(Veiculo v, List<GtfsRepositorio.Viagem> disponiveis) {
        Set<String> emUso = new HashSet<>();
        for (Veiculo outro : frota) {
            if (outro != v && outro.viagem != null) {
                emUso.add(outro.viagem.id());
            }
        }
        List<GtfsRepositorio.Viagem> livres = disponiveis.stream()
                .filter(x -> !emUso.contains(x.id()))
                .toList();
        List<GtfsRepositorio.Viagem> escolha = livres.isEmpty() ? disponiveis : livres;
        v.viagem = escolha.get(aleatorio.nextInt(escolha.size()));
        v.forma = gtfs.forma(v.viagem.forma());
        v.posicao = 0;
    }

    private EstadoVeiculo estado(Veiculo v, long agora) {
        int i = (int) Math.floor(v.posicao);
        int j = Math.min(i + 1, v.forma.size() - 1);
        double f = v.posicao - i;
        double[] a = v.forma.get(i);
        double[] b = v.forma.get(j);

        EstadoVeiculo e = new EstadoVeiculo();
        e.setRede(rede);
        e.setVeiculo(v.id);
        e.setViagem(v.viagem.id());
        e.setLinha(v.viagem.linha());
        e.setLatitude(a[0] + (b[0] - a[0]) * f);
        e.setLongitude(a[1] + (b[1] - a[1]) * f);
        e.setInstante(agora);
        e.setAtraso(v.atraso);
        e.setOrigem("simulado");
        e.setProgressoForma(v.posicao);
        return e.carimbar();
    }
}
