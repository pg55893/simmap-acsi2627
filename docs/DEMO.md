# Guião da demonstração do protótipo (M3)

A demonstração dura **8 a 9 minutos** dentro da apresentação. Mostra o sistema a funcionar e, em cada passo, o requisito ou a decisão de arquitetura que fica provado. Cada passo tem uma pessoa a falar; a outra conduz o computador.

## Antes (30 min antes)

- [ ] Docker Desktop aberto, com 6 GB de memória (Settings → Resources)
- [ ] `git pull` no `main` e `./scripts/preparar_demo.sh` (arranca tudo, incluindo o gateway HTTPS, e repõe a fonte simulada e o cenário normal). Se o Docker Hub falhar ao compilar, arrancar sem `--build` (README, *Problemas comuns*)
- [ ] Certificado da autoridade local do gateway já confiado no Mac (README, secção HTTPS), para o browser não mostrar avisos
- [ ] Apagar cenários de ensaios anteriores na consola (por exemplo `demo-obras`)
- [ ] Separadores do browser, por esta ordem: **Mapa** (https://localhost), **Consola** (https://localhost/consola, já com sessão iniciada), **Feed** (https://localhost/gtfs-rt/guimabus/vehicle-positions?debug=true), **API /docs** (https://localhost/docs), **Kafka UI** (http://localhost:8090)
- [ ] Terminal com dois separadores na pasta `simmap-acsi2627`, letra grande (Cmd +)
- [ ] Ecrã em 1920×1080 (RNF07), notificações desligadas (Não incomodar)
- [ ] Vídeo de reserva aberto noutra janela (ver **Plano B**)
- [ ] Mapa centrado em Guimarães, zoom 13

## Guião

| Tempo | O que fazer | O que dizer | Prova |
|---|---|---|---|
| 0:00 | **Mapa.** Mostrar o selo "dados simulados", os veículos com a cor do atraso, a legenda e o painel de pontualidade | Os dados vêm do pipeline: o motor gera um ciclo a cada 15 s e o mapa lê o último estado pela API com chave, atrás do gateway HTTPS | RF19, RF22, RF24, RNF01 |
| 0:45 | **Filtro Linha → 003.** Ficam só os veículos e as paragens da linha. Aproximar (zoom 15+) e clicar numa paragem: próximas chegadas com a hora **prevista e a planeada**. Copiar o endereço: guarda a vista e o filtro | Filtros por município e linha; a previsão vem do progresso de cada veículo no percurso, com o atraso propagado; o link partilha a mesma vista | RF18, RF20, RF21, RF23 |
| 1:45 | **Consola → Duplicar `hora-de-ponta`** com o nome `demo-obras`; em *Linhas suspensas* escrever `004`; Guardar e **Ativar**. Voltar ao mapa: mais veículos, mais laranja, a 004 desaparece; a pontualidade desce em 1–2 min | Os cenários criam-se e editam-se na consola (REST síncrona, DC05); o motor lê o cenário em cada ciclo, sem reiniciar nada. Uma pessoa sem formação em informática fez isto em cerca de 3 min (RNF05) | RF06, RF10, RF12, RF17, RNF05, DC05 |
| 3:00 | **Feed GTFS-RT** (separador 3) e no Terminal: `curl -sk -o /dev/null -w "%{http_code}\n" https://localhost/api/redes/guimabus/veiculos` (401) e o mesmo com `-H "X-API-Key: dev-key-simmap"` (200) | O feed é aberto e passou no validador oficial da MobilityData sem erros; a API exige chave, guardada só como hash; tudo por HTTPS | RF25, RF26, RNF01, RNF02, RNF11, DC08, DC11 |
| 4:00 | **Consola → fonte Real.** No mapa aparece o `LAB1` e o selo fica verde. Terminal: `docker compose stop feed-teste` → na consola, o alerta e o circuito aberto (≈30 s) e, no **Registo das simulações**, um erro. `docker compose start feed-teste` → circuito fechado e "recuperação" no registo (≈45 s). Voltar a **Simulada** | A fonte está separada do publicador: troca-se em execução, sem tocar no publicador nem na API. O circuit breaker isola a falha do feed externo, avisa o administrador e fica no registo de cada simulação | RF30, RNF17, RNF18, M10, M13, DC07 |
| 6:00 | **Resiliência.** Terminal: `docker compose kill pipeline`; no mapa, o "último ciclo" pára. `docker compose start pipeline` e esperar que volte a mexer (20–30 s) | Os filtros não guardam estado: ao voltar, cada grupo de consumidores retoma pelos offsets no Kafka (DC06). Medido: 25,6 s em média, 5 em 5 abaixo de 30 s | RNF10, DC06, M09 |
| 7:00 | **Consola → Registo**: botão **CSV** na linha "início" do `demo-obras` | O histórico de cada simulação exporta-se em CSV ou JSON | RF27 |
| 7:30 | **Kafka UI** → Topics e Consumers | Os tópicos são os pipes; cada filtro é uma rota Camel com o seu grupo de consumidores. `posicoes.rejeitadas` recebe as mensagens inválidas (M12) | Pipes and Filters, DC01, M12 |
| 8:15 | **Fecho** com os números medidos | 300 veículos a cada 15 s, 2 h sem ciclos em falta, feed atualizado em 0,23 s (p95) contra o limite de 2 s, API em 25 ms com 50 consumidores; 39 dos 51 requisitos implementados | RNF09, RNF13, RNF14, RNF15 |

Durante o passo das 6:00 a recuperação demora entre 20 e 30 s: aproveitar para falar, não esperar em silêncio. No fim, ativar outra vez o cenário `normal` e apagar o `demo-obras`.

## Plano B

| Problema | O que fazer |
|---|---|
| O mapa não tem fundo (sem internet) | Os veículos aparecem na mesma; continuar e dizer que o fundo é do OpenStreetMap |
| O mapa não mostra veículos | Na consola, confirmar fonte **Simulada**; no Terminal `docker compose ps` e `docker compose logs pipeline --tail 20` |
| O pipeline não volta depois do `kill` | `docker compose up -d pipeline`; se em 60 s não voltar, passar ao vídeo |
| O Docker está lento ou o portátil não liga ao projetor | Mudar para o **vídeo de reserva** e narrar por cima |

**Vídeo de reserva (3–5 min).** Gravar no Mac com Cmd+Shift+5 → "Gravar o ecrã inteiro", seguindo os passos 0:00–7:00 sem falar (a narração é feita ao vivo). Guardar como MP4 na pasta partilhada do grupo e levá-lo também numa pen.

## Perguntas prováveis

- **Porquê Kafka e Camel e não só um deles?** O Kafka guarda e distribui as mensagens (pipes, com retenção e offsets); o Camel implementa os filtros como rotas pequenas e independentes. Separar os dois papéis é o próprio padrão Pipes and Filters (DC01, DC09).
- **O que acontece se o feed externo cair?** O circuito abre, há alerta na consola e o resto do pipeline continua. O feed mantém a última posição conhecida e o `timestamp` do cabeçalho pára, que é como o consumidor percebe que os dados estão parados (M10, DC07).
- **Perdem-se mensagens quando o pipeline morre?** Não: cada grupo confirma o offset depois de processar; ao voltar, retoma do último confirmado. O que se perde é o tempo de paragem, medido no teste de recuperação (DC06).
- **Porque é que a recuperação demorava 45 s?** O Kafka só entregava as partições ao pipeline relançado depois de dar os consumidores antigos por mortos (session timeout de 45 s). Baixou-se para 10 s.
- **Como se escala para mais redes?** A rede é a chave das mensagens: cada rede vai sempre para a mesma partição, e pode haver um worker por rede (DC04). Os serviços sem estado replicam-se sem mudar código.
- **Porque é que não se pode pausar nem acelerar a simulação?** A simulação é contínua no protótipo (RF15, RF16 por fazer): seria uma alteração ao motor, sem mudar a arquitetura, porque o resto do pipeline só vê mensagens.
- **Como verificaram a acessibilidade?** Com o axe-core (regras WCAG 2.1 AA) na consola e no mapa: 0 violações automáticas, e o contraste revisto à mão, o que levou a corrigir o selo "dados reais".
- **Porquê Redis se já há PostgreSQL?** As leituras do feed e da API vão ao último estado no Redis e nunca esperam pela base de dados nem pelo cálculo (DC03). O PostgreSQL guarda o histórico e os dados de gestão.
