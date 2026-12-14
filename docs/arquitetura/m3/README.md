# Diagramas da conceção detalhada (M3)

Fonte em PlantUML de cada diagrama que o guião do M3 (§5) pede no Visual Paradigm. Os PNG são gerados a
partir dos `.puml` (`java -jar plantuml.jar -tpng *.puml`). Os nomes, os identificadores do 4SRS e as
rotas são os do código: quem redesenhar no Visual Paradigm copia-os tal como estão.

| # | Guião §5 | Ficheiro | Tipo UML |
|---|---|---|---|
| 1 | Diagrama de componentes do protótipo (interfaces fornecidas e requeridas, tópicos como conectores) | `componentes-prototipo.puml` | Componentes |
| 2a | Cenário nominal (C1) com participantes concretos | `seq-nominal-c1.puml` | Sequência |
| 2b | Cenário de falha: mensagem inválida e repositório indisponível | `seq-falha-rejeicao.puml` | Sequência |
| 2c | Cenário de falha da fonte externa (C3, circuit breaker) | `../processo/c3-fonte-real.puml` | Sequência |
| 3 | Deployment do protótipo, com contentores e réplicas | `../instalacao-prototipo.puml` | Instalação |
| 4a | Modelo de mensagens (tipos do catálogo) | `classes-mensagens.puml` | Classes |
| 4b | {UC6.1.5.c} gestor de fontes e canal de rejeitados | `classes-gestor-fontes.puml` | Classes |
| 4c | {UC3.1.4.c} calculador de atrasos e previsões | `classes-calculador.puml` | Classes |
| 4d | {UC3.1.3.c} motor de simulação | `classes-motor.puml` | Classes |
| 4e | {UC4.3.2.c} calculador de indicadores | `classes-indicadores.puml` | Classes |
| 4f | {UC3.1.5.c} publicador e {UC3.1.6.c} gravador | `classes-destinos.puml` | Classes |

A atividade do ciclo (`../processo/atividade-ciclo.puml`) e o C1 original do Marcelo
(`../processo/c1-ciclo-atualizacao.puml`) mantêm-se; o `seq-nominal-c1` acrescenta as réplicas, a chave,
o idMensagem e a idempotência.
