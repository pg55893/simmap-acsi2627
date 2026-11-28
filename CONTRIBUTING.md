# Como trabalhamos

## Fluxo

1. Pega numa issue do board, atribui-ta e move-a para **In Progress**.
2. Cria um ramo a partir de `main`: `<numero>-descricao-curta` (ex.: `12-gestor-fontes-validacao`).
3. Commits pequenos, em português, no imperativo: `Valida coordenadas no gestor de fontes`.
4. Abre um pull request com `Closes #<numero>` na descrição (tem de ser em inglês: o GitHub não reconhece "Fecha"). A CI tem de ficar verde.
5. Pelo menos **uma pessoa revê** antes do merge. Só o João Soares faz merge em `main` (regra do repositório).
6. Ao fechar, a issue passa para **Done** sozinha.

Nunca fazer push direto para `main`.

## Regras do código

- Quem muda um tópico, o formato `EstadoVeiculo`, uma chave Redis ou um endpoint atualiza `docs/contratos.md` no mesmo PR e avisa o grupo.
- Cada filtro é uma rota Camel própria, com `routeId` e grupo de consumidores próprio.
- Nada de segredos no repositório: usar `.env` (ignorado pelo git).
- Testes antes do PR: `mvn verify` (pipeline), `python -m pytest` (api), `npm run build` (frontend).

## Evidências para o relatório

Capturas, tabelas e gráficos dos testes vão para `docs/evidencias/` com o número da issue no nome (ex.: `27-carga-api-p95.png`). É daqui que sai a secção de resultados do relatório.

## Labels

- `area:*`: parte do sistema · `tipo:*`: funcionalidade, teste, documentação · `prioridade:*`
- `pessoa:*`: responsável proposto (enquanto nem todos estão atribuídos no GitHub)
