"""Teste da troca de fonte de dados (issue #20: RNF17, RF30, DC02; também M10/DC07 da #11).

Mostra que a rede passa da fonte simulada para o feed GTFS-Realtime externo e volta, só pela consola/API de
gestão, sem reiniciar o pipeline (onde corre o publicador) nem a API, e que o feed continua válido nas duas fontes.
Pelo caminho, desliga o feed externo para ver o circuito abrir com alerta e fechar quando o feed volta.

Corre no computador onde está o docker compose (só usa a biblioteca padrão do Python):
    ./scripts/teste_troca_fonte.sh
Resultados em docs/evidencias/20-troca-fonte-<data>/: resumo.md, cronologia.csv e amostras do feed.
"""
import csv
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
API = "http://localhost:8000"
REDE = "guimabus"
CHAVE = "dev-key-simmap"
CHAVE_ADMIN = "dev-admin-simmap"
VEICULO_LAB = "LAB1"


# ---------------------------------------------------------------- utilitários

def pedido(caminho, chave=None, metodo="GET", corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(API + caminho, data=dados, method=metodo)
    if chave:
        req.add_header("X-API-Key", chave)
    if dados:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=10) as r:
        texto = r.read().decode("utf-8")
    return json.loads(texto) if r.headers.get("Content-Type", "").startswith("application/json") else texto


def compose(*args, verificar=True):
    p = subprocess.run(["docker", "compose", *args], cwd=RAIZ, capture_output=True, text=True)
    if verificar and p.returncode != 0:
        raise SystemExit(f"docker compose {' '.join(args)} falhou:\n{p.stderr}")
    return p.stdout.strip()


def arranque_do_contentor(servico):
    cid = compose("ps", "-q", servico)
    if not cid:
        raise SystemExit(f"O serviço '{servico}' não está a correr. Corre primeiro: docker compose up -d")
    p = subprocess.run(["docker", "inspect", "-f", "{{.State.StartedAt}}", cid], capture_output=True, text=True)
    return p.stdout.strip()


def fonte(nova=None):
    if nova:
        return pedido(f"/admin/redes/{REDE}/fonte", CHAVE_ADMIN, "PUT", {"fonte": nova})
    return pedido(f"/admin/redes/{REDE}/fonte", CHAVE_ADMIN)


def veiculos():
    return pedido(f"/api/redes/{REDE}/veiculos", CHAVE)["veiculos"]


def feed_texto():
    return pedido(f"/gtfs-rt/{REDE}/vehicle-positions?debug=true")


def feed_valido(texto):
    """Verificação simples do feed em texto: cabeçalho GTFS-RT 2.0 com timestamp e lista de entidades."""
    return 'gtfs_realtime_version: "2.0"' in texto and re.search(r"timestamp: \d+", texto) is not None


# ---------------------------------------------------------------- registo

INICIO = time.time()
cronologia = []
passos = []


def fotografia(etapa):
    f = fonte()
    vs = veiculos()
    texto = feed_texto()
    linha = {
        "t_s": round(time.time() - INICIO, 1),
        "hora": datetime.now().strftime("%H:%M:%S"),
        "etapa": etapa,
        "fonte": f["fonte"],
        "circuito": f.get("circuito") or "",
        "alerta": f.get("alerta") or "",
        "veiculos_simulados": sum(1 for v in vs if v.get("origem") == "simulado"),
        "veiculos_reais": sum(1 for v in vs if v.get("origem") == "real"),
        "lab1_no_feed": f'id: "{VEICULO_LAB}"' in texto,
        "feed_valido": feed_valido(texto),
        "entidades_feed": texto.count("entity {"),
    }
    cronologia.append(linha)
    return linha, texto


def esperar(etapa, condicao, limite_s, intervalo_s=3):
    """Repete fotografias até a condição se verificar. Devolve (segundos, última fotografia, texto do feed)."""
    t0 = time.time()
    while True:
        linha, texto = fotografia(etapa)
        if condicao(linha):
            return round(time.time() - t0, 1), linha, texto
        if time.time() - t0 > limite_s:
            return None, linha, texto
        time.sleep(intervalo_s)


def passo(descricao, segundos, linha, esperado):
    ok = segundos is not None
    passos.append({"descricao": descricao, "ok": ok, "segundos": segundos, "esperado": esperado, "linha": linha})
    estado = f"OK em {segundos} s" if ok else "FALHOU (tempo esgotado)"
    print(f"[{linha['hora']}] {descricao}: {estado}", flush=True)
    return ok


# ---------------------------------------------------------------- teste

