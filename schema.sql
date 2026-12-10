-- Tabela de usuários (login do sistema).
-- A senha NUNCA é guardada em texto claro: guardamos só o hash dela,
-- gerado com werkzeug.security.generate_password_hash.
-- nome é o nome de exibição (ex.: "Ana Souza"); usuario é o login.
-- perfil define o que a pessoa pode fazer no sistema:
--   Administrador -> pode tudo, inclusive gerenciar usuários.
--   Atendente     -> usa o sistema no dia a dia, mas não gerencia usuários.
CREATE TABLE IF NOT EXISTS usuarios (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT NOT NULL,
    usuario    TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    perfil     TEXT NOT NULL DEFAULT 'Atendente'
               CHECK (perfil IN ('Administrador', 'Atendente'))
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
-- estoque_minimo é o nível de alerta: quando o estoque fica abaixo dele,
-- o produto aparece destacado na lista e no painel (aviso de estoque baixo).
CREATE TABLE IF NOT EXISTS produtos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo         TEXT NOT NULL UNIQUE,   -- código interno do produto (não pode repetir)
    nome           TEXT NOT NULL,
    categoria_id   INTEGER,
    preco          REAL NOT NULL DEFAULT 0,
    estoque        INTEGER NOT NULL DEFAULT 0,
    estoque_minimo INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (categoria_id) REFERENCES categorias (id) ON DELETE SET NULL
);

-- Tabela de clientes (quem abre os chamados de suporte).
-- Um cliente pode ter vários chamados; um chamado pertence a um cliente.
-- ON DELETE SET NULL: se um cliente for apagado, os chamados dele ficam
-- sem cliente (não são apagados junto).
CREATE TABLE IF NOT EXISTS clientes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    nome     TEXT NOT NULL,
    telefone TEXT,
    email    TEXT
);

-- Tabela de chamados de suporte.
-- produto_id é chave estrangeira: todo chamado pertence a um produto.
-- ON DELETE RESTRICT impede excluir um produto que ainda tem chamados.
-- Status possíveis: Aberto -> Em atendimento -> Resolvido -> Fechado.
-- cliente_id: quem pediu o suporte (opcional).
-- responsavel_id: o usuário responsável por resolver (opcional).
--   ON DELETE SET NULL: se o usuário for apagado, o chamado fica sem
--   responsável em vez de ser apagado.
-- data_limite: prazo para resolver, no formato AAAA-MM-DD (opcional).
--   Um chamado com prazo vencido e ainda aberto/em atendimento é
--   considerado "atrasado" (o sistema calcula isso na hora de mostrar).
CREATE TABLE IF NOT EXISTS chamados (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id     INTEGER NOT NULL,
    cliente_id     INTEGER,
    responsavel_id INTEGER,
    titulo         TEXT NOT NULL,
    descricao      TEXT,
    prioridade     TEXT NOT NULL DEFAULT 'Média'
                   CHECK (prioridade IN ('Baixa', 'Média', 'Alta')),
    status         TEXT NOT NULL DEFAULT 'Aberto'
                   CHECK (status IN ('Aberto', 'Em atendimento', 'Resolvido', 'Fechado')),
    data_abertura  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    data_limite    TEXT,
    FOREIGN KEY (produto_id) REFERENCES produtos (id) ON DELETE RESTRICT,
    FOREIGN KEY (cliente_id) REFERENCES clientes (id) ON DELETE SET NULL,
    FOREIGN KEY (responsavel_id) REFERENCES usuarios (id) ON DELETE SET NULL
);

-- Tabela de comentários de um chamado (a conversa do atendimento).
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

-- Tabela de histórico do chamado (o registro automático do que aconteceu).
-- Diferente dos comentários (que a pessoa escreve), aqui o sistema mesmo
-- anota cada mudança: criação, troca de status, troca de responsável e
-- mudança de prazo — sempre com data, hora e quem fez.
-- É a "auditoria" do chamado: dá para reconstruir tudo o que aconteceu.
CREATE TABLE IF NOT EXISTS chamado_historico (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    chamado_id   INTEGER NOT NULL,
    autor        TEXT NOT NULL,
    acao         TEXT NOT NULL,
    data_criacao TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (chamado_id) REFERENCES chamados (id) ON DELETE CASCADE
);
