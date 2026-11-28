package pt.uminho.simmap.pipeline.simulacao;

/** Cenário ativo de uma rede. O id 0 é o cenário por omissão, usado quando não há nenhum ativo na base de dados. */
public record Cenario(long id, String nome, ParametrosCenario parametros) {

    public static Cenario padrao() {
        return new Cenario(0, "padrão (configuração)", new ParametrosCenario());
    }
}
