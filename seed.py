"""
seed.py — cria o banco de dados com dados de exemplo (fictícios).

Uso:
    python seed.py

O que ele faz:
  1. Apaga o banco antigo (se existir) e recria as tabelas do zero.
  2. Cria um usuário de demonstração:
       usuário: demo
       senha:   demo123
  3. Cadastra 6 produtos fictícios e 4 chamados de exemplo.

Os produtos e chamados são inventados só para testar o sistema.
Nenhum dado real da empresa foi usado aqui.
"""

import os
import sqlite3

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")

PRODUTOS_EXEMPLO = [
    # (codigo, nome, categoria, preco, estoque)
    ("TEC-001", "Teclado ABNT2 com fio", "Periféricos", 89.90, 25),
    ("TEC-002", "Mouse óptico USB", "Periféricos", 45.00, 40),
    ("MON-001", 'Monitor LED 24" Full HD', "Monitores", 749.00, 12),
    ("IMP-001", "Impressora multifuncional jato de tinta", "Impressoras", 899.90, 5),
    ("NOT-001", 'Notebook 14" 8GB RAM 256GB SSD', "Computadores", 2899.00, 8),
    ("CAB-001", "Cabo HDMI 2 metros", "Cabos e adaptadores", 29.90, 100),
]

CHAMADOS_EXEMPLO = [
    # (produto_id, titulo, descricao, prioridade, status)
    # produto_id 4 = impressora, 3 = monitor, 1 = teclado, 5 = notebook
    (4, "Impressora não imprime", "A impressora liga, mas não imprime nenhuma página.", "Alta", "Aberto"),
    (3, "Monitor piscando", "A tela do monitor fica piscando de tempos em tempos.", "Média", "Em atendimento"),
    (1, "Tecla espaço falhando", "A tecla de espaço só funciona às vezes.", "Baixa", "Resolvido"),
    (5, "Notebook lento na inicialização", "O notebook demora mais de 5 minutos para ligar.", "Média", "Aberto"),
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

    # Produtos e chamados de exemplo.
    db.executemany(
        "INSERT INTO produtos (codigo, nome, categoria, preco, estoque)"
        " VALUES (?, ?, ?, ?, ?)",
        PRODUTOS_EXEMPLO,
    )
    db.executemany(
        "INSERT INTO chamados (produto_id, titulo, descricao, prioridade, status)"
        " VALUES (?, ?, ?, ?, ?)",
        CHAMADOS_EXEMPLO,
    )

    db.commit()
    db.close()

    print("Banco de dados criado com sucesso!")
    print("Login de demonstração -> usuário: demo | senha: demo123")
    print("Rode 'python app.py' e abra http://127.0.0.1:5000")


if __name__ == "__main__":
    main()
