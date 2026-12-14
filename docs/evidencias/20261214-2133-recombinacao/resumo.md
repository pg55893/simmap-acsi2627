# Teste de recombinação (2026-12-14 21:34)

Inserir o filtro anonimizador entre o gestor de fontes e o calculador e retirá-lo, só por configuração.

```
commit d076bce
Inserir o filtro anonimizador entre o gestor de fontes e o calculador (recombinação)


 docker-compose.yml                                 |  3 +-
 .../simmap/pipeline/routes/AnonimizadorRoute.java  | 51 ++++++++++++++++++++++
 pipeline/src/main/resources/application.yml        |  5 +++
 3 files changed, 58 insertions(+), 1 deletion(-)
```

Rastreio de uma mensagem com o filtro inserido:

```
id=005d0aae-1a33-4e80-949e-ba28d212b8f6 veiculo=V030 criada em motor-simulacao -> posicoes.brutas
id=005d0aae-1a33-4e80-949e-ba28d212b8f6 veiculo=V030 validada em gestor-fontes -> posicoes.normalizadas
id=005d0aae-1a33-4e80-949e-ba28d212b8f6 veiculo=A44CB41 anonimizada em anonimizador -> posicoes.anonimizadas
id=005d0aae-1a33-4e80-949e-ba28d212b8f6 veiculo=A44CB41 atraso=15 enriquecida em calculador-previsoes -> estado.enriquecido
id=005d0aae-1a33-4e80-949e-ba28d212b8f6 veiculo=A44CB41 publicada em Redis (publicador)
```

Resultado: PASS
