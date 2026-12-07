-- =============================================================================
-- V1: tabelas do paystream-lab
-- Modelo baseado na Pix API do Bacen (visão do recebedor).
-- Ordem de criação: cob -> pix -> devolucao (cada uma depende da anterior).
-- Descrição completa do modelo: docs/modelo-de-dados.md
-- =============================================================================


-- -----------------------------------------------------------------------------
-- cob: cobrança Pix imediata criada pela loja (recurso /cob da API)
-- -----------------------------------------------------------------------------
CREATE TABLE cob (
    txid                  text           PRIMARY KEY
                          CHECK (txid ~ '^[a-zA-Z0-9]{26,35}$'),  -- padrão da API
    revisao               integer        NOT NULL DEFAULT 0,      -- começa em 0
    status                text           NOT NULL
                          CHECK (status IN ('ATIVA', 'CONCLUIDA',
                                            'REMOVIDA_PELO_USUARIO_RECEBEDOR',
                                            'REMOVIDA_PELO_PSP')),
    chave                 varchar(77)    NOT NULL,                -- limite da API
    calendario_criacao    timestamptz    NOT NULL,
    calendario_expiracao  integer        NOT NULL DEFAULT 86400,  -- 86400 s = 24 h
    valor_original        numeric(12,2)  NOT NULL
                          CHECK (valor_original > 0),
    solicitacao_pagador   varchar(140),                           -- opcional
    criado_em             timestamptz    NOT NULL,                -- técnica
    atualizado_em         timestamptz    NOT NULL                 -- técnica
);

COMMENT ON TABLE cob IS
    'Cobrança Pix imediata criada pela loja (recebedor). Corresponde ao recurso cob da Pix API. A cobrança é anônima: o projeto não usa o bloco devedor.';
COMMENT ON COLUMN cob.txid IS
    'Identificador da cobrança, criado pelo recebedor (26 a 35 caracteres alfanuméricos). O simulador gera um UUID em hexadecimal.';
COMMENT ON COLUMN cob.revisao IS
    'Versão da cobrança. Começa em 0 e aumenta 1 a cada alteração. A cobrança vira CONCLUIDA com revisao + 1 quando o Pix é recebido.';
COMMENT ON COLUMN cob.status IS
    'Situação do registro: ATIVA, CONCLUIDA, REMOVIDA_PELO_USUARIO_RECEBEDOR ou REMOVIDA_PELO_PSP. Descreve o registro, não indica se a cobrança expirou.';
COMMENT ON COLUMN cob.chave IS
    'Chave Pix do recebedor (até 77 caracteres, limite da API). No projeto, sempre sintética.';
COMMENT ON COLUMN cob.calendario_criacao IS
    'Momento em que a cobrança foi criada, conforme o campo calendario.criacao da API.';
COMMENT ON COLUMN cob.calendario_expiracao IS
    'Tempo de vida da cobrança em segundos, contado a partir da criação (calendario.expiracao). Padrão: 86400 (24 horas).';
COMMENT ON COLUMN cob.valor_original IS
    'Valor original da cobrança em reais (valor.original da API). Deve ser maior que zero.';
COMMENT ON COLUMN cob.solicitacao_pagador IS
    'Texto livre mostrado ao pagador (até 140 caracteres). Opcional.';
COMMENT ON COLUMN cob.criado_em IS
    'Coluna técnica (não existe na API). Horário do evento de criação, preenchido pelo simulador.';
COMMENT ON COLUMN cob.atualizado_em IS
    'Coluna técnica (não existe na API). Horário da última alteração, preenchido pelo simulador.';


-- -----------------------------------------------------------------------------
-- pix: Pix efetivamente recebido, ligado a uma cobrança (recurso /pix da API)
-- Tabela só de INSERT: o Pix recebido não é alterado depois.
-- -----------------------------------------------------------------------------
CREATE TABLE pix (
    end_to_end_id  char(32)       PRIMARY KEY,
    txid           text           NOT NULL REFERENCES cob (txid),
    valor          numeric(12,2)  NOT NULL CHECK (valor > 0),
    horario        timestamptz    NOT NULL,
    chave          varchar(77)    NOT NULL,
    info_pagador   varchar(140),                                  -- opcional
    criado_em      timestamptz    NOT NULL,                       -- técnica
    atualizado_em  timestamptz    NOT NULL                        -- técnica
);

COMMENT ON TABLE pix IS
    'Pix recebido pela loja, sempre associado a uma cobrança pelo txid. Só recebe INSERT: depois de gravado, não é alterado.';
COMMENT ON COLUMN pix.end_to_end_id IS
    'Identificador único do Pix no sistema (endToEndId da API), com 32 caracteres. Convenção do projeto: E + ISPB fictício de 8 dígitos + aaaammddhhmm + 11 caracteres alfanuméricos (padrão observado nos exemplos da API, não definido nela).';
COMMENT ON COLUMN pix.txid IS
    'Cobrança que originou este Pix. Obrigatório neste projeto, que só trabalha com Pix de cobrança.';
