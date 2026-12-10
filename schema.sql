-- Tabela de usuários (login do sistema).
-- A senha NUNCA é guardada em texto claro: guardamos só o hash dela,
-- gerado com werkzeug.security.generate_password_hash.
CREATE TABLE IF NOT EXISTS usuarios (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario    TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL
);

-- Tabela de categorias de produtos.
-- Separar a categoria numa tabela própria é "normalização": o nome da
-- categoria existe uma só vez no banco, e cada produto aponta para ela.
-- Assim o painel consegue contar quantos produtos há por categoria e
-- a lista de produtos pode filtrar por categoria.
CREATE TABLE IF NOT EXISTS categorias (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE
);

-- Tabela de produtos (o cadastro que espelha o trabalho no ERP).
-- categoria_id é chave estrangeira: todo produto pertence a uma categoria.
-- ON DELETE SET NULL: se uma categoria for apagada, o produto fica sem
-- categoria (não é apagado junto).
CREATE TABLE IF NOT EXISTS produtos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo       TEXT NOT NULL UNIQUE,   -- código interno do produto (não pode repetir)
    nome         TEXT NOT NULL,
    categoria_id INTEGER,
    preco        REAL NOT NULL DEFAULT 0,
    estoque      INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (categoria_id) REFERENCES categorias (id) ON DELETE SET NULL
);

-- Tabela de chamados de suporte.
-- produto_id é chave estrangeira: todo chamado pertence a um produto.
-- ON DELETE RESTRICT impede excluir um produto que ainda tem chamados.
-- Status possíveis: Aberto -> Em atendimento -> Resolvido -> Fechado.
CREATE TABLE IF NOT EXISTS chamados (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id     INTEGER NOT NULL,
    titulo         TEXT NOT NULL,
    descricao      TEXT,
    prioridade     TEXT NOT NULL DEFAULT 'Média'
                   CHECK (prioridade IN ('Baixa', 'Média', 'Alta')),
    status         TEXT NOT NULL DEFAULT 'Aberto'
                   CHECK (status IN ('Aberto', 'Em atendimento', 'Resolvido', 'Fechado')),
    data_abertura  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (produto_id) REFERENCES produtos (id) ON DELETE RESTRICT
);

-- Tabela de comentários de um chamado (o histórico da conversa).
-- chamado_id é chave estrangeira: todo comentário pertence a um chamado.
-- ON DELETE CASCADE: ao apagar um chamado, os comentários dele somem junto.
CREATE TABLE IF NOT EXISTS chamado_comentarios (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    chamado_id   INTEGER NOT NULL,
    autor        TEXT NOT NULL DEFAULT 'demo',
    texto        TEXT NOT NULL,
    data_criacao TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (chamado_id) REFERENCES chamados (id) ON DELETE CASCADE
);
