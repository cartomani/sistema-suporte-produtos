-- Tabela de usuários (login do sistema).
-- A senha NUNCA é guardada em texto claro: guardamos só o hash dela,
-- gerado com werkzeug.security.generate_password_hash.
CREATE TABLE IF NOT EXISTS usuarios (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario    TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL
);

-- Tabela de produtos (o cadastro que espelha o trabalho no ERP).
CREATE TABLE IF NOT EXISTS produtos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo    TEXT NOT NULL UNIQUE,   -- código interno do produto (não pode repetir)
    nome      TEXT NOT NULL,
    categoria TEXT,
    preco     REAL NOT NULL DEFAULT 0,
    estoque   INTEGER NOT NULL DEFAULT 0
);

-- Tabela de chamados de suporte.
-- produto_id é chave estrangeira: todo chamado pertence a um produto.
-- ON DELETE RESTRICT impede excluir um produto que ainda tem chamados.
CREATE TABLE IF NOT EXISTS chamados (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id     INTEGER NOT NULL,
    titulo         TEXT NOT NULL,
    descricao      TEXT,
    prioridade     TEXT NOT NULL DEFAULT 'Média'
                   CHECK (prioridade IN ('Baixa', 'Média', 'Alta')),
    status         TEXT NOT NULL DEFAULT 'Aberto'
                   CHECK (status IN ('Aberto', 'Em atendimento', 'Resolvido')),
    data_abertura  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (produto_id) REFERENCES produtos (id) ON DELETE RESTRICT
);
