# Verificação de acessibilidade WCAG 2.1 AA (RNF08)

axe-core 4.14.1, regras wcag2a, wcag2aa, wcag21a, wcag21aa; 2026-12-11 20:35 (UTC).

| Ecrã | Violações | Regras cumpridas | A rever à mão |
|---|---|---|---|
| consola (entrada) | 0 | 14 | — |
| consola | 0 | 27 | — |
| consola (editor de cenário) | 0 | 27 | color-contrast |
| mapa | 0 | 23 | color-contrast, label-content-name-mismatch |

**Violações automáticas: 0.** As regras "a rever" são as que o axe não decide sozinho (p. ex. contraste de texto sobre o mapa); verificam-se à mão.
## Revisão manual dos itens "a rever"

O axe não decide o contraste de elementos cujo fundo não consegue determinar (cabeçalho do mapa, sobreposto ao mapa Leaflet, e a nota do cartão de exportação). Contrastes calculados à mão com as cores da folha de estilo (mínimo AA: 4,5:1 para texto normal):

| Elemento | Cores | Contraste | Resultado |
|---|---|---|---|
| Título e texto do cabeçalho | branco sobre #1f4e79 (texto a 90 %) | 8,7:1 (7,4:1) | cumpre |
| Selo "dados simulados" | #1f2933 sobre #f39c12 | 6,7:1 | cumpre |
| Selo "dados reais" | branco sobre #27ae60 | 2,9:1 | **não cumpria**: fundo mudado para #1e7b45 (5,3:1) |
| Selo "simulados e reais" | #1f4e79 sobre branco | 8,7:1 | cumpre |
| Notas da consola | #5b6670 sobre branco / #f4f6f8 | 5,9:1 / 5,4:1 | cumpre |
| Etiquetas ok / aviso / erro | #1e6b3a / #9a5a0b / #922b21 sobre fundos claros | 5,9 / 5,1 / 7,1:1 | cumpre |

`label-content-name-mismatch` no mapa: botões de zoom do Leaflet ("+" e "−", com nome "Zoom in"/"Zoom out"), da biblioteca.

Âmbito: o RNF08 aplica-se aos ecrãs de configuração (consola de gestão): todos os campos têm rótulo, os botões têm nome acessível, as mensagens usam `role="status"`/`role="alert"` e tudo se usa só com o teclado (formulários e botões nativos). No mapa, as paragens e os veículos são desenhados em canvas e não são focáveis; a informação equivalente está na API e nos filtros.
