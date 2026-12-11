# Importação e validação de uma rede (RNF16)

`tests/importacao/teste_importacao.py`, início 2026-12-11 15:52 (UTC). Limite: 120 s por importação.
Tempo total medido pela API (do pedido ao fim da carga); fases do pipeline do importador.

| Ensaio | Rede | Horários | Total (s) | ler (s) | validar (s) | transformar (s) | carregar (s) | Erros | Avisos | < 2 min |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | guimabus | 81717 | 1,03 | 0,30 | 0,10 | 0,14 | 0,44 | 0 | 0 | sim |
| 2 | guimabus | 81717 | 1,12 | 0,25 | 0,08 | 0,14 | 0,60 | 0 | 0 | sim |
| 3 | guimabus | 81717 | 1,08 | 0,25 | 0,08 | 0,14 | 0,56 | 0 | 0 | sim |
| x10 | guimabus-x10 | 817170 | 10,89 | 3,02 | 1,29 | 1,74 | 4,79 | 0 | 0 | sim |

- Guimabus: 3 importações, média 1,08 s, máximo 1,12 s.
- Rede sintética com 10 vezes a Guimabus (ids repetidos com prefixo), para ver a margem com uma rede maior; apagada da base de dados no fim.

**RNF16: cumpre**
