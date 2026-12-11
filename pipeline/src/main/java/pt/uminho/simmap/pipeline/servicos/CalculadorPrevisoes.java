package pt.uminho.simmap.pipeline.servicos;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.model.Previsao;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio.PassagemParagem;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** Issue #5: projeção na forma, ordem das paragens e ETA com atraso. */
@Component
public class CalculadorPrevisoes {
    private static final double EPS = 1e-6;
    private static final double AMBIGUIDADE_M = 3;
    private final GtfsRepositorio gtfs;
    private final int quantas;
    private final Map<String,List<ParagemNaForma>> cache = new ConcurrentHashMap<>();
    private record Projecao(double progresso, double erro) {}
    private record ParagemNaForma(PassagemParagem passagem, double progresso) {}

    public CalculadorPrevisoes(GtfsRepositorio gtfs, @Value("${simmap.previsoes-por-veiculo:3}") int quantas) {
        this.gtfs = gtfs;
        this.quantas = quantas;
    }

    public EstadoVeiculo enriquecer(EstadoVeiculo e) {
        List<Previsao> previsoes = new ArrayList<>();
        e.setPrevisoes(previsoes);
        if (e.getViagem() == null || quantas <= 0) return e;
        var viagem=gtfs.viagem(e.getViagem());
        if (viagem==null) return e;
        var forma=gtfs.forma(viagem.forma());
        if (forma.size()<2) return e;
        Double p=e.getProgressoForma();
        if (p==null || !Double.isFinite(p) || p<0 || p>forma.size()-1) {
            if (e.getLatitude() == null || e.getLongitude() == null) return e;
            var proj=projetar(forma,e.getLatitude(),e.getLongitude(),0,true);
            if (proj==null) return e;
            p=proj.progresso();
        }
        var paragens=cache.computeIfAbsent(viagem.id(),id->mapear(id,forma));
        if (paragens.isEmpty()) return e;
        double horarioAtual=horarioInterpolado(paragens,p,forma);
        long ultima=e.getInstante();
        for (var item:paragens) {
            if (item.progresso()<=p+EPS) continue;
            var parada=item.passagem();
            long eta=e.getInstante()+Math.max(0,Math.round(parada.chegadaSegundos()-horarioAtual+e.getAtraso()));
            eta=Math.max(ultima,eta);
            previsoes.add(new Previsao(parada.paragem(),parada.sequencia(),eta));
            ultima=eta;
            if (previsoes.size()>=quantas) break;
        }
        return e;
    }

    // Ordenação monotónica: a última ocorrência de uma paragem circular não volta ao início.
    private List<ParagemNaForma> mapear(String viagem,List<double[]> forma) {
        List<ParagemNaForma> result=new ArrayList<>();
        double min=0;
        for (var parada:gtfs.horario(viagem)) {
            var coord=gtfs.paragem(parada.paragem());
            if (coord==null) return List.of();
            var proj=projetar(forma,coord[0],coord[1],min,false);
            if (proj==null) return List.of();
            result.add(new ParagemNaForma(parada,proj.progresso()));
            min=proj.progresso()+EPS;
        }
        return List.copyOf(result);
    }

    private static double horarioInterpolado(List<ParagemNaForma> paragens,double p,List<double[]> forma) {
        var anterior=paragens.get(0);
        if (p<=anterior.progresso()) return anterior.passagem().chegadaSegundos();
        for(int i=1;i<paragens.size();i++) {
            var seguinte=paragens.get(i);
            if (p<=seguinte.progresso()) {
                double d=distanciaForma(forma,anterior.progresso(),seguinte.progresso());
                double frac=d<=EPS?0:distanciaForma(forma,anterior.progresso(),p)/d;
                return anterior.passagem().chegadaSegundos()+frac*(seguinte.passagem().chegadaSegundos()-anterior.passagem().chegadaSegundos());
            }
            anterior=seguinte;
        }
        return anterior.passagem().chegadaSegundos();
    }

    private static double distanciaForma(List<double[]> forma,double inicio,double fim) {
        double total=0;
        for(int i=(int)Math.floor(inicio); i<forma.size()-1 && i<fim;i++) {
            double a=Math.max(i,inicio),b=Math.min(i+1,fim);
            var x=forma.get(i); var y=forma.get(i+1);
            total+=Math.max(0,b-a)*GtfsRepositorio.distancia(x[0],x[1],y[0],y[1]);
        }
        return total;
    }

    /** Projeta em segmentos, não apenas em vértices. Sem progresso conhecido, evita adivinhar em cruzamentos. */
    private static Projecao projetar(List<double[]> forma,double lat,double lon,double min,boolean rejeitarAmbigua) {
        if(!Double.isFinite(lat)||!Double.isFinite(lon)||min>forma.size()-1) return null;
        List<Projecao> candidatos=new ArrayList<>();
        double escala=Math.cos(Math.toRadians(lat));
        for(int i=(int)Math.floor(min);i<forma.size()-1;i++) {
            var a=forma.get(i); var b=forma.get(i+1);
            double dx=(b[1]-a[1])*escala,dy=b[0]-a[0];
            double den=dx*dx+dy*dy;
            double t=den==0?0:(((lon-a[1])*escala)*dx+(lat-a[0])*dy)/den;
            t=Math.max(Math.max(0,min-i),Math.min(1,t));
            double erro=GtfsRepositorio.distancia(lat,lon,a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]));
            candidatos.add(new Projecao(i+t,erro));
        }
        if(candidatos.isEmpty()) return null;
        var melhor=candidatos.stream().min(java.util.Comparator.comparingDouble(Projecao::erro).thenComparingDouble(Projecao::progresso)).orElseThrow();
        if(rejeitarAmbigua) for(var c:candidatos) {
            if(c.erro()<=melhor.erro()+AMBIGUIDADE_M && distanciaForma(forma,Math.min(c.progresso(),melhor.progresso()),Math.max(c.progresso(),melhor.progresso()))>30) return null;
        }
        return melhor;
    }
}
