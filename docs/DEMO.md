# Guião da demonstração do protótipo (M3)

A demonstração dura **8 a 9 minutos** dentro da apresentação. Mostra o sistema a funcionar e, em cada passo, o requisito ou a decisão de arquitetura que fica provado. Cada passo tem uma pessoa a falar; a outra conduz o computador.

## Antes (30 min antes)

- [ ] Docker Desktop aberto, com 6 GB de memória (Settings → Resources)
- [ ] `git pull` no `main` e `./scripts/preparar_demo.sh` (arranca tudo e repõe fonte simulada e cenário normal)
- [ ] Separadores do browser, por esta ordem: **Mapa**, **Consola** (já com sessão iniciada), **Feed**, **API /docs**, **Kafka UI**. O script mostra os endereços
- [ ] Terminal com dois separadores na pasta `simmap-acsi2627`, letra grande (Cmd +)
- [ ] Ecrã em 1920×1080 (RNF07), notificações desligadas (Não incomodar)
- [ ] Vídeo de reserva aberto noutra janela (ver **Plano B**)
- [ ] Mapa centrado em Guimarães, zoom 13

## Guião

| Tempo | O que fazer | O que dizer | Prova |
|---|---|---|---|
| 0:00 | **Mapa.** Mostrar o selo "dados simulados", os veículos com a cor do atraso, a legenda e o painel de pontualidade | Os dados vêm do pipeline: o motor gera um ciclo a cada 15 s e o mapa lê o último estado pela API com chave | RF19, RF22, RF24 |
| 1:00 | **Paragens.** Aproximar até ao Toural (zoom 15+), clicar numa paragem perto de um veículo | Previsões calculadas pelo progresso de cada veículo no percurso, com o atraso propagado | RF18, RF20 |
| 2:00 | **Consola → cenário `hora-de-ponta`.** Voltar ao mapa: 60 veículos, mais laranja e vermelho; a pontualidade desce em 1–2 min | A gestão é REST síncrona (DC05). O motor lê o cenário em cada ciclo: sem reiniciar nada | RF12, RF17, RF08, DC05 |
| 3:00 | **Consola → `perturbacao-linha`.** No mapa, a linha 003 desaparece e a 004 fica a vermelho | Um evento com efeito no ciclo seguinte. Voltar a `normal` no fim | RF17 |
| 3:45 | **Feed GTFS-RT** (separador 3) e no Terminal: `curl -i localhost:8000/api/redes/guimabus/veiculos` (401) e o mesmo com `-H "X-API-Key: dev-key-simmap"` (200) | O feed é aberto e passou no validador oficial do MobilityData sem erros; a API exige chave, guardada só como hash | RF25, RF26, RNF02, RNF11, DC11 |
| 4:45 | **Consola → fonte Real.** No mapa aparece o `LAB1` e o selo fica verde. No Terminal: `docker compose stop feed-teste` → na consola, o alerta e depois o circuito aberto (≈30 s). `docker compose start feed-teste` → fecha (≈45 s). Voltar a **Simulada** | A fonte está separada do publicador: troca-se em execução, sem tocar no publicador nem na API. O circuit breaker isola a falha do feed externo e avisa o administrador | RF30, RNF17, M10, DC07 |
| 6:30 | **Resiliência.** Terminal: `docker compose kill pipeline`; no mapa, o "último ciclo" pára. `docker compose start pipeline` e esperar que volte a mexer | Os filtros não guardam estado: ao voltar, cada grupo de consumidores retoma dos offsets confirmados no Kafka (DC06). Recuperação abaixo de 30 s depois da correção do session timeout | RNF10, DC06, M09 |
| 7:45 | **Kafka UI** → Topics e Consumers | Os tópicos são os pipes; cada filtro é uma rota Camel com o seu grupo de consumidores. `posicoes.rejeitadas` recebe as mensagens inválidas (M12) | Pipes and Filters, DC01, M12 |
| 8:30 | **Fecho** com os números medidos | 300 veículos a cada 15 s, feed atualizado em 0,26 s (p95) contra o limite de 2 s | RNF13, RNF14 |

Durante o passo das 6:30 a recuperação demora entre 20 e 30 s: aproveitar para falar, não esperar em silêncio. Se a #12 ainda não tiver o novo teste, dizer o valor medido nesse dia.

## Plano B

| Problema | O que fazer |
|---|---|
| O mapa não tem fundo (sem internet) | Os veículos aparecem na mesma; continuar e dizer que o fundo é do OpenStreetMap |
| O mapa não mostra veículos | Na consola, confirmar fonte **Simulada**; no Terminal `docker compose ps` e `docker compose logs pipeline --tail 20` |
| O pipeline não volta depois do `kill` | `docker compose up -d pipeline`; se em 60 s não voltar, passar ao vídeo |
| O Docker está lento ou o portátil não liga ao projetor | Mudar para o **vídeo de reserva** e narrar por cima |

**Vídeo de reserva (3–5 min).** Gravar no Mac com Cmd+Shift+5 → "Gravar o ecrã inteiro", seguindo os passos 0:00–6:30 sem falar (a narração é feita ao vivo). Guardar como MP4 na pasta partilhada do grupo e levá-lo também numa pen.

## Perguntas prováveis

- **Porquê Kafka e Camel e não só um deles?** O Kafka guarda e distribui as mensagens (pipes, com retenção e offsets); o Camel implementa os filtros como rotas pequenas e independentes. Separar os dois papéis é o próprio padrão Pipes and Filters (DC01, DC09).
- **O que acontece se o feed externo cair?** O circuito abre, há alerta na consola e o resto do pipeline continua. O feed mantém a última posição conhecida e o `timestamp` do cabeçalho pára, que é como o consumidor percebe que os dados estão parados (M10, DC07).
- **Perdem-se mensagens quando o pipeline morre?** Não: cada grupo confirma o offset depois de processar; ao voltar, retoma do último confirmado. O que se perde é o tempo de paragem, medido no teste de recuperação (DC06).
- **Porque é que a recuperação demorava 45 s?** O Kafka só entregava as partições ao pipeline relançado depois de dar os consumidores antigos por mortos (session timeout de 45 s). Baixou-se para 10 s.
- **Como se escala para mais redes?** A rede é a chave das mensagens: cada rede vai sempre para a mesma partição, e pode haver um worker por rede (DC04). Os serviços sem estado replicam-se sem mudar código.
- **Porquê Redis se já há PostgreSQL?** As leituras do feed e da API vão ao último estado no Redis e nunca esperam pela base de dados nem pelo cálculo (DC03). O PostgreSQL guarda o histórico e os dados de gestão.
