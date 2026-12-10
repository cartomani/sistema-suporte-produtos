"""
Sistema de Suporte e Cadastro de Produtos
=========================================
Aplicação web simples feita com Flask (Python) + SQLite.

O que o sistema faz:
  1. Cadastro de produtos (código, nome, categoria, preço e estoque)
     -> espelha o trabalho de cadastro de produtos no ERP.
  2. Chamados de suporte vinculados a um produto (título, descrição,
     prioridade e status: Aberto / Em atendimento / Resolvido).
  3. Segurança básica: login com senha guardada com hash (nunca em
     texto claro), sessão de usuário, validação das entradas e
     consultas parametrizadas (proteção contra SQL injection).

Como rodar (resumo — o passo a passo está no README.md):
  python -m venv venv
  venv\Scripts\activate        (no Windows)
  source venv/bin/activate     (no Linux/Mac)
  pip install -r requirements.txt
  python seed.py               (cria o banco com dados de exemplo)
  python app.py                (abre em http://127.0.0.1:5000)
"""

import os
import sqlite3
from functools import wraps

from flask import Flask, g, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

# ---------------------------------------------------------------------------
# Configuração da aplicação
# ---------------------------------------------------------------------------
app = Flask(__name__)

# Chave secreta: usada pelo Flask para assinar a sessão (o "login" do usuário).
# Em produção ela deve vir de uma variável de ambiente, nunca fixa no código.
# Aqui ela fica fixa só para o projeto rodar fácil no computador de quem estuda.
app.secret_key = "troque-esta-chave-por-uma-senha-forte"

# Caminho do arquivo do banco de dados (SQLite = um arquivo só, sem servidor).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")


# ---------------------------------------------------------------------------
# Banco de dados
# ---------------------------------------------------------------------------
def get_db():
    """Abre (ou reaproveita) a conexão com o banco para esta requisição.

    O objeto `g` do Flask guarda coisas que duram só uma requisição,
    então a conexão é criada uma vez e reutilizada nas rotas.
    """
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        # Faz as linhas voltarem como dicionário (row["nome"]) em vez de tupla.
        g.db.row_factory = sqlite3.Row
        # Liga a verificação de chave estrangeira (por padrão o SQLite deixa desligada).
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    """Fecha a conexão com o banco no fim de cada requisição."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Cria as tabelas do banco a partir do arquivo schema.sql."""
    db = get_db()
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        db.executescript(f.read())
    db.commit()


