"""
Sistema de Suporte e Cadastro de Produtos
=========================================
Aplicação web feita com Flask (Python) + SQLite.

O que o sistema faz:
  1. Cadastro de produtos (código, nome, categoria, preço e estoque)
     -> espelha o trabalho de cadastro de produtos no ERP. As categorias
     ficam numa tabela própria e podem ser criadas ao cadastrar o produto.
  2. Chamados de suporte vinculados a um produto (título, descrição,
     prioridade e status: Aberto / Em atendimento / Resolvido / Fechado),
     com página de detalhe, troca de status e comentários (histórico).
  3. Painel (dashboard) com estatísticas: totais, chamados por status,
     chamados por prioridade e produtos por categoria, em gráficos de
     barras feitos só com CSS.
  4. Busca e filtros: produtos por nome/código e categoria; chamados por
     status e prioridade. Exportação da lista de produtos para CSV.
  5. Segurança básica: login com senha guardada com hash (nunca em
     texto claro), sessão de usuário, validação das entradas e
     consultas parametrizadas (proteção contra SQL injection).

Como rodar (resumo — o passo a passo está no README.md):
  python -m venv venv
  venv\\Scripts\\activate        (no Windows)
  source venv/bin/activate     (no Linux/Mac)
  pip install -r requirements.txt
  python seed.py               (cria o banco com dados de exemplo)
  python app.py                (abre em http://127.0.0.1:5000)

ATENÇÃO: o esquema do banco mudou (categorias e comentários). Se você já
tinha um database.db da versão anterior, apague o arquivo e rode
`python seed.py` de novo — o seed recria tudo do zero.
"""

import csv
import io
import os
import sqlite3
from functools import wraps

from flask import Flask, Response, g, render_template, request, redirect, url_for, session, flash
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

# Listas fixas de valores permitidos — usadas nas validações e nos filtros.
# "Em atendimento" é o status que significa "em andamento".
STATUS_CHAMADO = ("Aberto", "Em atendimento", "Resolvido", "Fechado")
PRIORIDADES = ("Baixa", "Média", "Alta")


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
# Funções auxiliares (usadas por várias rotas)
# ---------------------------------------------------------------------------
def listar_categorias(db):
    """Devolve todas as categorias, em ordem alfabética (para os filtros
    e para a lista de sugestões do formulário de produto)."""
    return db.execute("SELECT id, nome FROM categorias ORDER BY nome").fetchall()


def obter_ou_criar_categoria(db, nome):
    """Devolve o id da categoria com este nome, criando-a se não existir.

    É assim que uma categoria nova, digitada no formulário do produto,
    passa a existir no banco. Retorna None se o nome estiver vazio
    (produto sem categoria).
    """
    nome = (nome or "").strip()
    if not nome:
        return None
    # INSERT OR IGNORE: se a categoria já existe, não faz nada (nome é UNIQUE).
    db.execute("INSERT OR IGNORE INTO categorias (nome) VALUES (?)", (nome,))
    linha = db.execute(
        "SELECT id FROM categorias WHERE nome = ?", (nome,)
    ).fetchone()
    return linha["id"]


def consultar_produtos(db, busca="", categoria_id=""):
    """Busca os produtos já aplicando os filtros da lista.

    - busca: procura no nome OU no código (LIKE com % dos dois lados).
    - categoria_id: filtra pela categoria escolhida.
    A mesma função serve para a página de produtos e para o CSV,
    então o arquivo exportado é igual ao que aparece na tela.
    """
    sql = """
        SELECT p.id, p.codigo, p.nome, p.preco, p.estoque,
               c.nome AS categoria
        FROM produtos p
        LEFT JOIN categorias c ON c.id = p.categoria_id
        WHERE 1 = 1
    """
    parametros = []
    if busca:
        sql += " AND (p.nome LIKE ? OR p.codigo LIKE ?)"
        parametros += [f"%{busca}%", f"%{busca}%"]
    if str(categoria_id).isdigit():
        sql += " AND p.categoria_id = ?"
        parametros.append(int(categoria_id))
    sql += " ORDER BY p.id DESC"
    return db.execute(sql, parametros).fetchall()


def preparar_barras(valores):
    """Transforma um dicionário {rótulo: quantidade} numa lista pronta
    para o gráfico de barras do painel: (rótulo, quantidade, largura %).

    A largura é proporcional ao maior valor, para a maior barra ficar
    com 100% e as outras, com a parte correspondente.
    """
    maximo = max(valores.values()) if valores else 0
    return [
        (rotulo, total, round(total / maximo * 100) if maximo else 0)
        for rotulo, total in valores.items()
    ]


