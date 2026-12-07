package pt.uminho.simmap.pipeline;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import pt.uminho.simmap.pipeline.model.EstadoVeiculo;
import pt.uminho.simmap.pipeline.servicos.CalculadorPrevisoes;
import pt.uminho.simmap.pipeline.simulacao.GtfsRepositorio;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class CalculadorPrevisoesTest {
    @TempDir Path temp;
    private void file(String name,String s) throws Exception { Files.writeString(temp.resolve(name),s); }
    private GtfsRepositorio circular() throws Exception {
        file("shapes.txt","shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\nS,41,-8,0\nS,41,-7.99,1\nS,41.01,-7.99,2\nS,41.01,-8,3\nS,41,-8,4\n");
        file("routes.txt","route_id,route_short_name,route_long_name,route_color\nL,L,L,000000\n");
        file("stops.txt","stop_id,stop_lat,stop_lon\nA,41,-8\nB,41,-7.99\nC,41.01,-7.99\nD,41.01,-8\n");
        file("stop_times.txt","trip_id,stop_id,stop_sequence,arrival_time\nT,A,1,08:00:00\nT,B,2,08:01:00\nT,C,3,08:02:00\nT,D,4,08:03:00\nT,A,5,08:04:00\n");
        file("trips.txt","trip_id,route_id,shape_id\nT,L,S\n");
        return new GtfsRepositorio(temp);
    }
    private EstadoVeiculo estado(String trip,double lat,double lon,Double p,int atraso) {
        var e=new EstadoVeiculo();e.setViagem(trip);e.setLatitude(lat);e.setLongitude(lon);e.setInstante(1000);e.setProgressoForma(p);e.setAtraso(atraso);return e;
    }
    @Test void circularNaoVoltaAoInicio() throws Exception {
        var calc=new CalculadorPrevisoes(circular(),3);
        var e=calc.enriquecer(estado("T",41.005,-8.,3.5,20));
        assertEquals(1,e.getPrevisoes().size()); assertEquals(5,e.getPrevisoes().get(0).getSequencia());
        assertEquals(1050,e.getPrevisoes().get(0).getChegadaPrevista());
    }
    @Test void atrasoPropagaEParagensSeguemOrdem() throws Exception {
        var calc=new CalculadorPrevisoes(circular(),3);
        var normal=calc.enriquecer(estado("T",41,-7.995,0.5,0)).getPrevisoes();
        var atrasado=calc.enriquecer(estado("T",41,-7.995,0.5,45)).getPrevisoes();
        assertEquals(List.of(2,3,4),normal.stream().map(p->p.getSequencia()).toList());
        for(int i=0;i<normal.size();i++) assertEquals(45,atrasado.get(i).getChegadaPrevista()-normal.get(i).getChegadaPrevista());
    }
    @Test void realSemProgressoEmCruzamentoNaoAdivinha() throws Exception {
        assertTrue(new CalculadorPrevisoes(circular(),3).enriquecer(estado("T",41,-8,null,0)).getPrevisoes().isEmpty());
    }
    @Test void usaViagemRealGuimabus() throws Exception {
        var gtfs=new GtfsRepositorio(Path.of("..","data","gtfs","guimabus"));
        var calc=new CalculadorPrevisoes(gtfs,3);
        boolean testou=false;
        for(var v:gtfs.viagens()) {
            var forma=gtfs.forma(v.forma());if(forma.size()<2) continue;
            var p=forma.get(0);
            var a=calc.enriquecer(estado(v.id(),p[0],p[1],0.,0)).getPrevisoes();
            if(a.isEmpty()) continue;
            var b=calc.enriquecer(estado(v.id(),p[0],p[1],0.,60)).getPrevisoes();
            assertEquals(a.size(),b.size());
            for(int i=0;i<a.size();i++) { assertEquals(60,b.get(i).getChegadaPrevista()-a.get(i).getChegadaPrevista());assertTrue(a.get(i).getChegadaPrevista()>=1000); if(i>0) assertTrue(a.get(i).getSequencia()>a.get(i-1).getSequencia()); }
            testou=true;break;
        }
        assertTrue(testou,"Pelo menos uma viagem real deve produzir previsões");
    }
}
