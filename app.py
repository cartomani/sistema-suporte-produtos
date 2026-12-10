"""
Sistema de Suporte e Cadastro de Produtos
=========================================
Aplicação web feita com Flask (Python) + SQLite, completa para uso real
no dia a dia de uma empresa (não só demonstração).

O que o sistema faz:
  1. Cadastro de produtos (código, nome, categoria, preço, estoque e
     estoque mínimo) -> espelha o trabalho de cadastro de produtos no
     ERP. As categorias ficam numa tabela própria e podem ser criadas ao
     cadastrar o produto. Produto com estoque abaixo do mínimo aparece
     destacado como alerta.
  2. Chamados de suporte vinculados a um produto e a um cliente (título,
     descrição, prioridade e status: Aberto / Em atendimento / Resolvido
     / Fechado), com responsável, prazo (data limite), página de detalhe,
     troca de status e comentários.
  3. Histórico automático do chamado: o sistema registra sozinho cada
     mudança (criação, status, responsável, prazo) com data, hora e quem
     fez — é a "auditoria" do atendimento.
  4. Clientes: cadastro simples (nome, telefone, e-mail) e os chamados
     de cada cliente.
  5. Usuários e perfis: Administrador (pode tudo, inclusive gerenciar
     usuários) e Atendente (usa o sistema, mas não gerencia usuários).
     Cada usuário tem nome, login e senha com hash; todo mundo pode
     trocar a própria senha.
  6. Painel (dashboard) com estatísticas: totais, chamados por status,
     chamados por prioridade e produtos por categoria, em gráficos de
     barras feitos só com CSS — e alertas de chamados atrasados e de
     produtos com estoque baixo.
  7. Relatórios: chamados por período, por status, por responsável e por
     cliente, e produtos por categoria.
  8. Busca e filtros: produtos por nome/código e categoria; chamados por
     status, prioridade, responsável, cliente e "só atrasados".
     Exportação de produtos e de chamados para CSV (respeitando os
     filtros da tela). Paginação nas listas (10 por página).
  9. Segurança básica: login com senha guardada com hash (nunca em
     texto claro), sessão de usuário, controle por perfil, validação das
     entradas e consultas parametrizadas (proteção contra SQL injection).

Como rodar (resumo — o passo a passo está no README.md):
  python -m venv venv
  venv\\Scripts\\activate        (no Windows)
  source venv/bin/activate     (no Linux/Mac)
  pip install -r requirements.txt
  python seed.py               (cria o banco com dados de exemplo)
  python app.py                (abre em http://127.0.0.1:5000)

ATENÇÃO: o esquema do banco mudou (usuários com perfil, clientes,
responsável e prazo nos chamados, histórico e estoque mínimo). Se você já
tinha um database.db da versão anterior, apague o arquivo e rode
`python seed.py` de novo — o seed recria tudo do zero.
"""

import csv
import io
import os
import sqlite3
from datetime import date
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
PERFIS = ("Administrador", "Atendente")

# Quantos itens aparecem por página nas listas (produtos e chamados).
POR_PAGINA = 10

# Condição SQL de "chamado atrasado": tem prazo, o prazo já passou e o
# chamado ainda não foi resolvido nem fechado. A comparação de texto
# funciona porque a data está no formato AAAA-MM-DD.
SQL_ATRASADO = (
    "c.data_limite IS NOT NULL"
    " AND c.data_limite < date('now', 'localtime')"
    " AND c.status IN ('Aberto', 'Em atendimento')"
)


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


def admin_obrigatorio(f):
    """Decorador: só deixa entrar se o usuário logado for Administrador.

    Uso: coloque @admin_obrigatorio (junto com @login_obrigatorio) nas
    rotas de gerenciamento de usuários. Atendente que tentar abrir recebe
    um aviso e volta para o painel.
    """
    @wraps(f)
    def decorada(*args, **kwargs):
        if session.get("usuario_perfil") != "Administrador":
            flash("Só o administrador pode acessar essa página.", "erro")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorada


# ---------------------------------------------------------------------------
# Funções auxiliares (usadas por várias rotas)
# ---------------------------------------------------------------------------
def listar_categorias(db):
    """Devolve todas as categorias, em ordem alfabética (para os filtros
    e para a lista de sugestões do formulário de produto)."""
    return db.execute("SELECT id, nome FROM categorias ORDER BY nome").fetchall()


def listar_todos_usuarios(db):
    """Devolve todos os usuários, em ordem alfabética (para escolher o
    responsável de um chamado e para os filtros/relatórios)."""
    return db.execute(
        "SELECT id, nome, usuario, perfil FROM usuarios ORDER BY nome"
    ).fetchall()


def listar_todos_clientes(db):
    """Devolve todos os clientes, em ordem alfabética (para os formulários
    e filtros de chamados)."""
    return db.execute("SELECT id, nome FROM clientes ORDER BY nome").fetchall()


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


def registrar_historico(db, chamado_id, acao):
    """Anota um evento no histórico automático do chamado.

    O autor é o usuário logado (o nome guardado na sessão). A data e a
    hora são preenchidas sozinhas pelo banco. Não faz commit: quem chama
    é que decide quando salvar (assim várias mudanças na mesma ação
    salvam juntas).
    """
    db.execute(
        "INSERT INTO chamado_historico (chamado_id, autor, acao) VALUES (?, ?, ?)",
        (chamado_id, session.get("usuario_nome", "sistema"), acao),
    )