# ---------------------------------------------------------------------------
# Rotas — páginas do sistema
# ---------------------------------------------------------------------------
@app.route("/")
@login_obrigatorio
def dashboard():
    """Página inicial: estatísticas do sistema (o painel)."""
    db = get_db()
    total_produtos = db.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]

    # Chamados por status — COUNT + GROUP BY: uma linha por status.
    # setdefault(..., 0) garante que todo status apareça, mesmo com zero.
    por_status = {
        linha["status"]: linha["total"]
        for linha in db.execute(
            "SELECT status, COUNT(*) AS total FROM chamados GROUP BY status"
        ).fetchall()
    }
    for status in STATUS_CHAMADO:
        por_status.setdefault(status, 0)

    # Chamados por prioridade, no mesmo esquema.
    por_prioridade = {
        linha["prioridade"]: linha["total"]
        for linha in db.execute(
            "SELECT prioridade, COUNT(*) AS total FROM chamados GROUP BY prioridade"
        ).fetchall()
    }
    for prioridade in PRIORIDADES:
        por_prioridade.setdefault(prioridade, 0)

    # Produtos por categoria — LEFT JOIN para contar também as categorias
    # que ainda não têm nenhum produto (ficam com zero).
    produtos_por_categoria = db.execute(
        """
        SELECT c.nome AS categoria, COUNT(p.id) AS total
        FROM categorias c
        LEFT JOIN produtos p ON p.categoria_id = c.id
        GROUP BY c.id, c.nome
        ORDER BY total DESC, c.nome
        """
    ).fetchall()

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

    # Cartões de resumo do topo do painel.
    abertos = por_status["Aberto"] + por_status["Em atendimento"]

    return render_template(
        "dashboard.html",
        total_produtos=total_produtos,
        chamados_abertos=abertos,
        chamados_resolvidos=por_status["Resolvido"],
        chamados_fechados=por_status["Fechado"],
        barras_status=preparar_barras(
            {status: por_status[status] for status in STATUS_CHAMADO}
        ),
        barras_prioridade=preparar_barras(
            {prioridade: por_prioridade[prioridade] for prioridade in PRIORIDADES}
        ),
        barras_categoria=preparar_barras(
            {linha["categoria"]: linha["total"] for linha in produtos_por_categoria}
        ),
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
    """Lista os produtos, com busca por nome/código e filtro por categoria.

    Os filtros chegam pela URL (GET), ex.: /produtos?busca=mouse&categoria=1
    """
    db = get_db()
    busca = request.args.get("busca", "").strip()
    categoria_id = request.args.get("categoria", "").strip()
    produtos = consultar_produtos(db, busca, categoria_id)
    return render_template(
        "produtos.html",
        produtos=produtos,
        categorias=listar_categorias(db),
        busca=busca,
        categoria_selecionada=categoria_id,
    )


@app.route("/produtos/exportar.csv")
@login_obrigatorio
def exportar_produtos_csv():
    """Baixa a lista de produtos em CSV (abre no Excel ou no Planilhas).

    Respeita os mesmos filtros da lista, então o arquivo exportado é
    igual ao que aparece na tela. O CSV é montado em memória (StringIO)
    e devolvido como download — nada é gravado em disco.
    O separador é ";" e o preço usa vírgula, que é o formato que o Excel
    em português entende sem precisar converter.
    """
    db = get_db()
    busca = request.args.get("busca", "").strip()
    categoria_id = request.args.get("categoria", "").strip()
    produtos = consultar_produtos(db, busca, categoria_id)

    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(["codigo", "nome", "categoria", "preco", "estoque"])
    for produto in produtos:
        escritor.writerow(
            [
                produto["codigo"],
                produto["nome"],
                produto["categoria"] or "",
                f'{produto["preco"]:.2f}'.replace(".", ","),
                produto["estoque"],
            ]
        )

    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=produtos.csv"},
    )


@app.route("/produtos/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo_produto():
    """Formulário de cadastro de produto. GET mostra; POST salva no banco."""
    db = get_db()
    categorias = listar_categorias(db)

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
                "produto_form.html",
                produto=request.form,
                categorias=categorias,
                titulo="Novo produto",
            )

        try:
            db.execute(
                "INSERT INTO produtos (codigo, nome, categoria_id, preco, estoque)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    codigo,
                    nome,
                    obter_ou_criar_categoria(db, categoria),
                    float(preco.replace(",", ".")),
                    int(estoque),
                ),
            )
            db.commit()
        except sqlite3.IntegrityError:
            # O código do produto é único no banco; se repetir, o SQLite avisa.
            flash(f"Já existe um produto com o código {codigo}.", "erro")
            return render_template(
                "produto_form.html",
                produto=request.form,
                categorias=categorias,
                titulo="Novo produto",
            )

        flash(f"Produto {nome} cadastrado com sucesso!", "sucesso")
        return redirect(url_for("listar_produtos"))

    return render_template(
        "produto_form.html", produto={}, categorias=categorias, titulo="Novo produto"
    )


