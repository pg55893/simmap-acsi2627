package pt.uminho.simmap.pipeline;

/** Pipes do pipeline (DC01). A chave das mensagens é a rede (DC04: uma partição por rede). */
public final class Topicos {
    public static final String POSICOES_BRUTAS = "posicoes.brutas";
    public static final String POSICOES_NORMALIZADAS = "posicoes.normalizadas";
    public static final String ESTADO_ENRIQUECIDO = "estado.enriquecido";
    /** M12: mensagens rejeitadas pelo gestor de fontes, com o motivo no cabeçalho "motivo". */
    public static final String POSICOES_REJEITADAS = "posicoes.rejeitadas";

    private Topicos() {
    }

    public static String kafka(String topico) {
        return "kafka:" + topico;
    }
}
