"""Importador GTFS → PostgreSQL/PostGIS (issue #7, DC10, P1 Dados de base).

A importação é um trabalho em segundo plano, organizado como um pipeline batch de filtros (Pipes and Filters):

    ler → validar → transformar → carregar

- ler: lê os ficheiros GTFS de data/gtfs/<rede>/ (ou de data/gtfs/<rede>.zip);
- validar: ficheiros e colunas obrigatórios, identificadores repetidos e referências entre ficheiros (RF02).
  Os erros param a importação sem tocar na base de dados; os avisos ficam no relatório;
- transformar: converte as linhas em registos das tabelas (paragens e traçados como geometrias PostGIS) e gera um
  traçado aproximado, pela sequência das paragens, para as viagens que não o trazem (RF03);
- carregar: substitui os dados da rede numa só transação (COPY), para nunca ficar uma rede a meio.

Cada filtro recebe e devolve o mesmo contexto; o tempo de cada fase fica no relatório da importação (RNF16).
O pipeline de tempo real continua a ler os ficheiros GTFS (GtfsRepositorio); esta importação prepara os dados de
base no PostGIS sem mudar o caminho dos dados em tempo real.

Usar:
  POST /admin/redes/{rede}/importacoes      → 202 {"id": ...}  (chave de administrador)
  GET  /admin/importacoes/{id}               → estado, fases, erros, avisos e contagens
  python -m app.importador <rede>            → importa já, sem a API (útil para testes)
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import sys
import threading
import time
import zipfile
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse

from . import config
from .dependencias import exigir_admin

# ---------------------------------------------------------------- regras do GTFS

OBRIGATORIOS = {
    "agency.txt": ["agency_name"],
    "stops.txt": ["stop_id", "stop_name"],
    "routes.txt": ["route_id"],
    "trips.txt": ["route_id", "service_id", "trip_id"],
    "stop_times.txt": ["trip_id", "stop_id", "stop_sequence"],
}
OPCIONAIS = ["calendar.txt", "calendar_dates.txt", "shapes.txt"]
EXEMPLOS_MAX = 10
_HORA = re.compile(r"^\s*(\d{1,3}):([0-5]\d):([0-5]\d)\s*$")
_NOME_REDE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")


class RedeDesconhecida(Exception):
    pass


@dataclass
class Problema:
    regra: str
    ficheiro: str
    quantidade: int = 0
    exemplos: list[str] = field(default_factory=list)

    def juntar(self, exemplo: str) -> None:
        self.quantidade += 1
        if len(self.exemplos) < EXEMPLOS_MAX:
            self.exemplos.append(exemplo)

    def json(self) -> dict[str, Any]:
        return {"regra": self.regra, "ficheiro": self.ficheiro, "quantidade": self.quantidade,
                "exemplos": self.exemplos}


class Relatorio:
    """Erros e avisos agrupados por regra, com até EXEMPLOS_MAX exemplos cada."""

    def __init__(self):
        self._erros: dict[tuple[str, str], Problema] = {}
        self._avisos: dict[tuple[str, str], Problema] = {}

    def erro(self, regra: str, ficheiro: str, exemplo: str) -> None:
        self._erros.setdefault((regra, ficheiro), Problema(regra, ficheiro)).juntar(exemplo)

    def aviso(self, regra: str, ficheiro: str, exemplo: str) -> None:
        self._avisos.setdefault((regra, ficheiro), Problema(regra, ficheiro)).juntar(exemplo)

    @property
    def erros(self) -> list[dict[str, Any]]:
        return [p.json() for p in self._erros.values()]

    @property
    def avisos(self) -> list[dict[str, Any]]:
        return [p.json() for p in self._avisos.values()]


@dataclass
class Contexto:
    """O que passa de filtro em filtro (o "pipe" do pipeline batch)."""
    rede: str
    origem: Path
    ficheiros: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    relatorio: Relatorio = field(default_factory=Relatorio)
    registos: dict[str, list[tuple]] = field(default_factory=dict)
    nome_rede: str = ""
    fases: list[dict[str, Any]] = field(default_factory=list)

    @property
    def contagens(self) -> dict[str, int]:
        return {tabela: len(linhas) for tabela, linhas in self.registos.items()}


class ImportacaoInvalida(Exception):
    """A validação encontrou erros: nada foi escrito na base de dados."""


# ---------------------------------------------------------------- filtros

def origem_da_rede(rede: str, pasta_gtfs: str | Path | None = None) -> Path:
    """data/gtfs/<rede>/ ou data/gtfs/<rede>.zip."""
    base = Path(pasta_gtfs or config.GTFS_DIR)
    if not _NOME_REDE.match(rede):
        raise RedeDesconhecida(rede)
    if (base / rede).is_dir():
        return base / rede
    if (base / f"{rede}.zip").is_file():
        return base / f"{rede}.zip"
    raise RedeDesconhecida(rede)


def ler(ctx: Contexto) -> Contexto:
    """Filtro 1: lê os ficheiros .txt (CSV) do GTFS, de uma pasta ou de um zip."""
    with ExitStack() as pilha:
        if ctx.origem.is_dir():
            caminhos = {p.name: p for p in ctx.origem.glob("*.txt")}

            def abrir(nome: str):
                return open(caminhos[nome], encoding="utf-8-sig", newline="")
        else:
            z = pilha.enter_context(zipfile.ZipFile(ctx.origem))
            caminhos = {Path(n).name: n for n in z.namelist() if n.endswith(".txt")}

            def abrir(nome: str):
                return io.TextIOWrapper(z.open(caminhos[nome]), encoding="utf-8-sig", newline="")

        for nome in [*OBRIGATORIOS, *OPCIONAIS]:
            if nome in caminhos:
                with abrir(nome) as f:
                    ctx.ficheiros[nome] = [{k.strip(): (v or "").strip() for k, v in linha.items() if k}
                                           for linha in csv.DictReader(f)]
    return ctx


def _segundos(hora: str) -> int | None:
    m = _HORA.match(hora)
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None


def _coordenada(valor: str, limite: float) -> float | None:
    try:
        v = float(valor)
    except ValueError:
        return None
    return v if math.isfinite(v) and -limite <= v <= limite else None


def validar(ctx: Contexto) -> Contexto:
    """Filtro 2 (RF02): erros param a importação; avisos ficam registados.

    Erros: ficheiro ou coluna obrigatória em falta, identificador repetido, referência a um id inexistente,
    paragem sem coordenadas válidas, hora mal formada.
    Avisos: viagem sem horário, linha sem traçado, traçado inexistente, serviço sem calendário,
    estação-mãe inexistente, paragem que nenhuma viagem serve.
    """
    rel, f = ctx.relatorio, ctx.ficheiros
    for nome, colunas in OBRIGATORIOS.items():
        if nome not in f:
            rel.erro("ficheiro obrigatório em falta", nome, nome)
            continue
        if f[nome]:
            em_falta = [c for c in colunas if c not in f[nome][0]]
            for c in em_falta:
                rel.erro("coluna obrigatória em falta", nome, c)
    if "calendar.txt" not in f and "calendar_dates.txt" not in f:
        rel.erro("ficheiro obrigatório em falta", "calendar.txt", "calendar.txt ou calendar_dates.txt")
    if rel.erros:
        raise ImportacaoInvalida()

    def ids(nome: str, coluna: str) -> set[str]:
        vistos: set[str] = set()
        for linha in f[nome]:
            v = linha[coluna]
            if not v:
                rel.erro(f"{coluna} vazio", nome, f"linha {len(vistos) + 2}")
            elif v in vistos:
                rel.erro(f"{coluna} repetido", nome, v)
            vistos.add(v)
        return vistos

    paragens, linhas, viagens = ids("stops.txt", "stop_id"), ids("routes.txt", "route_id"), ids("trips.txt", "trip_id")
    formas = {s["shape_id"] for s in f.get("shapes.txt", []) if s.get("shape_id")}
    servicos = ({c["service_id"] for c in f.get("calendar.txt", [])}
                | {c["service_id"] for c in f.get("calendar_dates.txt", [])})

    for s in f["stops.txt"]:
        tipo = s.get("location_type") or "0"
        if tipo in ("0", "1", "2"):
            lat, lon = _coordenada(s.get("stop_lat", ""), 90), _coordenada(s.get("stop_lon", ""), 180)
            if lat is None or lon is None:
                rel.erro("paragem sem coordenadas válidas", "stops.txt", s["stop_id"])
        pai = s.get("parent_station")
        if pai and pai not in paragens:
            rel.aviso("estação-mãe inexistente", "stops.txt", f"{s['stop_id']} → {pai}")

    linhas_com_tracado: set[str] = set()
    for t in f["trips.txt"]:
        if t["route_id"] not in linhas:
            rel.erro("viagem de uma linha inexistente", "trips.txt", f"{t['trip_id']} → {t['route_id']}")
        forma = t.get("shape_id")
        if forma and forma in formas:
            linhas_com_tracado.add(t["route_id"])
        elif forma:
            rel.aviso("traçado inexistente", "trips.txt", f"{t['trip_id']} → {forma}")
        if servicos and t["service_id"] not in servicos:
            rel.aviso("serviço sem calendário", "trips.txt", f"{t['trip_id']} → {t['service_id']}")

    viagens_com_horario: set[str] = set()
    paragens_servidas: set[str] = set()
    for st in f["stop_times.txt"]:
        if st["trip_id"] not in viagens:
            rel.erro("horário de uma viagem inexistente", "stop_times.txt", st["trip_id"])
        if st["stop_id"] not in paragens:
            rel.erro("horário numa paragem inexistente", "stop_times.txt", f"{st['trip_id']} → {st['stop_id']}")
        if not st["stop_sequence"].isdigit():
            rel.erro("stop_sequence inválido", "stop_times.txt", f"{st['trip_id']}: {st['stop_sequence']}")
        for coluna in ("arrival_time", "departure_time"):
            v = st.get(coluna, "")
            if v and _segundos(v) is None:
                rel.erro("hora mal formada", "stop_times.txt", f"{st['trip_id']} {coluna}={v}")
        viagens_com_horario.add(st["trip_id"])
        paragens_servidas.add(st["stop_id"])

    for v in sorted(viagens - viagens_com_horario):
        rel.aviso("viagem sem horário", "trips.txt", v)
    for r in sorted(linhas - linhas_com_tracado):
        rel.aviso("linha sem traçado", "routes.txt", r)
    for s in f["stops.txt"]:
        if (s.get("location_type") or "0") == "0" and s["stop_id"] not in paragens_servidas:
            rel.aviso("paragem que nenhuma viagem serve", "stops.txt", s["stop_id"])

    if rel.erros:
        raise ImportacaoInvalida()
    return ctx


def _linestring(pontos) -> str:
    return "SRID=4326;LINESTRING(" + ",".join(f"{lon} {lat}" for lon, lat in pontos) + ")"


def transformar(ctx: Contexto) -> Contexto:
    """Filtro 3: registos das tabelas paragem, linha, forma, viagem e passagem (geometrias em EWKT)."""
    f, rede = ctx.ficheiros, ctx.rede
    ctx.nome_rede = f["agency.txt"][0]["agency_name"] if f["agency.txt"] else rede

    ctx.registos["paragem"] = [
        (rede, s["stop_id"], s["stop_name"], f"SRID=4326;POINT({float(s['stop_lon'])} {float(s['stop_lat'])})")
        for s in f["stops.txt"] if (s.get("location_type") or "0") in ("0", "1", "2")]
    ctx.registos["linha"] = [
        (rede, r["route_id"], r.get("route_short_name") or None, r.get("route_long_name") or None,
         r.get("route_color") or None)
        for r in f["routes.txt"]]

    pontos: dict[str, list[tuple[float, float, float]]] = {}
    for p in f.get("shapes.txt", []):
        pontos.setdefault(p["shape_id"], []).append(
            (float(p["shape_pt_sequence"]), float(p["shape_pt_lon"]), float(p["shape_pt_lat"])))
    formas = []
    for forma, lista in pontos.items():
        lista.sort()
        if len(lista) < 2:
            ctx.relatorio.aviso("traçado com menos de 2 pontos", "shapes.txt", forma)
            continue
        formas.append((rede, forma, _linestring((lon, lat) for _, lon, lat in lista), False))
    validas = {fm[1] for fm in formas}

    # RF03: viagens sem traçado no GTFS recebem um traçado aproximado, a linha reta entre as paragens por ordem.
    # Viagens com a mesma sequência de paragens partilham o mesmo traçado.
    coordenadas = {s["stop_id"]: (float(s["stop_lon"]), float(s["stop_lat"])) for s in f["stops.txt"]
                   if _coordenada(s.get("stop_lat", ""), 90) is not None and _coordenada(s.get("stop_lon", ""), 180) is not None}
    horarios: dict[str, list[tuple[int, str]]] = {}
    for st in f["stop_times.txt"]:
        horarios.setdefault(st["trip_id"], []).append((int(st["stop_sequence"]), st["stop_id"]))
    aproximadas: dict[tuple[str, ...], str] = {}
    linhas_aproximadas: set[str] = set()
    forma_da_viagem: dict[str, str | None] = {}
    for t in f["trips.txt"]:
        if t.get("shape_id") in validas:
            forma_da_viagem[t["trip_id"]] = t["shape_id"]
            continue
        sequencia = tuple(paragem for _, paragem in sorted(horarios.get(t["trip_id"], [])) if paragem in coordenadas)
        if len(sequencia) < 2:
            forma_da_viagem[t["trip_id"]] = None
            continue
        if sequencia not in aproximadas:
            aproximadas[sequencia] = f"aprox-{t['route_id']}-{len(aproximadas) + 1}"
            formas.append((rede, aproximadas[sequencia], _linestring(coordenadas[p] for p in sequencia), True))
            linhas_aproximadas.add(t["route_id"])
        forma_da_viagem[t["trip_id"]] = aproximadas[sequencia]
    if aproximadas:
        linhas = sorted(linhas_aproximadas)
        ctx.relatorio.aviso("traçado aproximado gerado a partir das paragens", "shapes.txt",
                            f"{len(aproximadas)} traçados para as linhas {', '.join(linhas[:EXEMPLOS_MAX])}")
    ctx.registos["forma"] = formas

    ctx.registos["viagem"] = [
        (rede, t["trip_id"], t["route_id"], t["service_id"],
         int(float(t["direction_id"])) if t.get("direction_id") else None,
         forma_da_viagem.get(t["trip_id"]), t.get("trip_headsign") or None)
        for t in f["trips.txt"]]
    ctx.registos["passagem"] = [
        (rede, st["trip_id"], int(st["stop_sequence"]), st["stop_id"],
         _segundos(st["arrival_time"]) if st.get("arrival_time") else None,
         _segundos(st["departure_time"]) if st.get("departure_time") else None)
        for st in f["stop_times.txt"]]
    return ctx


COLUNAS = {
    "paragem": ("rede", "id", "nome", "posicao"),
    "linha": ("rede", "id", "nome_curto", "nome", "cor"),
    "forma": ("rede", "id", "tracado", "aproximado"),
    "viagem": ("rede", "id", "linha", "servico", "sentido", "forma", "destino"),
    "passagem": ("rede", "viagem", "sequencia", "paragem", "chegada_s", "partida_s"),
}


class Carregador(Protocol):
    def substituir(self, rede: str, nome: str, registos: dict[str, list[tuple]]) -> None: ...


def carregar_com(carregador: Carregador) -> Callable[[Contexto], Contexto]:
    def carregar(ctx: Contexto) -> Contexto:
        """Filtro 4: substitui os dados da rede numa só transação."""
        carregador.substituir(ctx.rede, ctx.nome_rede, ctx.registos)
        return ctx
    return carregar


def executar(ctx: Contexto, filtros: Iterable[Callable[[Contexto], Contexto]]) -> Contexto:
    """Corre os filtros por ordem e mede cada fase. ImportacaoInvalida para o pipeline."""
    for filtro in filtros:
        inicio = time.perf_counter()
        try:
            ctx = filtro(ctx)
        finally:
            ctx.fases.append({"fase": filtro.__name__, "duracao_s": round(time.perf_counter() - inicio, 3)})
    return ctx


# ---------------------------------------------------------------- dados (PostgreSQL/PostGIS)

ESQUEMA = """
CREATE TABLE IF NOT EXISTS forma (
    rede     TEXT NOT NULL REFERENCES rede(id),
    id       TEXT NOT NULL,
    tracado  GEOMETRY(LineString, 4326) NOT NULL,
    aproximado BOOLEAN NOT NULL DEFAULT FALSE,   -- RF03: gerado a partir das paragens
    PRIMARY KEY (rede, id)
);
ALTER TABLE forma ADD COLUMN IF NOT EXISTS aproximado BOOLEAN NOT NULL DEFAULT FALSE;
CREATE TABLE IF NOT EXISTS viagem (
    rede     TEXT NOT NULL REFERENCES rede(id),
    id       TEXT NOT NULL,
    linha    TEXT NOT NULL,
    servico  TEXT NOT NULL,
    sentido  SMALLINT,
    forma    TEXT,
    destino  TEXT,
    PRIMARY KEY (rede, id)
);
CREATE TABLE IF NOT EXISTS passagem (
    rede       TEXT NOT NULL,
    viagem     TEXT NOT NULL,
    sequencia  INTEGER NOT NULL,
    paragem    TEXT NOT NULL,
    chegada_s  INTEGER,
    partida_s  INTEGER,
    PRIMARY KEY (rede, viagem, sequencia)
);
CREATE TABLE IF NOT EXISTS importacao (
    id            BIGSERIAL PRIMARY KEY,
    rede          TEXT NOT NULL,
    origem        TEXT NOT NULL,
    estado        TEXT NOT NULL,
    criada_em     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    terminada_em  TIMESTAMPTZ,
    fases         JSONB NOT NULL DEFAULT '[]'::jsonb,
    erros         JSONB NOT NULL DEFAULT '[]'::jsonb,
    avisos        JSONB NOT NULL DEFAULT '[]'::jsonb,
    contagens     JSONB NOT NULL DEFAULT '{}'::jsonb
);
"""


class PostgresImportacao:
    """Tabelas dos dados de base e registo das importações. Uma ligação por operação (importações são raras)."""

    def __init__(self, conninfo: str):
        self.conninfo = conninfo

    @classmethod
    def de_config(cls) -> PostgresImportacao:
        from psycopg.conninfo import make_conninfo

        return cls(make_conninfo(host=config.DB_HOST, port=config.DB_PORT, dbname=config.DB_NAME,
                                 user=config.DB_USER, password=config.DB_PASSWORD, connect_timeout=3))

    def _ligar(self):
        import psycopg

        return psycopg.connect(self.conninfo)

    def garantir_esquema(self) -> None:
        # O init.sql só corre num volume novo: as tabelas do importador criam-se aqui se faltarem.
        with self._ligar() as conn:
            conn.execute(ESQUEMA)

    # registo das importações
    def criar(self, rede: str, origem: str) -> int | None:
        """Nova importação em curso; None se a rede já tiver uma em curso."""
        with self._ligar() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('importacao'))")
            if conn.execute("SELECT 1 FROM importacao WHERE rede = %s AND estado = 'em_curso'", (rede,)).fetchone():
                return None
            return conn.execute("INSERT INTO importacao (rede, origem, estado) VALUES (%s, %s, 'em_curso') "
                                "RETURNING id", (rede, origem)).fetchone()[0]

    def terminar(self, id_: int, estado: str, fases, erros, avisos, contagens) -> None:
        with self._ligar() as conn:
            conn.execute(
                "UPDATE importacao SET estado = %s, terminada_em = clock_timestamp(), fases = %s, erros = %s, "
                "avisos = %s, contagens = %s WHERE id = %s",
                (estado, json.dumps(fases), json.dumps(erros), json.dumps(avisos), json.dumps(contagens), id_))

    def ler(self, id_: int) -> dict[str, Any] | None:
        with self._ligar() as conn:
            linha = conn.execute(
                "SELECT id, rede, origem, estado, criada_em, terminada_em, fases, erros, avisos, contagens, "
                "EXTRACT(EPOCH FROM COALESCE(terminada_em, clock_timestamp()) - criada_em) "
                "FROM importacao WHERE id = %s", (id_,)).fetchone()
        if not linha:
            return None
        id_, rede, origem, estado, criada, terminada, fases, erros, avisos, contagens, duracao = linha
        return {"id": id_, "rede": rede, "origem": origem, "estado": estado, "criadaEm": criada.isoformat(),
                "terminadaEm": terminada.isoformat() if terminada else None, "duracao_s": round(float(duracao), 3),
                "fases": fases, "erros": erros, "avisos": avisos, "contagens": contagens}

    # dados de base
    def substituir(self, rede: str, nome: str, registos: dict[str, list[tuple]]) -> None:
        with self._ligar() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO rede (id, nome, importada_em) VALUES (%s, %s, now()) "
                        "ON CONFLICT (id) DO UPDATE SET importada_em = now()", (rede, nome))
            for tabela in ("passagem", "viagem", "forma", "linha", "paragem"):
                cur.execute(f"DELETE FROM {tabela} WHERE rede = %s", (rede,))
            for tabela, colunas in COLUNAS.items():
                with cur.copy(f"COPY {tabela} ({', '.join(colunas)}) FROM STDIN") as copia:
                    for r in registos.get(tabela, []):
                        copia.write_row(r)


# ---------------------------------------------------------------- serviço (trabalho em segundo plano)

class RepositorioImportacoes(Protocol):
    def criar(self, rede: str, origem: str) -> int | None: ...
    def terminar(self, id_: int, estado: str, fases, erros, avisos, contagens) -> None: ...
    def ler(self, id_: int) -> dict[str, Any] | None: ...


class ServicoImportacao:
    def __init__(self, repositorio: RepositorioImportacoes, carregador: Carregador,
                 executor: Callable[[Callable[[], None]], Any] | None = None, pasta_gtfs: str | None = None):
        self.repositorio = repositorio
        self.carregador = carregador
        self.pasta_gtfs = pasta_gtfs
        self._executor = executor or _executor_fundo().submit

    def iniciar(self, rede: str) -> int | None:
        origem = origem_da_rede(rede, self.pasta_gtfs)
        id_ = self.repositorio.criar(rede, origem.name)
        if id_ is not None:
            self._executor(lambda: self.correr(id_, rede, origem))
        return id_

    def correr(self, id_: int, rede: str, origem: Path) -> Contexto:
        ctx = Contexto(rede, origem)
        estado = "concluida"
        try:
            executar(ctx, [ler, validar, transformar, carregar_com(self.carregador)])
        except ImportacaoInvalida:
            estado = "invalida"
        except Exception as e:  # noqa: BLE001  (o erro fica no registo da importação)
            estado = "falhou"
            ctx.relatorio.erro("erro inesperado", type(e).__name__, str(e)[:300])
        self.repositorio.terminar(id_, estado, ctx.fases, ctx.relatorio.erros, ctx.relatorio.avisos,
                                  ctx.contagens if estado == "concluida" else {})
        return ctx


@lru_cache
def _executor_fundo() -> ThreadPoolExecutor:
    # Um trabalho de cada vez: a importação não disputa a base de dados consigo própria.
    return ThreadPoolExecutor(max_workers=1, thread_name_prefix="importador")


_esquema_ok = threading.Event()


@lru_cache
def _postgres() -> PostgresImportacao:
    return PostgresImportacao.de_config()


def _bd(operacao: Callable[[], Any]) -> Any:
    import psycopg

    try:
        return operacao()
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="Base de dados indisponível") from None


def get_servico_importacao() -> ServicoImportacao:
    pg = _postgres()
    if not _esquema_ok.is_set():
        _bd(pg.garantir_esquema)
        _esquema_ok.set()
    return ServicoImportacao(pg, pg)


# ---------------------------------------------------------------- apresentação

router = APIRouter(prefix="/admin", tags=["gestão"], dependencies=[Depends(exigir_admin)])


@router.post("/redes/{rede}/importacoes", status_code=202)
def iniciar_importacao(rede: str, servico: ServicoImportacao = Depends(get_servico_importacao)):
    """Inicia a importação da rede GTFS em segundo plano (DC10) e devolve o id para acompanhar o estado."""
    try:
        id_ = _bd(lambda: servico.iniciar(rede))
    except RedeDesconhecida:
        raise HTTPException(status_code=404, detail="Rede desconhecida: não há GTFS em data/gtfs") from None
    if id_ is None:
        raise HTTPException(status_code=409, detail="Já há uma importação em curso para esta rede")
    return JSONResponse({"id": id_, "rede": rede, "estado": "em_curso"}, status_code=202,
                        headers={"Location": f"/admin/importacoes/{id_}"})


@router.get("/importacoes/{id_}")
def estado_importacao(id_: int, servico: ServicoImportacao = Depends(get_servico_importacao)):
    """Estado da importação: em_curso, concluida, invalida (erros de validação) ou falhou."""
    imp = _bd(lambda: servico.repositorio.ler(id_))
    if imp is None:
        raise HTTPException(status_code=404, detail="Importação desconhecida")
    return imp


# ---------------------------------------------------------------- linha de comandos

def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("uso: python -m app.importador <rede>", file=sys.stderr)
        return 2
    servico = get_servico_importacao()
    servico._executor = lambda tarefa: tarefa()
    id_ = servico.iniciar(argv[0])
    if id_ is None:
        print("Já há uma importação em curso para esta rede", file=sys.stderr)
        return 1
    imp = servico.repositorio.ler(id_)
    print(json.dumps(imp, ensure_ascii=False, indent=2))
    return 0 if imp["estado"] == "concluida" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
