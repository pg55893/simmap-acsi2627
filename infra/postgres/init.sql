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

-- P2 Cenários
CREATE TABLE IF NOT EXISTS cenario (
    id          BIGSERIAL PRIMARY KEY,
    rede        TEXT NOT NULL REFERENCES rede(id),
    nome        TEXT NOT NULL,
    parametros  JSONB NOT NULL DEFAULT '{}'::jsonb,
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);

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

-- P5/P7 Chaves de API (M05). Guardar só o hash da chave (DC11: dados pessoais mínimos).
CREATE TABLE IF NOT EXISTS chave_api (
    hash        TEXT PRIMARY KEY,
    consumidor  TEXT NOT NULL,
    ativa       BOOLEAN NOT NULL DEFAULT TRUE,
    criada_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO rede (id, nome) VALUES ('guimabus', 'Guimabus (Guimarães)') ON CONFLICT DO NOTHING;