@app.route("/produtos/<int:produto_id>/editar", methods=["GET", "POST"])
@login_obrigatorio
def editar_produto(produto_id):
    """Edita um produto existente. O formulário já vem preenchido."""
    db = get_db()
    produto = db.execute(
        """
        SELECT p.*, c.nome AS categoria
        FROM produtos p
        LEFT JOIN categorias c ON c.id = p.categoria_id
        WHERE p.id = ?
        """,
        (produto_id,),
    ).fetchone()
    if produto is None:
        flash("Produto não encontrado.", "erro")
        return redirect(url_for("listar_produtos"))

    categorias = listar_categorias(db)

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
                "produto_form.html",
                produto=request.form,
                categorias=categorias,
                titulo="Editar produto",
            )

        try:
            db.execute(
                "UPDATE produtos SET codigo = ?, nome = ?, categoria_id = ?,"
                " preco = ?, estoque = ? WHERE id = ?",
                (
                    codigo,
                    nome,
                    obter_ou_criar_categoria(db, categoria),
                    float(preco.replace(",", ".")),
                    int(estoque),
                    produto_id,
                ),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash(f"Já existe outro produto com o código {codigo}.", "erro")
            return render_template(
                "produto_form.html",
                produto=request.form,
                categorias=categorias,
                titulo="Editar produto",
            )

        flash(f"Produto {nome} atualizado com sucesso!", "sucesso")
        return redirect(url_for("listar_produtos"))

    return render_template(
        "produto_form.html",
        produto=produto,
        categorias=categorias,
        titulo="Editar produto",
    )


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
    """Lista os chamados, com o nome do produto de cada um.

    Filtros pela URL (GET), ex.: /chamados?status=Aberto&prioridade=Alta
    Valores inválidos são simplesmente ignorados (não filtram nada).
    """
    db = get_db()
    status = request.args.get("status", "")
    prioridade = request.args.get("prioridade", "")

    sql = """
        SELECT c.id, c.titulo, c.prioridade, c.status, c.data_abertura, p.nome AS produto
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        WHERE 1 = 1
    """
    parametros = []
    if status in STATUS_CHAMADO:
        sql += " AND c.status = ?"
        parametros.append(status)
    if prioridade in PRIORIDADES:
        sql += " AND c.prioridade = ?"
        parametros.append(prioridade)
    sql += " ORDER BY c.id DESC"

    chamados = db.execute(sql, parametros).fetchall()
    return render_template(
        "chamados.html",
        chamados=chamados,
        status_lista=STATUS_CHAMADO,
        prioridades=PRIORIDADES,
        status_selecionado=status,
        prioridade_selecionada=prioridade,
    )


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
        if prioridade not in PRIORIDADES:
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


@app.route("/chamados/<int:chamado_id>")
@login_obrigatorio
def detalhe_chamado(chamado_id):
    """Página de detalhe de um chamado: dados, troca de status e
    comentários (o histórico do atendimento)."""
    db = get_db()
    chamado = db.execute(
        """
        SELECT c.*, p.nome AS produto, p.codigo AS produto_codigo
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        WHERE c.id = ?
        """,
        (chamado_id,),
    ).fetchone()
    if chamado is None:
        flash("Chamado não encontrado.", "erro")
        return redirect(url_for("listar_chamados"))

    comentarios = db.execute(
        "SELECT * FROM chamado_comentarios WHERE chamado_id = ? ORDER BY id",
        (chamado_id,),
    ).fetchall()
    return render_template(
        "chamado_detalhe.html",
        chamado=chamado,
        comentarios=comentarios,
        status_lista=STATUS_CHAMADO,
    )


@app.route("/chamados/<int:chamado_id>/comentar", methods=["POST"])
@login_obrigatorio
def comentar_chamado(chamado_id):
    """Adiciona um comentário ao histórico do chamado.

    O autor é o usuário logado (o nome guardado na sessão).
    """
    texto = request.form.get("texto", "").strip()
    if not texto:
        flash("Escreva o comentário antes de enviar.", "erro")
        return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))

    db = get_db()
    existe = db.execute(
        "SELECT id FROM chamados WHERE id = ?", (chamado_id,)
    ).fetchone()
    if existe is None:
        flash("Chamado não encontrado.", "erro")
        return redirect(url_for("listar_chamados"))

    db.execute(
        "INSERT INTO chamado_comentarios (chamado_id, autor, texto) VALUES (?, ?, ?)",
        (chamado_id, session.get("usuario_nome", "demo"), texto),
    )
    db.commit()
    flash("Comentário adicionado.", "sucesso")
    return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))


@app.route("/chamados/<int:chamado_id>/status", methods=["POST"])
@login_obrigatorio
def mudar_status_chamado(chamado_id):
    """Muda o status de um chamado.

    O formulário manda junto um campo oculto "voltar": quando a troca é
    feita na página de detalhe, voltamos para lá; quando é feita na lista,
    voltamos para a lista.
    """
    novo_status = request.form.get("status", "")
    if novo_status not in STATUS_CHAMADO:
        flash("Status inválido.", "erro")
        return redirect(url_for("listar_chamados"))

    db = get_db()
    db.execute(
        "UPDATE chamados SET status = ? WHERE id = ?", (novo_status, chamado_id)
    )
    db.commit()
    flash(f"Chamado atualizado para '{novo_status}'.", "sucesso")
    if request.form.get("voltar") == "detalhe":
        return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))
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