def validar_data_limite(valor):
    """Valida uma data limite digitada no formato AAAA-MM-DD.

    Retorna a data como texto se estiver válida, "" se estiver vazia
    (prazo opcional) e None se estiver inválida.
    """
    valor = (valor or "").strip()
    if not valor:
        return ""
    try:
        ano, mes, dia = (int(parte) for parte in valor.split("-"))
        date(ano, mes, dia)  # só para validar se a data existe de verdade
        return valor
    except (ValueError, TypeError):
        return None


def consultar_produtos(db, busca="", categoria_id="", pagina=1):
    """Busca os produtos já aplicando os filtros da lista, com paginação.

    - busca: procura no nome OU no código (LIKE com % dos dois lados).
    - categoria_id: filtra pela categoria escolhida.
    - pagina: qual página mostrar (10 produtos por página).
    Devolve (produtos_da_pagina, total_de_produtos). A mesma função serve
    para a página de produtos e para o CSV (sem paginação), então o
    arquivo exportado é igual ao que aparece na tela.
    """
    sql_base = """
        SELECT p.id, p.codigo, p.nome, p.preco, p.estoque, p.estoque_minimo,
               c.nome AS categoria
        FROM produtos p
        LEFT JOIN categorias c ON c.id = p.categoria_id
        WHERE 1 = 1
    """
    parametros = []
    if busca:
        sql_base += " AND (p.nome LIKE ? OR p.codigo LIKE ?)"
        parametros += [f"%{busca}%", f"%{busca}%"]
    if str(categoria_id).isdigit():
        sql_base += " AND p.categoria_id = ?"
        parametros.append(int(categoria_id))

    total = db.execute(
        f"SELECT COUNT(*) FROM ({sql_base})", parametros
    ).fetchone()[0]

    # Ajusta a página para ficar dentro do intervalo válido (não existe
    # página 0 nem página além da última).
    total_paginas = max(1, (total + POR_PAGINA - 1) // POR_PAGINA)
    pagina = min(max(pagina, 1), total_paginas)

    # Paginação: OFFSET pula os produtos das páginas anteriores.
    offset = (pagina - 1) * POR_PAGINA
    produtos = db.execute(
        sql_base + " ORDER BY p.id DESC LIMIT ? OFFSET ?",
        parametros + [POR_PAGINA, offset],
    ).fetchall()
    return produtos, total


def consultar_chamados(db, filtros, pagina=1):
    """Busca os chamados já aplicando os filtros da lista, com paginação.

    filtros é um dicionário com: status, prioridade, responsavel_id,
    cliente_id e atrasados ("1" para mostrar só os atrasados).
    Devolve (chamados_da_pagina, total_de_chamados). A mesma função serve
    para a página de chamados e para o CSV (sem paginação).
    """
    sql_base = """
        SELECT c.id, c.titulo, c.prioridade, c.status, c.data_abertura,
               c.data_limite, p.nome AS produto,
               cl.nome AS cliente, u.nome AS responsavel
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        LEFT JOIN clientes cl ON cl.id = c.cliente_id
        LEFT JOIN usuarios u ON u.id = c.responsavel_id
        WHERE 1 = 1
    """
    parametros = []
    if filtros.get("status") in STATUS_CHAMADO:
        sql_base += " AND c.status = ?"
        parametros.append(filtros["status"])
    if filtros.get("prioridade") in PRIORIDADES:
        sql_base += " AND c.prioridade = ?"
        parametros.append(filtros["prioridade"])
    if str(filtros.get("responsavel_id", "")).isdigit():
        sql_base += " AND c.responsavel_id = ?"
        parametros.append(int(filtros["responsavel_id"]))
    if str(filtros.get("cliente_id", "")).isdigit():
        sql_base += " AND c.cliente_id = ?"
        parametros.append(int(filtros["cliente_id"]))
    if filtros.get("atrasados") == "1":
        sql_base += f" AND ({SQL_ATRASADO})"

    total = db.execute(
        f"SELECT COUNT(*) FROM ({sql_base})", parametros
    ).fetchone()[0]

    # Ajusta a página para ficar dentro do intervalo válido.
    total_paginas = max(1, (total + POR_PAGINA - 1) // POR_PAGINA)
    pagina = min(max(pagina, 1), total_paginas)

    offset = (pagina - 1) * POR_PAGINA
    chamados = db.execute(
        sql_base + " ORDER BY c.id DESC LIMIT ? OFFSET ?",
        parametros + [POR_PAGINA, offset],
    ).fetchall()
    return chamados, total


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


def montar_paginacao(total, pagina):
    """Calcula os números da paginação a partir do total de itens.

    Devolve um dicionário com: pagina atual, total de páginas e total
    de itens. A página é ajustada para ficar dentro do intervalo válido
    (não existe página 0 nem página além da última).
    """
    total_paginas = max(1, (total + POR_PAGINA - 1) // POR_PAGINA)
    pagina = min(max(pagina, 1), total_paginas)
    return {"pagina": pagina, "total_paginas": total_paginas, "total": total}


def url_pagina(endpoint, pagina):
    """Monta o link de uma página da lista, mantendo os filtros atuais.

    Copia os parâmetros da URL (busca, categoria, status...) e só troca
    o número da página. Assim, ao mudar de página, os filtros não somem.
    """
    args = dict(request.args)
    args["pagina"] = pagina
    return url_for(endpoint, **args)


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

    # Chamados atrasados: prazo vencido e ainda aberto/em atendimento.
    chamados_atrasados = db.execute(
        f"SELECT COUNT(*) FROM chamados c WHERE {SQL_ATRASADO}"
    ).fetchone()[0]

    # Produtos com estoque abaixo do mínimo (alerta de estoque baixo).
    # Só contam produtos que têm um mínimo definido (maior que zero).
    estoque_baixo = db.execute(
        """
        SELECT COUNT(*) FROM produtos
        WHERE estoque_minimo > 0 AND estoque < estoque_minimo
        """
    ).fetchone()[0]
    produtos_estoque_baixo = db.execute(
        """
        SELECT p.id, p.codigo, p.nome, p.estoque, p.estoque_minimo
        FROM produtos p
        WHERE p.estoque_minimo > 0 AND p.estoque < p.estoque_minimo
        ORDER BY p.nome
        """
    ).fetchall()

    # Últimos 5 chamados, com o nome do produto junto (JOIN).
    ultimos_chamados = db.execute(
        """
        SELECT c.id, c.titulo, c.prioridade, c.status, c.data_abertura,
               c.data_limite, p.nome AS produto,
               cl.nome AS cliente, u.nome AS responsavel,
               CASE WHEN c.data_limite IS NOT NULL
                         AND c.data_limite < date('now', 'localtime')
                         AND c.status IN ('Aberto', 'Em atendimento')
                    THEN 1 ELSE 0 END AS atrasado
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        LEFT JOIN clientes cl ON cl.id = c.cliente_id
        LEFT JOIN usuarios u ON u.id = c.responsavel_id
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
        chamados_atrasados=chamados_atrasados,
        estoque_baixo=estoque_baixo,
        produtos_estoque_baixo=produtos_estoque_baixo,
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
            session["usuario"] = user["usuario"]
            session["usuario_nome"] = user["nome"]
            session["usuario_perfil"] = user["perfil"]
            flash(f"Bem-vindo(a), {user['nome']}!", "sucesso")
            return redirect(url_for("dashboard"))

        flash("Usuário ou senha incorretos.", "erro")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Encerra a sessão (limpa os dados de login) e volta para o login."""
    session.clear()
    flash("Você saiu do sistema.", "sucesso")
    return redirect(url_for("login"))


@app.route("/senha", methods=["GET", "POST"])
@login_obrigatorio
def trocar_senha():
    """Troca a própria senha. Pede a senha atual (para confirmar que é
    você mesmo) e a senha nova duas vezes (para não errar na digitação)."""
    if request.method == "POST":
        senha_atual = request.form.get("senha_atual", "")
        senha_nova = request.form.get("senha_nova", "")
        confirmar = request.form.get("confirmar", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM usuarios WHERE id = ?", (session["usuario_id"],)
        ).fetchone()

        if not user or not check_password_hash(user["senha_hash"], senha_atual):
            flash("A senha atual está incorreta.", "erro")
        elif len(senha_nova) < 4:
            flash("A senha nova precisa ter pelo menos 4 caracteres.", "erro")
        elif senha_nova != confirmar:
            flash("A senha nova e a confirmação não são iguais.", "erro")
        else:
            db.execute(
                "UPDATE usuarios SET senha_hash = ? WHERE id = ?",
                (generate_password_hash(senha_nova), user["id"]),
            )
            db.commit()
            flash("Senha alterada com sucesso!", "sucesso")
            return redirect(url_for("dashboard"))

    return render_template("trocar_senha.html")


# ---------------------------------------------------------------------------
# Usuários — só o Administrador gerencia
# ---------------------------------------------------------------------------
@app.route("/usuarios")
@login_obrigatorio
@admin_obrigatorio
def listar_usuarios():
    """Lista os usuários do sistema (nome, login e perfil)."""
    db = get_db()
    usuarios = db.execute(
        "SELECT id, nome, usuario, perfil FROM usuarios ORDER BY nome"
    ).fetchall()
    return render_template("usuarios.html", usuarios=usuarios)


@app.route("/usuarios/novo", methods=["GET", "POST"])
@login_obrigatorio
@admin_obrigatorio
def novo_usuario():
    """Cadastra um usuário novo (nome, login, perfil e senha)."""
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        usuario = request.form.get("usuario", "").strip()
        perfil = request.form.get("perfil", "Atendente")
        senha = request.form.get("senha", "")

        erro = validar_usuario(nome, usuario, perfil, senha, senha_obrigatoria=True)
        if erro:
            flash(erro, "erro")
            return render_template(
                "usuario_form.html",
                usuario_form=request.form,
                perfis=PERFIS,
                titulo="Novo usuário",
            )

        db = get_db()
        try:
            db.execute(
                "INSERT INTO usuarios (nome, usuario, senha_hash, perfil)"
                " VALUES (?, ?, ?, ?)",
                (nome, usuario, generate_password_hash(senha), perfil),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash(f"Já existe um usuário com o login {usuario}.", "erro")
            return render_template(
                "usuario_form.html",
                usuario_form=request.form,
                perfis=PERFIS,
                titulo="Novo usuário",
            )

        flash(f"Usuário {nome} cadastrado com sucesso!", "sucesso")
        return redirect(url_for("listar_usuarios"))

    return render_template(
        "usuario_form.html", usuario_form={}, perfis=PERFIS, titulo="Novo usuário"
    )


@app.route("/usuarios/<int:usuario_id>/editar", methods=["GET", "POST"])
@login_obrigatorio
@admin_obrigatorio
def editar_usuario(usuario_id):
    """Edita um usuário (nome e perfil). A senha só muda se for digitada
    uma senha nova — se deixar em branco, a senha antiga continua.

    Quem está editando a si mesmo não pode trocar o próprio perfil
    (para ninguém se rebaixar sem querer e ficar sem administrador).
    """
    db = get_db()
    usuario = db.execute(
        "SELECT * FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()
    if usuario is None:
        flash("Usuário não encontrado.", "erro")
        return redirect(url_for("listar_usuarios"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        perfil = request.form.get("perfil", usuario["perfil"])
        senha = request.form.get("senha", "")

        # Editando a si mesmo: o perfil não muda, só nome e senha.
        if usuario_id == session["usuario_id"]:
            perfil = usuario["perfil"]

        erro = validar_usuario(nome, usuario["usuario"], perfil, senha,
                               senha_obrigatoria=False)
        if erro:
            flash(erro, "erro")
            return render_template(
                "usuario_form.html",
                usuario_form=request.form,
                usuario_editado=usuario,
                perfis=PERFIS,
                titulo="Editar usuário",
            )

        if senha:
            db.execute(
                "UPDATE usuarios SET nome = ?, perfil = ?, senha_hash = ? WHERE id = ?",
                (nome, perfil, generate_password_hash(senha), usuario_id),
            )
        else:
            db.execute(
                "UPDATE usuarios SET nome = ?, perfil = ? WHERE id = ?",
                (nome, perfil, usuario_id),
            )
        db.commit()
        flash(f"Usuário {nome} atualizado com sucesso!", "sucesso")
        return redirect(url_for("listar_usuarios"))

    return render_template(
        "usuario_form.html",
        usuario_form=usuario,
        usuario_editado=usuario,
        perfis=PERFIS,
        titulo="Editar usuário",
    )


@app.route("/usuarios/<int:usuario_id>/excluir", methods=["POST"])
@login_obrigatorio
@admin_obrigatorio
def excluir_usuario(usuario_id):
    """Exclui um usuário. Não dá para excluir a si mesmo nem o usuário
    de demonstração (para ninguém se trancar para fora do sistema).
    Os chamados do usuário excluído ficam sem responsável (o banco
    coloca NULL no lugar, pela chave estrangeira)."""
    db = get_db()
    if usuario_id == session["usuario_id"]:
        flash("Você não pode excluir o seu próprio usuário.", "erro")
        return redirect(url_for("listar_usuarios"))

    usuario = db.execute(
        "SELECT usuario FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()
    if usuario is None:
        flash("Usuário não encontrado.", "erro")
    elif usuario["usuario"] == "demo":
        flash("O usuário de demonstração não pode ser excluído.", "erro")
    else:
        db.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
        db.commit()
        flash("Usuário excluído.", "sucesso")
    return redirect(url_for("listar_usuarios"))


def validar_usuario(nome, usuario, perfil, senha, senha_obrigatoria):
    """Valida os campos do formulário de usuário.

    Retorna uma mensagem de erro (texto) se algo estiver errado,
    ou None se estiver tudo certo. Na edição, a senha é opcional:
    só é validada se for digitada.
    """
    if not nome or not usuario:
        return "Nome e login são obrigatórios."
    if perfil not in PERFIS:
        return "Perfil inválido."
    if senha_obrigatoria and len(senha) < 4:
        return "A senha precisa ter pelo menos 4 caracteres."
    if not senha_obrigatoria and senha and len(senha) < 4:
        return "A senha nova precisa ter pelo menos 4 caracteres."
    return None


# ---------------------------------------------------------------------------
# Clientes — cadastro simples e os chamados de cada cliente
# ---------------------------------------------------------------------------
@app.route("/clientes")
@login_obrigatorio
def listar_clientes():
    """Lista os clientes, com a quantidade de chamados de cada um."""
    db = get_db()
    clientes = db.execute(
        """
        SELECT cl.id, cl.nome, cl.telefone, cl.email,
               COUNT(c.id) AS total_chamados
        FROM clientes cl
        LEFT JOIN chamados c ON c.cliente_id = cl.id
        GROUP BY cl.id, cl.nome, cl.telefone, cl.email
        ORDER BY cl.nome
        """
    ).fetchall()
    return render_template("clientes.html", clientes=clientes)


@app.route("/clientes/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo_cliente():
    """Cadastra um cliente novo (nome, telefone e e-mail)."""
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        telefone = request.form.get("telefone", "").strip()
        email = request.form.get("email", "").strip()

        if not nome:
            flash("O nome do cliente é obrigatório.", "erro")
            return render_template("cliente_form.html", cliente=request.form,
                                   titulo="Novo cliente")

        db = get_db()
        db.execute(
            "INSERT INTO clientes (nome, telefone, email) VALUES (?, ?, ?)",
            (nome, telefone, email),
        )
        db.commit()
        flash(f"Cliente {nome} cadastrado com sucesso!", "sucesso")
        return redirect(url_for("listar_clientes"))

    return render_template("cliente_form.html", cliente={}, titulo="Novo cliente")


@app.route("/clientes/<int:cliente_id>")
@login_obrigatorio
def detalhe_cliente(cliente_id):
    """Página de um cliente: dados dele e a lista dos chamados dele."""
    db = get_db()
    cliente = db.execute(
        "SELECT * FROM clientes WHERE id = ?", (cliente_id,)
    ).fetchone()
    if cliente is None:
        flash("Cliente não encontrado.", "erro")
        return redirect(url_for("listar_clientes"))

    chamados = db.execute(
        """
        SELECT c.id, c.titulo, c.prioridade, c.status, c.data_abertura,
               c.data_limite, p.nome AS produto, u.nome AS responsavel,
               CASE WHEN c.data_limite IS NOT NULL
                         AND c.data_limite < date('now', 'localtime')
                         AND c.status IN ('Aberto', 'Em atendimento')
                    THEN 1 ELSE 0 END AS atrasado
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        LEFT JOIN usuarios u ON u.id = c.responsavel_id
        WHERE c.cliente_id = ?
        ORDER BY c.id DESC
        """,
        (cliente_id,),
    ).fetchall()
    return render_template(
        "cliente_detalhe.html", cliente=cliente, chamados=chamados
    )


@app.route("/clientes/<int:cliente_id>/editar", methods=["GET", "POST"])
@login_obrigatorio
def editar_cliente(cliente_id):
    """Edita um cliente existente. O formulário já vem preenchido."""
    db = get_db()
    cliente = db.execute(
        "SELECT * FROM clientes WHERE id = ?", (cliente_id,)
    ).fetchone()
    if cliente is None:
        flash("Cliente não encontrado.", "erro")
        return redirect(url_for("listar_clientes"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        telefone = request.form.get("telefone", "").strip()
        email = request.form.get("email", "").strip()

        if not nome:
            flash("O nome do cliente é obrigatório.", "erro")
            return render_template("cliente_form.html", cliente=request.form,
                                   titulo="Editar cliente")

        db.execute(
            "UPDATE clientes SET nome = ?, telefone = ?, email = ? WHERE id = ?",
            (nome, telefone, email, cliente_id),
        )
        db.commit()
        flash(f"Cliente {nome} atualizado com sucesso!", "sucesso")
        return redirect(url_for("listar_clientes"))

    return render_template(
        "cliente_form.html", cliente=cliente, titulo="Editar cliente"
    )


@app.route("/clientes/<int:cliente_id>/excluir", methods=["POST"])
@login_obrigatorio
def excluir_cliente(cliente_id):
    """Exclui um cliente. Os chamados dele ficam sem cliente (o banco
    coloca NULL no lugar, pela chave estrangeira)."""
    db = get_db()
    db.execute("DELETE FROM clientes WHERE id = ?", (cliente_id,))
    db.commit()
    flash("Cliente excluído.", "sucesso")
    return redirect(url_for("listar_clientes"))


# ---------------------------------------------------------------------------
# Produtos — CRUD (Criar, Ler, Atualizar, Excluir)
# ---------------------------------------------------------------------------
@app.route("/produtos")
@login_obrigatorio
def listar_produtos():
    """Lista os produtos, com busca por nome/código e filtro por categoria.

    Os filtros chegam pela URL (GET), ex.: /produtos?busca=mouse&categoria=1
    A lista tem paginação: 10 produtos por página (?pagina=2).
    """
    db = get_db()
    busca = request.args.get("busca", "").strip()
    categoria_id = request.args.get("categoria", "").strip()
    pagina = request.args.get("pagina", 1, type=int)
    produtos, total = consultar_produtos(db, busca, categoria_id, pagina)
    pag = montar_paginacao(total, pagina)
    return render_template(
        "produtos.html",
        produtos=produtos,
        categorias=listar_categorias(db),
        busca=busca,
        categoria_selecionada=categoria_id,
        paginacao=pag,
        url_pagina=lambda p: url_pagina("listar_produtos", p),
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
    # Exporta tudo, não só uma página: usa a consulta sem o LIMIT.
    produtos = consultar_produtos_todos(db, busca, categoria_id)

    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(["codigo", "nome", "categoria", "preco", "estoque",
                       "estoque_minimo"])
    for produto in produtos:
        escritor.writerow(
            [
                produto["codigo"],
                produto["nome"],
                produto["categoria"] or "",
                f'{produto["preco"]:.2f}'.replace(".", ","),
                produto["estoque"],
                produto["estoque_minimo"],
            ]
        )

    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=produtos.csv"},
    )


def consultar_produtos_todos(db, busca="", categoria_id=""):
    """Versão sem paginação de consultar_produtos: devolve TODOS os
    produtos dos filtros (só usada pela exportação para CSV)."""
    sql = """
        SELECT p.id, p.codigo, p.nome, p.preco, p.estoque, p.estoque_minimo,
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
        estoque_minimo = request.form.get("estoque_minimo", "").strip()

        # Validação das entradas: nada de campo obrigatório vazio e
        # preço/estoque precisam ser números válidos.
        erro = validar_produto(codigo, nome, preco, estoque, estoque_minimo)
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
                "INSERT INTO produtos (codigo, nome, categoria_id, preco, estoque,"
                " estoque_minimo) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    codigo,
                    nome,
                    obter_ou_criar_categoria(db, categoria),
                    float(preco.replace(",", ".")),
                    int(estoque),
                    int(estoque_minimo or 0),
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
        estoque_minimo = request.form.get("estoque_minimo", "").strip()

        erro = validar_produto(codigo, nome, preco, estoque, estoque_minimo)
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
                " preco = ?, estoque = ?, estoque_minimo = ? WHERE id = ?",
                (
                    codigo,
                    nome,
                    obter_ou_criar_categoria(db, categoria),
                    float(preco.replace(",", ".")),
                    int(estoque),
                    int(estoque_minimo or 0),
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


def validar_produto(codigo, nome, preco, estoque, estoque_minimo="0"):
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
    try:
        minimo = int(estoque_minimo or 0)
        if minimo < 0:
            return "O estoque mínimo não pode ser negativo."
    except ValueError:
        return "O estoque mínimo precisa ser um número inteiro (ex.: 5)."
    return None


# ---------------------------------------------------------------------------
# Chamados — suporte técnico vinculado a um produto e a um cliente
# ---------------------------------------------------------------------------
@app.route("/chamados")
@login_obrigatorio
def listar_chamados():
    """Lista os chamados, com o nome do produto, do cliente e do
    responsável de cada um.

    Filtros pela URL (GET), ex.: /chamados?status=Aberto&prioridade=Alta
    Valores inválidos são simplesmente ignorados (não filtram nada).
    A lista tem paginação: 10 chamados por página (?pagina=2).
    """
    db = get_db()
    filtros = {
        "status": request.args.get("status", ""),
        "prioridade": request.args.get("prioridade", ""),
        "responsavel_id": request.args.get("responsavel", ""),
        "cliente_id": request.args.get("cliente", ""),
        "atrasados": request.args.get("atrasados", ""),
    }
    pagina = request.args.get("pagina", 1, type=int)
    chamados, total = consultar_chamados(db, filtros, pagina)
    pag = montar_paginacao(total, pagina)

    # Marca os atrasados no Python: prazo vencido e ainda aberto/em
    # atendimento. (A data de hoje é comparada como texto AAAA-MM-DD.)
    hoje = date.today().isoformat()
    chamados = [dict(chamado) for chamado in chamados]
    for chamado in chamados:
        chamado["atrasado"] = bool(
            chamado["data_limite"]
            and chamado["data_limite"] < hoje
            and chamado["status"] in ("Aberto", "Em atendimento")
        )

    return render_template(
        "chamados.html",
        chamados=chamados,
        status_lista=STATUS_CHAMADO,
        prioridades=PRIORIDADES,
        usuarios=listar_todos_usuarios(db),
        clientes=listar_todos_clientes(db),
        filtros=filtros,
        paginacao=pag,
        url_pagina=lambda p: url_pagina("listar_chamados", p),
    )


@app.route("/chamados/exportar.csv")
@login_obrigatorio
def exportar_chamados_csv():
    """Baixa a lista de chamados em CSV (abre no Excel ou no Planilhas).

    Respeita os mesmos filtros da lista, então o arquivo exportado é
    igual ao que aparece na tela. Inclui cliente, responsável, prazo e
    uma coluna dizendo se o chamado está atrasado.
    """
    db = get_db()
    filtros = {
        "status": request.args.get("status", ""),
        "prioridade": request.args.get("prioridade", ""),
        "responsavel_id": request.args.get("responsavel", ""),
        "cliente_id": request.args.get("cliente", ""),
        "atrasados": request.args.get("atrasados", ""),
    }
    chamados = consultar_chamados_todos(db, filtros)
    hoje = date.today().isoformat()

    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(["id", "titulo", "produto", "cliente", "responsavel",
                       "prioridade", "status", "data_abertura", "data_limite",
                       "atrasado"])
    for chamado in chamados:
        atrasado = (
            "Sim" if chamado["data_limite"]
            and chamado["data_limite"] < hoje
            and chamado["status"] in ("Aberto", "Em atendimento")
            else "Não"
        )
        escritor.writerow(
            [
                chamado["id"],
                chamado["titulo"],
                chamado["produto"],
                chamado["cliente"] or "",
                chamado["responsavel"] or "",
                chamado["prioridade"],
                chamado["status"],
                chamado["data_abertura"],
                chamado["data_limite"] or "",
                atrasado,
            ]
        )

    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=chamados.csv"},
    )


def consultar_chamados_todos(db, filtros):
    """Versão sem paginação de consultar_chamados: devolve TODOS os
    chamados dos filtros (só usada pela exportação para CSV)."""
    sql = """
        SELECT c.id, c.titulo, c.prioridade, c.status, c.data_abertura,
               c.data_limite, p.nome AS produto,
               cl.nome AS cliente, u.nome AS responsavel
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        LEFT JOIN clientes cl ON cl.id = c.cliente_id
        LEFT JOIN usuarios u ON u.id = c.responsavel_id
        WHERE 1 = 1
    """
    parametros = []
    if filtros.get("status") in STATUS_CHAMADO:
        sql += " AND c.status = ?"
        parametros.append(filtros["status"])
    if filtros.get("prioridade") in PRIORIDADES:
        sql += " AND c.prioridade = ?"
        parametros.append(filtros["prioridade"])
    if str(filtros.get("responsavel_id", "")).isdigit():
        sql += " AND c.responsavel_id = ?"
        parametros.append(int(filtros["responsavel_id"]))
    if str(filtros.get("cliente_id", "")).isdigit():
        sql += " AND c.cliente_id = ?"
        parametros.append(int(filtros["cliente_id"]))
    if filtros.get("atrasados") == "1":
        sql += f" AND ({SQL_ATRASADO})"
    sql += " ORDER BY c.id DESC"
    return db.execute(sql, parametros).fetchall()


@app.route("/chamados/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo_chamado():
    """Abre um chamado para um produto. GET mostra o formulário; POST salva.

    Além do produto, dá para escolher o cliente, o responsável e o prazo
    (data limite). O prazo é opcional.
    """
    db = get_db()
    produtos = db.execute("SELECT id, nome FROM produtos ORDER BY nome").fetchall()

    if not produtos:
        flash("Cadastre um produto antes de abrir um chamado.", "erro")
        return redirect(url_for("listar_produtos"))

    if request.method == "POST":
        produto_id = request.form.get("produto_id", "")
        cliente_id = request.form.get("cliente_id", "")
        responsavel_id = request.form.get("responsavel_id", "")
        titulo = request.form.get("titulo", "").strip()
        descricao = request.form.get("descricao", "").strip()
        prioridade = request.form.get("prioridade", "Média")
        data_limite = validar_data_limite(request.form.get("data_limite", ""))

        if not titulo:
            flash("O título do chamado é obrigatório.", "erro")
            return render_template(
                "chamado_form.html", produtos=produtos,
                clientes=listar_todos_clientes(db), usuarios=listar_todos_usuarios(db),
                chamado=request.form,
            )
        if prioridade not in PRIORIDADES:
            flash("Prioridade inválida.", "erro")
            return render_template(
                "chamado_form.html", produtos=produtos,
                clientes=listar_todos_clientes(db), usuarios=listar_todos_usuarios(db),
                chamado=request.form,
            )
        if data_limite is None:
            flash("A data limite está inválida. Use o formato AAAA-MM-DD.", "erro")
            return render_template(
                "chamado_form.html", produtos=produtos,
                clientes=listar_todos_clientes(db), usuarios=listar_todos_usuarios(db),
                chamado=request.form,
            )

        # Converte os ids opcionais: vazio vira None (sem cliente/responsável).
        cliente_id = int(cliente_id) if str(cliente_id).isdigit() else None
        responsavel_id = int(responsavel_id) if str(responsavel_id).isdigit() else None

        cursor = db.execute(
            "INSERT INTO chamados (produto_id, cliente_id, responsavel_id, titulo,"
            " descricao, prioridade, status, data_limite)"
            " VALUES (?, ?, ?, ?, ?, ?, 'Aberto', ?)",
            (produto_id, cliente_id, responsavel_id, titulo, descricao,
             prioridade, data_limite or None),
        )
        chamado_id = cursor.lastrowid
        registrar_historico(db, chamado_id, "Chamado aberto.")
        db.commit()
        flash("Chamado aberto com sucesso!", "sucesso")
        return redirect(url_for("listar_chamados"))

    return render_template(
        "chamado_form.html", produtos=produtos,
        clientes=listar_todos_clientes(db), usuarios=listar_todos_usuarios(db), chamado={},
    )


@app.route("/chamados/<int:chamado_id>")
@login_obrigatorio
def detalhe_chamado(chamado_id):
    """Página de detalhe de um chamado: dados, cliente, responsável,
    prazo, troca de status, comentários e o histórico automático."""
    db = get_db()
    chamado = db.execute(
        """
        SELECT c.*, p.nome AS produto, p.codigo AS produto_codigo,
               cl.nome AS cliente, u.nome AS responsavel
        FROM chamados c
        JOIN produtos p ON p.id = c.produto_id
        LEFT JOIN clientes cl ON cl.id = c.cliente_id
        LEFT JOIN usuarios u ON u.id = c.responsavel_id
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
    historico = db.execute(
        "SELECT * FROM chamado_historico WHERE chamado_id = ? ORDER BY id",
        (chamado_id,),
    ).fetchall()

    # Atrasado? Prazo vencido e ainda aberto/em atendimento.
    atrasado = bool(
        chamado["data_limite"]
        and chamado["data_limite"] < date.today().isoformat()
        and chamado["status"] in ("Aberto", "Em atendimento")
    )

    return render_template(
        "chamado_detalhe.html",
        chamado=chamado,
        comentarios=comentarios,
        historico=historico,
        atrasado=atrasado,
        status_lista=STATUS_CHAMADO,
        usuarios=listar_todos_usuarios(db),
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
    """Muda o status de um chamado e registra a mudança no histórico.

    O formulário manda junto um campo oculto "voltar": quando a troca é
    feita na página de detalhe, voltamos para lá; quando é feita na lista,
    voltamos para a lista.
    """
    novo_status = request.form.get("status", "")
    if novo_status not in STATUS_CHAMADO:
        flash("Status inválido.", "erro")
        return redirect(url_for("listar_chamados"))

    db = get_db()
    chamado = db.execute(
        "SELECT status FROM chamados WHERE id = ?", (chamado_id,)
    ).fetchone()
    if chamado is None:
        flash("Chamado não encontrado.", "erro")
        return redirect(url_for("listar_chamados"))

    status_antigo = chamado["status"]
    db.execute(
        "UPDATE chamados SET status = ? WHERE id = ?", (novo_status, chamado_id)
    )
    if status_antigo != novo_status:
        registrar_historico(
            db, chamado_id,
            f"Status alterado de {status_antigo} para {novo_status}.",
        )
    db.commit()
    flash(f"Chamado atualizado para '{novo_status}'.", "sucesso")
    if request.form.get("voltar") == "detalhe":
        return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))
    return redirect(url_for("listar_chamados"))


@app.route("/chamados/<int:chamado_id>/responsavel", methods=["POST"])
@login_obrigatorio
def mudar_responsavel_chamado(chamado_id):
    """Troca o responsável de um chamado e registra a mudança no histórico.

    O campo vazio significa "sem responsável". O nome do responsável
    (antigo e novo) é buscado no banco para o texto do histórico.
    """
    responsavel_id = request.form.get("responsavel_id", "")
    novo_id = int(responsavel_id) if str(responsavel_id).isdigit() else None

    db = get_db()
    chamado = db.execute(
        """
        SELECT c.responsavel_id, u.nome AS responsavel
        FROM chamados c
        LEFT JOIN usuarios u ON u.id = c.responsavel_id
        WHERE c.id = ?
        """,
        (chamado_id,),
    ).fetchone()
    if chamado is None:
        flash("Chamado não encontrado.", "erro")
        return redirect(url_for("listar_chamados"))

    responsavel_antigo = chamado["responsavel"] or "sem responsável"
    if novo_id is None:
        responsavel_novo = "sem responsável"
    else:
        usuario = db.execute(
            "SELECT nome FROM usuarios WHERE id = ?", (novo_id,)
        ).fetchone()
        if usuario is None:
            flash("Responsável inválido.", "erro")
            return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))
        responsavel_novo = usuario["nome"]

    db.execute(
        "UPDATE chamados SET responsavel_id = ? WHERE id = ?",
        (novo_id, chamado_id),
    )
    if chamado["responsavel_id"] != novo_id:
        registrar_historico(
            db, chamado_id,
            f"Responsável alterado de {responsavel_antigo} para {responsavel_novo}.",
        )
    db.commit()
    flash(f"Responsável atualizado para {responsavel_novo}.", "sucesso")
    return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))


@app.route("/chamados/<int:chamado_id>/prazo", methods=["POST"])
@login_obrigatorio
def mudar_prazo_chamado(chamado_id):
    """Troca o prazo (data limite) de um chamado e registra a mudança
    no histórico. Deixar a data em branco remove o prazo."""
    data_limite = validar_data_limite(request.form.get("data_limite", ""))
    if data_limite is None:
        flash("A data limite está inválida. Use o formato AAAA-MM-DD.", "erro")
        return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))

    db = get_db()
    chamado = db.execute(
        "SELECT data_limite FROM chamados WHERE id = ?", (chamado_id,)
    ).fetchone()
    if chamado is None:
        flash("Chamado não encontrado.", "erro")
        return redirect(url_for("listar_chamados"))

    prazo_antigo = chamado["data_limite"] or "sem prazo"
    prazo_novo = data_limite or "sem prazo"
    db.execute(
        "UPDATE chamados SET data_limite = ? WHERE id = ?",
        (data_limite or None, chamado_id),
    )
    if prazo_antigo != prazo_novo:
        registrar_historico(
            db, chamado_id,
            f"Prazo alterado de {prazo_antigo} para {prazo_novo}.",
        )
    db.commit()
    flash("Prazo atualizado.", "sucesso")
    return redirect(url_for("detalhe_chamado", chamado_id=chamado_id))


# ---------------------------------------------------------------------------
# Relatórios
# ---------------------------------------------------------------------------
@app.route("/relatorios")
@login_obrigatorio
def relatorios():
    """Página de relatórios: chamados por período, por status, por
    responsável e por cliente, e produtos por categoria.

    O período é opcional: sem datas, conta tudo. As datas vêm pela URL
    (GET), ex.: /relatorios?inicio=2026-12-01&fim=2026-12-31
    """
    db = get_db()
    inicio = request.args.get("inicio", "").strip()
    fim = request.args.get("fim", "").strip()

    # Valida as datas do filtro: inválida vira "sem filtro".
    inicio = inicio if validar_data_limite(inicio) not in (None, "") else ""
    fim = fim if validar_data_limite(fim) not in (None, "") else ""

    condicao_periodo = ""
    parametros = []
    if inicio:
        condicao_periodo += " AND date(c.data_abertura) >= ?"
        parametros.append(inicio)
    if fim:
        condicao_periodo += " AND date(c.data_abertura) <= ?"
        parametros.append(fim)

    # Chamados por status no período.
    por_status = {
        linha["status"]: linha["total"]
        for linha in db.execute(
            f"SELECT status, COUNT(*) AS total FROM chamados c"
            f" WHERE 1 = 1 {condicao_periodo} GROUP BY status",
            parametros,
        ).fetchall()
    }
    for status in STATUS_CHAMADO:
        por_status.setdefault(status, 0)
    total_periodo = sum(por_status.values())

    # Chamados por responsável no período (inclui "Sem responsável").
    por_responsavel = db.execute(
        f"""
        SELECT COALESCE(u.nome, 'Sem responsável') AS responsavel,
               COUNT(*) AS total
        FROM chamados c
        LEFT JOIN usuarios u ON u.id = c.responsavel_id
        WHERE 1 = 1 {condicao_periodo}
        GROUP BY u.id, u.nome
        ORDER BY total DESC, responsavel
        """,
        parametros,
    ).fetchall()

    # Chamados por cliente no período (inclui "Sem cliente").
    por_cliente = db.execute(
        f"""
        SELECT COALESCE(cl.nome, 'Sem cliente') AS cliente,
               COUNT(*) AS total
        FROM chamados c
        LEFT JOIN clientes cl ON cl.id = c.cliente_id
        WHERE 1 = 1 {condicao_periodo}
        GROUP BY cl.id, cl.nome
        ORDER BY total DESC, cliente
        """,
        parametros,
    ).fetchall()

    # Produtos por categoria (não depende do período: é o cadastro atual).
    produtos_por_categoria = db.execute(
        """
        SELECT c.nome AS categoria, COUNT(p.id) AS total
        FROM categorias c
        LEFT JOIN produtos p ON p.categoria_id = c.id
        GROUP BY c.id, c.nome
        ORDER BY total DESC, c.nome
        """
    ).fetchall()

    return render_template(
        "relatorios.html",
        inicio=inicio,
        fim=fim,
        total_periodo=total_periodo,
        por_status=por_status,
        barras_status=preparar_barras(
            {status: por_status[status] for status in STATUS_CHAMADO}
        ),
        por_responsavel=por_responsavel,
        por_cliente=por_cliente,
        produtos_por_categoria=produtos_por_categoria,
    )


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
