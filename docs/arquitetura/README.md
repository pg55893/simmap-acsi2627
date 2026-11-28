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
