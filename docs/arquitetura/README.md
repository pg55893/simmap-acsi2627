# Diagramas do protótipo (relatório M3)

| Ficheiro | Figura no relatório | Secção |
|---|---|---|
| `instalacao-prototipo.puml` / `.png` | Figura 48 · Diagrama de instalação do protótipo (M3) | Visão Física |
| `organizacao-codigo.puml` / `.png` | Figura 50 · Organização do código do protótipo em módulos e pacotes | Visão do Desenvolvimento |

Gerados com PlantUML a partir do `docker-compose.yml` e do código. Para voltar a gerar:

```bash
java -jar plantuml.jar -tpng -Sdpi=150 docs/arquitetura/*.puml
```

Quem mudar os contentores ou os pacotes atualiza o `.puml` no mesmo pull request.

## Visão do processo no protótipo (issue #25)

Diagramas do Marcelo (originais em Visual Paradigm), com os nomes reais das rotas Camel, dos tópicos e dos grupos de consumidores; figuras 47 a 49 do relatório.

| Ficheiro | Conteúdo |
|---|---|
| `processo/c1-ciclo-atualizacao.puml` | Sequência do cenário C1: ciclo de simulação até ao Redis, ao histórico e aos indicadores |
| `processo/c3-fonte-real.puml` | Sequência do cenário C3: ativação da fonte real e circuit breaker do conector |
| `processo/atividade-ciclo.puml` | Atividade do pipeline de atualização |

Gerar as imagens: `java -jar plantuml.jar -tpng -Sdpi=150 docs/arquitetura/processo/*.puml`.
