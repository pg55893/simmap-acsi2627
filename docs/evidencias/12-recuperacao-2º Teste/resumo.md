# Issue #12 - Recuperação do pipeline após falha

## Objetivo

Validar a recuperação do pipeline após uma interrupção,
considerando os requisitos RNF09, RNF10, DC06 e M09.

## Resultados

| Ensaio | Recuperação (s) | Intervalo entre ciclos (s) | Resultado |
|---|---:|---:|---|
| 1 | 26.251 | 29 | PASS |
| 2 | 25.161 | 27 | PASS |
| 3 | 26.907 | 29 | PASS |
| 4 | 24.735 | 27 | PASS |
| 5 | 24.951 | 27 | PASS |

- Taxa de sucesso: 100% (5/5).
- Tempo médio de recuperação: 25.601 segundos.
- Tempo máximo de recuperação: 26.907 segundos.
- Intervalo médio entre ciclos: 27.8 segundos.

## Validação dos offsets Kafka

Os cinco grupos de consumidores preservaram os offsets
confirmados após os reinícios.

Não foram observadas regressões dos offsets.
Os consumidores retomaram o processamento e o LAG
regressou ao valor inicial de 30 mensagens.

A estabilização final encontra-se documentada no ficheiro
06-offsets-estabilizados.txt.

## Conclusão

O requisito de recuperação inferior a 30 segundos foi
cumprido nos cinco ensaios.

Os intervalos entre ciclos, de 27 a 29 segundos,
são compatíveis com a perda máxima de um ciclo consecutivo,
considerando a periodicidade nominal de 15 segundos.

## Limitações

Os offsets e os intervalos temporais não demonstram
isoladamente a ausência de perda ou duplicação de mensagens
individuais, nem permitem determinar com exatidão
o número de ciclos perdidos.
