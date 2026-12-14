package pt.uminho.simmap.pipeline;

import org.apache.camel.CamelContext;
import org.apache.camel.support.PatternHelper;

/**
 * Escolha das rotas que arrancam nesta instância (simmap.rotas.incluir e simmap.rotas.excluir, listas
 * separadas por vírgulas, com * como coringa). É o que permite correr a mesma imagem como pipeline
 * completo ou como réplica de um só filtro (o calculador, no docker-compose), e retirar ou acrescentar
 * um filtro só por configuração.
 */
public final class Rotas {

    private Rotas() {
    }

    public static boolean ativa(CamelContext contexto, String routeId) {
        String incluir = propriedade(contexto, "simmap.rotas.incluir", "*");
        String excluir = propriedade(contexto, "simmap.rotas.excluir", "");
        return corresponde(routeId, incluir) && !corresponde(routeId, excluir);
    }

    static boolean corresponde(String routeId, String lista) {
        for (String padrao : lista.split(",")) {
            String p = padrao.trim();
            if (!p.isEmpty() && PatternHelper.matchPattern(routeId, p)) {
                return true;
            }
        }
        return false;
    }

    private static String propriedade(CamelContext contexto, String chave, String omissao) {
        return contexto.getPropertiesComponent().resolveProperty(chave).orElse(omissao);
    }
}