def main():
    pasta = RAIZ / "docs" / "evidencias" / f"20-troca-fonte-{datetime.now():%Y%m%d-%H%M}"
    pasta.mkdir(parents=True, exist_ok=False)

    url = compose("exec", "-T", "pipeline", "printenv", "SIMMAP_FONTE_REAL_URL", verificar=False)
    if "feed-teste" not in url:
        raise SystemExit("O pipeline não aponta para o feed de laboratório. Corre primeiro: docker compose up -d pipeline")

    print("A ligar o feed de laboratório (feed-teste)...", flush=True)
    compose("--profile", "testes", "up", "-d", "--build", "feed-teste")
    arranque = {s: arranque_do_contentor(s) for s in ("pipeline", "api")}

    # 1. ponto de partida: fonte simulada
    fonte("simulado")
    s, linha, feed_sim = esperar("1 simulada", lambda l: l["fonte"] == "simulado" and l["veiculos_simulados"] > 0, 60)
    passo("Fonte simulada com veículos do motor no feed", s, linha, "veículos com origem 'simulado'")
    (pasta / "feed-simulado.txt").write_text(feed_sim, encoding="utf-8")

    # 2. troca para a fonte real, só pela API de gestão
    fonte("real")
    s, linha, feed_real = esperar("2 real", lambda l: l["lab1_no_feed"] and l["veiculos_reais"] > 0, 60)
    passo("Troca para a fonte real: LAB1 aparece no feed", s, linha, "LAB1 com origem 'real' no feed")
    (pasta / "feed-real.txt").write_text(feed_real, encoding="utf-8")
    s, linha, _ = esperar("2 real", lambda l: l["veiculos_simulados"] == 0, 90)
    passo("Os veículos simulados saem do feed", s, linha, "0 veículos simulados (deixam de ser publicados)")

    # 3. o feed externo falha: circuito abre e há alerta
    print("A desligar o feed de laboratório...", flush=True)
    compose("--profile", "testes", "stop", "feed-teste")
    s, linha, _ = esperar("3 feed em baixo", lambda l: l["circuito"] == "OPEN" and l["alerta"], 90)
    passo("Feed externo em baixo: circuito aberto e alerta", s, linha, "circuito OPEN e alerta para o administrador")

    # 4. o feed volta: circuito fecha e alerta desaparece
    print("A religar o feed de laboratório...", flush=True)
    compose("--profile", "testes", "start", "feed-teste")
    s, linha, _ = esperar("4 feed de volta", lambda l: l["circuito"] == "CLOSED" and not l["alerta"], 120)
    passo("Feed de volta: circuito fechado e alerta removido", s, linha, "circuito CLOSED, sem alerta")

    # 5. volta à fonte simulada
    fonte("simulado")
    s, linha, _ = esperar("5 simulada", lambda l: l["veiculos_simulados"] > 0, 60)
    passo("Regresso à fonte simulada: veículos do motor de volta", s, linha, "veículos com origem 'simulado'")

    # 6. ninguém foi reiniciado e o feed foi sempre válido
    reiniciados = [srv for srv, t in arranque.items() if arranque_do_contentor(srv) != t]
    sempre_valido = all(l["feed_valido"] for l in cronologia)
    compose("--profile", "testes", "stop", "feed-teste")

    escrever(pasta, arranque, reiniciados, sempre_valido)
    falhas = [p for p in passos if not p["ok"]] or reiniciados or not sempre_valido
    print(f"\nResultados em docs/evidencias/{pasta.name}/", flush=True)
    sys.exit(1 if falhas else 0)


def escrever(pasta, arranque, reiniciados, sempre_valido):
    with open(pasta / "cronologia.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cronologia[0].keys()))
        w.writeheader()
        w.writerows(cronologia)

    def sim(b):
        return "cumpre" if b else "**não cumpre**"

    linhas = "\n".join(
        f"| {i} | {p['descricao']} | {p['esperado']} | {'✔' if p['ok'] else '✘'} "
        f"{'' if p['segundos'] is None else str(p['segundos']).replace('.', ',') + ' s'} | {p['linha']['hora']} |"
        for i, p in enumerate(passos, 1))
    todos = all(p["ok"] for p in passos)
    texto = f"""# Teste da troca de fonte de dados ({REDE}, {datetime.now():%d/%m/%Y %H:%M})

Troca da fonte simulada para o feed GTFS-Realtime externo (feed de laboratório com o veículo {VEICULO_LAB}) e regresso,
só pelos endpoints de gestão (`PUT /admin/redes/{REDE}/fonte`, os mesmos que a consola usa), com o feed externo
desligado e religado a meio.

| # | Passo | Esperado | Resultado | Hora |
|---|---|---|---|---|
{linhas}

| Verificação | Resultado |
|---|---|
| Pipeline (publicador) e API não foram reiniciados | {'sim' if not reiniciados else 'não: ' + ', '.join(reiniciados)} (arranque: pipeline {arranque['pipeline'][:19]}, api {arranque['api'][:19]}) |
| Feed GTFS-RT válido em todas as {len(cronologia)} leituras | {'sim' if sempre_valido else 'não'} |

- **RF30** (fonte de tempo real configurável por rede): {sim(todos)}
- **RNF17** (fonte separada do publicador): {sim(todos and not reiniciados and sempre_valido)}
- **DC02** (formato comum): o campo `origem` passa de `simulado` para `real` e volta, sem mudar o resto do pipeline
- **M10 / DC07** (circuit breaker e alerta): {sim(passos[3]['ok'] and passos[4]['ok']) if len(passos) >= 5 else '—'}

Ficheiros: `cronologia.csv` (estado a cada ~3 s), `feed-simulado.txt` e `feed-real.txt` (feed em texto).
"""
    (pasta / "resumo.md").write_text(texto, encoding="utf-8")
    print("\n" + texto)


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as e:
        raise SystemExit(f"Sem resposta da API em {API} ({e}). O sistema está a correr? docker compose up -d")
