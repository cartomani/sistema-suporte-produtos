"""
seed.py — cria o banco de dados com dados de exemplo (fictícios).

Uso:
    python seed.py

O que ele faz:
  1. Apaga o banco antigo (se existir) e recria as tabelas do zero.
  2. Cria um usuário de demonstração:
       usuário: demo
       senha:   demo123
  3. Cadastra 8 categorias, 10 produtos fictícios, 9 chamados de exemplo
     (em todos os status e prioridades) e 5 comentários nos chamados.

Os produtos e chamados são inventados só para testar o sistema.
Nenhum dado real da empresa foi usado aqui.
"""

import os
import sqlite3

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")

CATEGORIAS_EXEMPLO = [
    "Periféricos",
    "Monitores",
    "Impressoras",
    "Computadores",
    "Cabos e adaptadores",
    "Redes",
    "Armazenamento",
    "Áudio",
]

PRODUTOS_EXEMPLO = [
    # (codigo, nome, categoria, preco, estoque)
    ("TEC-001", "Teclado ABNT2 com fio", "Periféricos", 89.90, 25),
    ("TEC-002", "Mouse óptico USB", "Periféricos", 45.00, 40),
    ("MON-001", 'Monitor LED 24" Full HD', "Monitores", 749.00, 12),
    ("IMP-001", "Impressora multifuncional jato de tinta", "Impressoras", 899.90, 5),
    ("NOT-001", 'Notebook 14" 8GB RAM 256GB SSD', "Computadores", 2899.00, 8),
    ("CAB-001", "Cabo HDMI 2 metros", "Cabos e adaptadores", 29.90, 100),
    ("ROT-001", "Roteador Wi-Fi dual band", "Redes", 249.00, 15),
    ("SSD-001", "SSD 480GB SATA", "Armazenamento", 199.90, 30),
    ("FON-001", "Fone de ouvido com microfone", "Áudio", 129.90, 18),
    ("WEB-001", "Webcam Full HD 1080p", "Periféricos", 159.90, 22),
]

CHAMADOS_EXEMPLO = [
    # (produto_id, titulo, descricao, prioridade, status)
    # produto_id 4 = impressora, 3 = monitor, 1 = teclado, 5 = notebook,
    # 7 = roteador, 8 = SSD, 9 = fone, 2 = mouse, 10 = webcam
    (4, "Impressora não imprime", "A impressora liga, mas não imprime nenhuma página.", "Alta", "Aberto"),
    (3, "Monitor piscando", "A tela do monitor fica piscando de tempos em tempos.", "Média", "Em atendimento"),
    (1, "Tecla espaço falhando", "A tecla de espaço só funciona às vezes.", "Baixa", "Resolvido"),
    (5, "Notebook lento na inicialização", "O notebook demora mais de 5 minutos para ligar.", "Média", "Aberto"),
    (7, "Wi-Fi caindo toda hora", "O roteador perde a conexão várias vezes ao dia.", "Alta", "Em atendimento"),
    (8, "SSD não aparece no sistema", "O SSD novo não é reconhecido pelo Windows.", "Alta", "Fechado"),
    (9, "Microfone do fone com ruído", "O microfone capta muito ruído durante as chamadas.", "Baixa", "Resolvido"),
    (2, "Mouse com duplo clique", "O botão esquerdo registra dois cliques de uma vez.", "Média", "Aberto"),
    (10, "Webcam com imagem escura", "A imagem da webcam fica muito escura mesmo com luz.", "Baixa", "Aberto"),
]

COMENTARIOS_EXEMPLO = [
    # (chamado_id, autor, texto)
    (2, "demo", "Testei outro cabo HDMI e o problema continuou. Vou verificar a fonte de alimentação do monitor."),
    (2, "demo", "O cliente informou que o pisca-pisca acontece só no período da tarde."),
    (5, "demo", "Atualizei o firmware do roteador para a versão mais recente e vou acompanhar por 2 dias."),
    (6, "demo", "O problema era o cabo SATA com defeito. Troquei o cabo e o SSD foi reconhecido."),
    (3, "demo", "Troquei a tecla e testei por 2 dias. Problema resolvido."),
]


def main():
    # Começa do zero: apaga o banco antigo, se existir.
    if os.path.exists(DATABASE):
        os.remove(DATABASE)

    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")

    # Cria as tabelas lendo o schema.sql.
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        db.executescript(f.read())

    # Usuário de demonstração. A senha "demo123" é guardada como hash,
    # nunca em texto claro.
    db.execute(
        "INSERT INTO usuarios (usuario, senha_hash) VALUES (?, ?)",
        ("demo", generate_password_hash("demo123")),
    )

    # Categorias primeiro (os produtos apontam para elas).
    db.executemany(
        "INSERT INTO categorias (nome) VALUES (?)",
        [(nome,) for nome in CATEGORIAS_EXEMPLO],
    )
    # Mapa nome da categoria -> id, para ligar cada produto à sua categoria.
    categorias = {
        linha[1]: linha[0]
        for linha in db.execute("SELECT id, nome FROM categorias").fetchall()
    }

    # Produtos e chamados de exemplo.
    db.executemany(
        "INSERT INTO produtos (codigo, nome, categoria_id, preco, estoque)"
        " VALUES (?, ?, ?, ?, ?)",
        [
            (codigo, nome, categorias[categoria], preco, estoque)
            for codigo, nome, categoria, preco, estoque in PRODUTOS_EXEMPLO
        ],
    )
    db.executemany(
        "INSERT INTO chamados (produto_id, titulo, descricao, prioridade, status)"
        " VALUES (?, ?, ?, ?, ?)",
        CHAMADOS_EXEMPLO,
    )
    db.executemany(
        "INSERT INTO chamado_comentarios (chamado_id, autor, texto)"
        " VALUES (?, ?, ?)",
        COMENTARIOS_EXEMPLO,
    )

    db.commit()
    db.close()

    print("Banco de dados criado com sucesso!")
    print("Login de demonstração -> usuário: demo | senha: demo123")
    print("Rode 'python app.py' e abra http://127.0.0.1:5000")


if __name__ == "__main__":
    main()
