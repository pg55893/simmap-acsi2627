package pt.uminho.simmap.pipeline.simulacao;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

/**
 * Dados de base da rede lidos dos ficheiros GTFS (data/gtfs/&lt;rede&gt;).
 * Protótipo: lê os ficheiros diretamente. A issue "Importador GTFS → PostGIS"
 * (DC10)
 * passa estes dados para a base de dados.
 */
@Component
public class GtfsRepositorio {

    private static final Logger LOG = LoggerFactory.getLogger(GtfsRepositorio.class);

    public record Viagem(String id, String linha, String forma) {
    }

    public record PassagemParagem(String paragem, int sequencia, int chegadaSegundos) {
    }

    /** Linha (routes.txt): nome curto (ex.: "003") e cor em hexadecimal sem '#'. */
    public record Linha(String id, String nomeCurto, String nome, String cor) {
    }

    private final Map<String, Viagem> viagens = new LinkedHashMap<>();
    private final Map<String, List<double[]>> formas = new HashMap<>();
    private final Map<String, List<PassagemParagem>> horarios = new HashMap<>();
    private final Map<String, double[]> paragens = new HashMap<>();
    private final Map<String, Linha> linhas = new HashMap<>();

    private double latitudeMin = Double.POSITIVE_INFINITY;

    private double latitudeMax = Double.NEGATIVE_INFINITY;

    private double longitudeMin = Double.POSITIVE_INFINITY;

    private double longitudeMax = Double.NEGATIVE_INFINITY;

    @Autowired
    public GtfsRepositorio(@Value("${simmap.gtfs-dir}") String gtfsDir,
            @Value("${simmap.rede}") String rede) throws IOException {
        this(Path.of(gtfsDir, rede));
    }

    public GtfsRepositorio(Path pasta) throws IOException {
        carregar(pasta);
    }

    private void carregar(Path pasta) throws IOException {
        Map<String, List<double[]>> pontos = new HashMap<>();
        Map<String, List<int[]>> ordem = new HashMap<>();
        ler(pasta.resolve("shapes.txt"), c -> {
            String id = c.get("shape_id");
            pontos.computeIfAbsent(id, k -> new ArrayList<>()).add(new double[] {
                    Double.parseDouble(c.get("shape_pt_lat")),
                    Double.parseDouble(c.get("shape_pt_lon")),
                    Double.parseDouble(c.get("shape_pt_sequence")) });
        });
        pontos.forEach((id, lista) -> {
            lista.sort(Comparator.comparingDouble(p -> p[2]));
            formas.put(id, lista);
        });

        ler(pasta.resolve("routes.txt"), c -> linhas.put(c.get("route_id"), new Linha(
                c.get("route_id"), c.get("route_short_name"), c.get("route_long_name"), c.get("route_color"))));

        ler(pasta.resolve("stops.txt"), c -> paragens.put(c.get("stop_id"), new double[] {
                Double.parseDouble(c.get("stop_lat")), Double.parseDouble(c.get("stop_lon")) }));

        ler(pasta.resolve("stop_times.txt"), c -> horarios
                .computeIfAbsent(c.get("trip_id"), k -> new ArrayList<>())
                .add(new PassagemParagem(c.get("stop_id"),
                        Integer.parseInt(c.get("stop_sequence")),
                        segundos(c.get("arrival_time")))));
        horarios.values().forEach(l -> l.sort(Comparator.comparingInt(PassagemParagem::sequencia)));

        ler(pasta.resolve("trips.txt"), c -> {
            String forma = c.get("shape_id");
            String id = c.get("trip_id");
            if (forma != null && formas.containsKey(forma) && horarios.containsKey(id)) {
                viagens.put(id, new Viagem(id, c.get("route_id"), forma));
            }
        });
        calcularLimitesRede();
        LOG.info("GTFS carregado de {}: {} viagens, {} formas, {} paragens",
                pasta, viagens.size(), formas.size(), paragens.size());
    }

    public List<Viagem> viagens() {
        return List.copyOf(viagens.values());
    }

    private void calcularLimitesRede() {

        for (List<double[]> pontos : formas.values()) {

            for (double[] ponto : pontos) {

                atualizarLimites(ponto[0], ponto[1]);

            }

        }

        for (double[] ponto : paragens.values()) {

            atualizarLimites(ponto[0], ponto[1]);

        }

    }

    private void atualizarLimites(double latitude, double longitude) {

        latitudeMin = Math.min(latitudeMin, latitude);

        latitudeMax = Math.max(latitudeMax, latitude);

        longitudeMin = Math.min(longitudeMin, longitude);

        longitudeMax = Math.max(longitudeMax, longitude);

    }

    public boolean dentroDaRede(double latitude, double longitude) {

        return latitude >= latitudeMin

                && latitude <= latitudeMax

                && longitude >= longitudeMin

                && longitude <= longitudeMax;

    }

    public Viagem viagem(String id) {
        return viagens.get(id);
    }

    public List<double[]> forma(String id) {
        return formas.getOrDefault(id, Collections.emptyList());
    }

    public List<PassagemParagem> horario(String viagem) {
        return horarios.getOrDefault(viagem, Collections.emptyList());
    }

    /**
     * Linha pelo route_id; se não existir no GTFS devolve uma linha só com o id.
     */
    public Linha linha(String id) {
        return linhas.getOrDefault(id, new Linha(id, id, id, null));
    }

    public double[] paragem(String id) {
        return paragens.get(id);
    }

    static int segundos(String hhmmss) {
        String[] p = hhmmss.trim().split(":");
        return Integer.parseInt(p[0]) * 3600 + Integer.parseInt(p[1]) * 60 + Integer.parseInt(p[2]);
    }

    /** Distância em metros (haversine). */
    public static double distancia(double lat1, double lon1, double lat2, double lon2) {
        double r = 6_371_000;
        double dLat = Math.toRadians(lat2 - lat1);
        double dLon = Math.toRadians(lon2 - lon1);
        double a = Math.pow(Math.sin(dLat / 2), 2)
                + Math.cos(Math.toRadians(lat1)) * Math.cos(Math.toRadians(lat2)) * Math.pow(Math.sin(dLon / 2), 2);
        return 2 * r * Math.asin(Math.sqrt(a));
    }

    // ---- leitura CSV mínima (suporta campos entre aspas) ----

    private static void ler(Path ficheiro, Consumer<Map<String, String>> linha) throws IOException {
        try (BufferedReader in = Files.newBufferedReader(ficheiro, StandardCharsets.UTF_8)) {
            String cab = in.readLine();
            if (cab == null) {
                return;
            }
            List<String> colunas = separar(cab.replace("﻿", ""));
            String s;
            while ((s = in.readLine()) != null) {
                if (s.isBlank()) {
                    continue;
                }
                List<String> valores = separar(s);
                Map<String, String> m = new HashMap<>();
                for (int i = 0; i < colunas.size() && i < valores.size(); i++) {
                    m.put(colunas.get(i).trim(), valores.get(i));
                }
                linha.accept(m);
            }
        }
    }

    static List<String> separar(String s) {
        List<String> out = new ArrayList<>();
        StringBuilder atual = new StringBuilder();
        boolean aspas = false;
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch == '"') {
                if (aspas && i + 1 < s.length() && s.charAt(i + 1) == '"') {
                    atual.append('"');
                    i++;
                } else {
                    aspas = !aspas;
                }
            } else if (ch == ',' && !aspas) {
                out.add(atual.toString());
                atual.setLength(0);
            } else {
                atual.append(ch);
            }
        }
        out.add(atual.toString());
        return out;
    }
}