# ---------------------------------------------------------------------------
# Login e segurança
# ---------------------------------------------------------------------------
def login_obrigatorio(f):
    """Decorador: só deixa entrar na rota se o usuário estiver logado.

    Uso: coloque @login_obrigatorio logo acima de def nome_da_rota():
    Se não estiver logado, manda para a página de login.
    """
    @wraps(f)
    def decorada(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Faça login para continuar.", "erro")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorada


# ---------------------------------------------------------------------------
# Rotas — páginas do sistema
# ---------------------------------------------------------------------------
@app.route("/")
@login_obrigatorio
def dashboard():
    """Página inicial: contagens do sistema (o painel)."""
    db = get_db()
    total_produtos = db.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
    chamados_abertos = db.execute(
        "SELECT COUNT(*) FROM chamados WHERE status IN ('Aberto', 'Em atendimento')"
    ).fetchone()[0]
    chamados_resolvidos = db.execute(
        "SELECT COUNT(*) FROM chamados WHERE status = 'Resolvido'"
    ).fetchone()[0]
    # Últimos 5 chamados, com o nome do produto junto (JOIN).
    ultimos_chamados = db.execute(
        """
        SELECT c.id, c.titulo, c.prioridade, c.status, c.data_abertura, p.nome AS produto
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        ORDER BY c.id DESC
        LIMIT 5
        """
    ).fetchall()
    return render_template(
        "dashboard.html",
        total_produtos=total_produtos,
        chamados_abertos=chamados_abertos,
        chamados_resolvidos=chamados_resolvidos,
        ultimos_chamados=ultimos_chamados,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    """Página de login. GET mostra o formulário; POST verifica usuário e senha."""
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        senha = request.form.get("senha", "")

        db = get_db()
        # Consulta parametrizada: o "?" é preenchido pelo sqlite3 de forma
        # segura. Nunca monte SQL juntando texto do usuário com "+" ou f-string,
        # porque isso abre a porta para SQL injection.
        user = db.execute(
            "SELECT * FROM usuarios WHERE usuario = ?", (usuario,)
        ).fetchone()

        # check_password_hash compara a senha digitada com o hash guardado.
        # A senha em si nunca é guardada no banco, só o hash dela.
        if user and check_password_hash(user["senha_hash"], senha):
            session["usuario_id"] = user["id"]
            session["usuario_nome"] = user["usuario"]
            flash(f"Bem-vindo(a), {user['usuario']}!", "sucesso")
            return redirect(url_for("dashboard"))

        flash("Usuário ou senha incorretos.", "erro")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Encerra a sessão (limpa os dados de login) e volta para o login."""
    session.clear()
    flash("Você saiu do sistema.", "sucesso")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Produtos — CRUD (Criar, Ler, Atualizar, Excluir)
# ---------------------------------------------------------------------------
@app.route("/produtos")
@login_obrigatorio
def listar_produtos():
    """Lista todos os produtos, do mais recente para o mais antigo."""
    db = get_db()
    produtos = db.execute("SELECT * FROM produtos ORDER BY id DESC").fetchall()
    return render_template("produtos.html", produtos=produtos)


@app.route("/produtos/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo_produto():
    """Formulário de cadastro de produto. GET mostra; POST salva no banco."""
    if request.method == "POST":
        codigo = request.form.get("codigo", "").strip()
        nome = request.form.get("nome", "").strip()
        categoria = request.form.get("categoria", "").strip()
        preco = request.form.get("preco", "").strip()
        estoque = request.form.get("estoque", "").strip()

        # Validação das entradas: nada de campo obrigatório vazio e
        # preço/estoque precisam ser números válidos.
        erro = validar_produto(codigo, nome, preco, estoque)
        if erro:
            flash(erro, "erro")
            return render_template(
                "produto_form.html", produto=request.form, titulo="Novo produto"
            )

        db = get_db()
        try:
            db.execute(
                "INSERT INTO produtos (codigo, nome, categoria, preco, estoque)"
                " VALUES (?, ?, ?, ?, ?)",
                (codigo, nome, categoria, float(preco.replace(",", ".")), int(estoque)),
            )
            db.commit()
        except sqlite3.IntegrityError:
            # O código do produto é único no banco; se repetir, o SQLite avisa.
            flash(f"Já existe um produto com o código {codigo}.", "erro")
            return render_template(
                "produto_form.html", produto=request.form, titulo="Novo produto"
            )

        flash(f"Produto {nome} cadastrado com sucesso!", "sucesso")
        return redirect(url_for("listar_produtos"))

    return render_template("produto_form.html", produto={}, titulo="Novo produto")


@app.route("/produtos/<int:produto_id>/editar", methods=["GET", "POST"])
@login_obrigatorio
def editar_produto(produto_id):
    """Edita um produto existente. O formulário já vem preenchido."""
    db = get_db()
    produto = db.execute(
        "SELECT * FROM produtos WHERE id = ?", (produto_id,)
    ).fetchone()
    if produto is None:
        flash("Produto não encontrado.", "erro")
        return redirect(url_for("listar_produtos"))

    if request.method == "POST":
        codigo = request.form.get("codigo", "").strip()
        nome = request.form.get("nome", "").strip()
        categoria = request.form.get("categoria", "").strip()
        preco = request.form.get("preco", "").strip()
        estoque = request.form.get("estoque", "").strip()

        erro = validar_produto(codigo, nome, preco, estoque)
        if erro:
            flash(erro, "erro")
            return render_template(
                "produto_form.html", produto=request.form, titulo="Editar produto"
            )

        try:
            db.execute(
                "UPDATE produtos SET codigo = ?, nome = ?, categoria = ?,"
                " preco = ?, estoque = ? WHERE id = ?",
                (codigo, nome, categoria, float(preco.replace(",", ".")), int(estoque), produto_id),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash(f"Já existe outro produto com o código {codigo}.", "erro")
            return render_template(
                "produto_form.html", produto=request.form, titulo="Editar produto"
            )

        flash(f"Produto {nome} atualizado com sucesso!", "sucesso")
        return redirect(url_for("listar_produtos"))

    return render_template("produto_form.html", produto=produto, titulo="Editar produto")


@app.route("/produtos/<int:produto_id>/excluir", methods=["POST"])
@login_obrigatorio
def excluir_produto(produto_id):
    """Exclui um produto. Só aceita POST (nunca por link GET), para evitar
    exclusão acidental. Se houver chamados ligados ao produto, o banco
    impede a exclusão (chave estrangeira) e avisamos o usuário."""
    db = get_db()
    try:
        db.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))
        db.commit()
        flash("Produto excluído.", "sucesso")
    except sqlite3.IntegrityError:
        flash("Não é possível excluir: existem chamados vinculados a este produto.", "erro")
    return redirect(url_for("listar_produtos"))


def validar_produto(codigo, nome, preco, estoque):
    """Valida os campos do formulário de produto.

    Retorna uma mensagem de erro (texto) se algo estiver errado,
    ou None se estiver tudo certo.
    """
    if not codigo or not nome:
        return "Código e nome são obrigatórios."
    try:
        valor = float(preco.replace(",", "."))
        if valor < 0:
            return "O preço não pode ser negativo."
    except ValueError:
        return "O preço precisa ser um número (ex.: 49.90)."
    try:
        quantidade = int(estoque)
        if quantidade < 0:
            return "O estoque não pode ser negativo."
    except ValueError:
        return "O estoque precisa ser um número inteiro (ex.: 10)."
    return None


# ---------------------------------------------------------------------------
# Chamados — suporte técnico vinculado a um produto
# ---------------------------------------------------------------------------
@app.route("/chamados")
@login_obrigatorio
def listar_chamados():
    """Lista todos os chamados, com o nome do produto de cada um."""
    db = get_db()
    chamados = db.execute(
        """
        SELECT c.id, c.titulo, c.prioridade, c.status, c.data_abertura, p.nome AS produto
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        ORDER BY c.id DESC
        """
    ).fetchall()
    return render_template("chamados.html", chamados=chamados)


@app.route("/chamados/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo_chamado():
    """Abre um chamado para um produto. GET mostra o formulário; POST salva."""
    db = get_db()
    produtos = db.execute("SELECT id, nome FROM produtos ORDER BY nome").fetchall()

    if not produtos:
        flash("Cadastre um produto antes de abrir um chamado.", "erro")
        return redirect(url_for("listar_produtos"))

    if request.method == "POST":
        produto_id = request.form.get("produto_id", "")
        titulo = request.form.get("titulo", "").strip()
        descricao = request.form.get("descricao", "").strip()
        prioridade = request.form.get("prioridade", "Média")

        if not titulo:
            flash("O título do chamado é obrigatório.", "erro")
            return render_template(
                "chamado_form.html", produtos=produtos, chamado=request.form
            )
        if prioridade not in ("Baixa", "Média", "Alta"):
            flash("Prioridade inválida.", "erro")
            return render_template(
                "chamado_form.html", produtos=produtos, chamado=request.form
            )

        db.execute(
            "INSERT INTO chamados (produto_id, titulo, descricao, prioridade, status)"
            " VALUES (?, ?, ?, ?, 'Aberto')",
            (produto_id, titulo, descricao, prioridade),
        )
        db.commit()
        flash("Chamado aberto com sucesso!", "sucesso")
        return redirect(url_for("listar_chamados"))

    return render_template("chamado_form.html", produtos=produtos, chamado={})


@app.route("/chamados/<int:chamado_id>/status", methods=["POST"])
@login_obrigatorio
def mudar_status_chamado(chamado_id):
    """Muda o status de um chamado (Aberto -> Em atendimento -> Resolvido)."""
    novo_status = request.form.get("status", "")
    if novo_status not in ("Aberto", "Em atendimento", "Resolvido"):
        flash("Status inválido.", "erro")
        return redirect(url_for("listar_chamados"))

    db = get_db()
    db.execute(
        "UPDATE chamados SET status = ? WHERE id = ?", (novo_status, chamado_id)
    )
    db.commit()
    flash(f"Chamado atualizado para '{novo_status}'.", "sucesso")
    return redirect(url_for("listar_chamados"))


# ---------------------------------------------------------------------------
# Inicialização
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Se o banco ainda não existe, cria as tabelas na primeira execução.
    # Os dados de exemplo são criados com `python seed.py` (não aqui).
    if not os.path.exists(DATABASE):
        with app.app_context():
            init_db()
        print("Banco de dados criado (vazio). Rode 'python seed.py' para dados de exemplo.")
    # debug=True recarrega o servidor sozinho quando o código muda.
    # Nunca use debug=True em produção.
    app.run(debug=True)