COMMENT ON COLUMN pix.valor IS
    'Valor recebido em reais. Deve ser maior que zero.';
COMMENT ON COLUMN pix.horario IS
    'Momento em que o Pix foi recebido, conforme o campo horario da API.';
COMMENT ON COLUMN pix.chave IS
    'Chave Pix do recebedor que recebeu o pagamento (até 77 caracteres).';
COMMENT ON COLUMN pix.info_pagador IS
    'Texto livre informado pelo pagador (até 140 caracteres). Opcional.';
COMMENT ON COLUMN pix.criado_em IS
    'Coluna técnica (não existe na API). Horário do evento de recebimento, preenchido pelo simulador.';
COMMENT ON COLUMN pix.atualizado_em IS
    'Coluna técnica (não existe na API). Sempre igual a criado_em, pois o Pix só recebe INSERT.';


-- -----------------------------------------------------------------------------
-- devolucao: estorno, total ou parcial, de um Pix recebido
-- Um Pix pode ter de 0 a N devoluções.
-- -----------------------------------------------------------------------------
CREATE TABLE devolucao (
    end_to_end_id        char(32)       NOT NULL REFERENCES pix (end_to_end_id),
    id                   varchar(35)    NOT NULL CHECK (length(id) >= 1),
    rtr_id               char(32)       NOT NULL,
    valor                numeric(12,2)  NOT NULL CHECK (valor > 0),
    natureza             text           NOT NULL
                         CHECK (natureza IN ('ORIGINAL', 'RETIRADA')),
    descricao            varchar(140),                            -- opcional
    horario_solicitacao  timestamptz    NOT NULL,
    horario_liquidacao   timestamptz,                             -- vazio até liquidar
    status               text           NOT NULL
                         CHECK (status IN ('EM_PROCESSAMENTO', 'DEVOLVIDO',
                                           'NAO_REALIZADO')),
    motivo               varchar(140),                            -- opcional
    criado_em            timestamptz    NOT NULL,                 -- técnica
    atualizado_em        timestamptz    NOT NULL,                 -- técnica
    PRIMARY KEY (end_to_end_id, id)                               -- chave composta
);

COMMENT ON TABLE devolucao IS
    'Devolução (total ou parcial) de um Pix recebido. Um Pix pode ter de 0 a N devoluções. A soma delas não pode passar do valor do Pix; essa regra é garantida pelo simulador, não pelo banco.';
COMMENT ON COLUMN devolucao.end_to_end_id IS
    'Pix que está sendo devolvido. Junto com id, forma a chave primária, como no endereço da API (/pix/{e2eid}/devolucao/{id}).';
COMMENT ON COLUMN devolucao.id IS
    'Identificador da devolução, criado pelo recebedor (1 a 35 caracteres). Só é único dentro do mesmo Pix.';
COMMENT ON COLUMN devolucao.rtr_id IS
    'Identificador da devolução no sistema de pagamentos (rtrId da API), com 32 caracteres.';
COMMENT ON COLUMN devolucao.valor IS
    'Valor devolvido em reais. Deve ser maior que zero.';
COMMENT ON COLUMN devolucao.natureza IS
    'Natureza da devolução conforme a API: ORIGINAL ou RETIRADA. O simulador usa apenas ORIGINAL.';
COMMENT ON COLUMN devolucao.descricao IS
    'Texto livre sobre a devolução (até 140 caracteres). Opcional.';
COMMENT ON COLUMN devolucao.horario_solicitacao IS
    'Momento em que a devolução foi solicitada.';
COMMENT ON COLUMN devolucao.horario_liquidacao IS
    'Momento em que a devolução foi concluída. Vazio enquanto não liquidada.';
COMMENT ON COLUMN devolucao.status IS
    'Situação da devolução: EM_PROCESSAMENTO, DEVOLVIDO ou NAO_REALIZADO.';
COMMENT ON COLUMN devolucao.motivo IS
    'Detalha o status final, por exemplo o motivo de NAO_REALIZADO (até 140 caracteres). Opcional.';
COMMENT ON COLUMN devolucao.criado_em IS
    'Coluna técnica (não existe na API). Horário do evento de criação, preenchido pelo simulador.';
COMMENT ON COLUMN devolucao.atualizado_em IS
    'Coluna técnica (não existe na API). Horário da última alteração, preenchido pelo simulador.';


-- -----------------------------------------------------------------------------
-- Índice: o Postgres não cria índice automaticamente para chaves estrangeiras.
-- Acelera a busca dos Pix de uma cobrança e os JOINs entre cob e pix.
-- (devolucao não precisa: end_to_end_id já é a 1ª coluna da chave primária)
-- -----------------------------------------------------------------------------
CREATE INDEX idx_pix_txid ON pix (txid);

COMMENT ON INDEX idx_pix_txid IS
    'Acelera consultas e JOINs por txid na tabela pix.';
