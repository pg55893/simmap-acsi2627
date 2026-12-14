package pt.uminho.simmap.pipeline;

/**
 * Pipes do pipeline (DC01). Os nomes dos tópicos estão no application.yml (simmap.topicos.*) e podem
 * mudar-se por variável de ambiente sem tocar no código; aqui ficam só as chaves, com o valor por omissão.
 *
 * Cada filtro lê o seu tópico de entrada de uma chave própria (simmap.entradas.*). Por omissão é o pipe
 * do M2, mas pode apontar-se para outro tópico para inserir um filtro novo entre dois existentes sem
 * alterar nenhum deles (propriedade 5 do padrão: pipeline recombinável).
 *
 * Chave das mensagens: rede/veículo (DC04 revista no M3). O Kafka só garante a ordem dentro de uma
 * partição; com esta chave as posições de cada veículo chegam por ordem e as 3 partições repartem a
 * carga entre as réplicas do calculador.
 */
public final class Topicos {
    public static final String POSICOES_BRUTAS = "{{simmap.topicos.posicoes-brutas:posicoes.brutas}}";
    public static final String POSICOES_NORMALIZADAS = "{{simmap.topicos.posicoes-normalizadas:posicoes.normalizadas}}";
    public static final String ESTADO_ENRIQUECIDO = "{{simmap.topicos.estado-enriquecido:estado.enriquecido}}";
    /** Mensagens rejeitadas por qualquer filtro, no formato Rejeicao v1 (M12, Dead Letter Channel). */
    public static final String POSICOES_REJEITADAS = "{{simmap.topicos.posicoes-rejeitadas:posicoes.rejeitadas}}";

    /** Tópico de entrada de cada filtro (por omissão, o pipe do M2). */
    public static final String ENTRADA_GESTOR = "{{simmap.entradas.gestor-fontes:posicoes.brutas}}";
    public static final String ENTRADA_CALCULADOR = "{{simmap.entradas.calculador:posicoes.normalizadas}}";
    public static final String ENTRADA_PUBLICADOR = "{{simmap.entradas.publicador:estado.enriquecido}}";
    public static final String ENTRADA_GRAVADOR = "{{simmap.entradas.gravador:estado.enriquecido}}";
    public static final String ENTRADA_INDICADORES = "{{simmap.entradas.indicadores:estado.enriquecido}}";

    private Topicos() {
    }

    public static String kafka(String topico) {
        return "kafka:" + topico;
    }
}
