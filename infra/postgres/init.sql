-- SimMAP: esquema inicial (PostgreSQL + PostGIS). Executado só na primeira criação do volume.
CREATE EXTENSION IF NOT EXISTS postgis;

-- P1 Dados de base (preenchido pelo importador GTFS, DC10)
CREATE TABLE IF NOT EXISTS rede (
    id          TEXT PRIMARY KEY,
    nome        TEXT NOT NULL,
    importada_em TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS paragem (
    rede     TEXT NOT NULL REFERENCES rede(id),
    id       TEXT NOT NULL,
    nome     TEXT NOT NULL,
    posicao  GEOMETRY(Point, 4326) NOT NULL,
    PRIMARY KEY (rede, id)
);

CREATE TABLE IF NOT EXISTS linha (
    rede        TEXT NOT NULL REFERENCES rede(id),
    id          TEXT NOT NULL,
    nome_curto  TEXT,
    nome        TEXT,
    cor         TEXT,
    PRIMARY KEY (rede, id)
);

-- Traçados, viagens, horários e registo das importações (importador, issue #7). A API cria estas tabelas no
-- arranque do importador se a base de dados for anterior (app/importador.py, ESQUEMA).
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

-- P2 Cenários: o motor de simulação lê o cenário ativo de cada rede em cada ciclo.
-- Parâmetros (JSON): ver docs/contratos.md. Mudar de cenário: ./scripts/cenario.sh <nome>
CREATE TABLE IF NOT EXISTS cenario (
    id          BIGSERIAL PRIMARY KEY,
    rede        TEXT NOT NULL REFERENCES rede(id),
    nome        TEXT NOT NULL,
    descricao   TEXT,
    parametros  JSONB NOT NULL DEFAULT '{}'::jsonb,
    ativo       BOOLEAN NOT NULL DEFAULT FALSE,
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (rede, nome)
);
-- No máximo um cenário ativo por rede
CREATE UNIQUE INDEX IF NOT EXISTS cenario_um_ativo_por_rede ON cenario (rede) WHERE ativo;

-- P3 Gravador de histórico (sem FK para não travar a escrita no pipeline)
CREATE TABLE IF NOT EXISTS historico_estado (
    id        BIGSERIAL PRIMARY KEY,
    rede      TEXT NOT NULL,
    veiculo   TEXT NOT NULL,
    viagem    TEXT,
    linha     TEXT,
    instante  TIMESTAMPTZ NOT NULL,
    atraso    INTEGER NOT NULL DEFAULT 0,
    origem    TEXT NOT NULL,
    posicao   GEOMETRY(Point, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS historico_rede_instante ON historico_estado (rede, instante);
CREATE INDEX IF NOT EXISTS historico_posicao ON historico_estado USING GIST (posicao);

-- P4 Indicadores: uma linha por linha de autocarro (e '*' para a rede) e por janela de 5 min
CREATE TABLE IF NOT EXISTS indicador_linha (
    id                BIGSERIAL PRIMARY KEY,
    rede              TEXT NOT NULL,
    linha             TEXT NOT NULL,
    inicio            TIMESTAMPTZ NOT NULL,
    fim               TIMESTAMPTZ NOT NULL,
    observacoes       INTEGER NOT NULL,
    veiculos          INTEGER NOT NULL,
    atraso_medio_s    NUMERIC(8,1) NOT NULL,
    pontualidade_pct  NUMERIC(5,1) NOT NULL
);
CREATE INDEX IF NOT EXISTS indicador_rede_fim ON indicador_linha (rede, fim);

-- P5/P7 Chaves de API (M05). Guardar só o hash da chave (DC11: dados pessoais mínimos).
CREATE TABLE IF NOT EXISTS chave_api (
    hash        TEXT PRIMARY KEY,
    consumidor  TEXT NOT NULL,
    ativa       BOOLEAN NOT NULL DEFAULT TRUE,
    criada_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Chave de administrador: acesso aos endpoints de gestão /admin (#17)
    admin       BOOLEAN NOT NULL DEFAULT FALSE
);

-- Registo de cada simulação (RNF18, M13): início e fim de cada cenário, trocas de fonte, erros e recuperações.
-- A API cria a tabela no arranque se a base de dados for anterior (app/gestao.py, ESQUEMA_REGISTO).
CREATE TABLE IF NOT EXISTS registo_simulacao (
    id        BIGSERIAL PRIMARY KEY,
    rede      TEXT NOT NULL,
    instante  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    tipo      TEXT NOT NULL,
    cenario   TEXT,
    detalhe   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS registo_simulacao_rede ON registo_simulacao (rede, id DESC);

INSERT INTO rede (id, nome) VALUES ('guimabus', 'Guimabus (Guimarães)') ON CONFLICT DO NOTHING;

-- Cenários de exemplo da Guimabus (linhas pelo route_id: GUI1 = linha 003, GUI2 = linha 004)
INSERT INTO cenario (rede, nome, descricao, parametros, ativo) VALUES
  ('guimabus', 'normal', 'Dia útil sem perturbações',
   '{"veiculos": 30, "atrasoMedioS": 30, "variacaoAtrasoS": 12, "velocidade": 1.0}', TRUE),
  ('guimabus', 'hora-de-ponta', 'Mais veículos, trânsito lento e atrasos maiores',
   '{"veiculos": 60, "atrasoMedioS": 240, "variacaoAtrasoS": 25, "velocidade": 0.7}', FALSE),
  ('guimabus', 'perturbacao-linha', 'Linha 003 cortada; linha 004 desviada com 10 min de atraso',
   '{"veiculos": 30, "atrasoMedioS": 30, "variacaoAtrasoS": 12, "velocidade": 1.0, "linhasSuspensas": ["GUI1"], "atrasoExtraLinhas": {"GUI2": 600}}', FALSE),
  ('guimabus', 'carga-rnf13', 'Teste de carga: 300 veículos (RNF13)',
   '{"veiculos": 300, "atrasoMedioS": 30, "variacaoAtrasoS": 12, "velocidade": 1.0}', FALSE)
ON CONFLICT (rede, nome) DO NOTHING;
