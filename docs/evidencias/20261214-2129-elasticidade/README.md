Execução no MacBook do João Soares (Docker Desktop), 14/12/2026 21:32, depois do merge do PR #66:
`./scripts/teste_elasticidade.sh` (60 000 mensagens, 1 e depois 3 réplicas do calculador). É a medição usada no relatório.

A repartição com 3 réplicas não é igual (24 412 / 24 205 / 11 473): com 30 veículos, o hash das chaves
rede/veículo pôs mais veículos em duas das três partições, e o tempo de drenagem é o da partição mais carregada.
