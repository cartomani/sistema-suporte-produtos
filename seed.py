"""
seed.py — cria o banco de dados com dados de exemplo (fictícios).

Uso:
    python seed.py

O que ele faz:
  1. Apaga o banco antigo (se existir) e recria as tabelas do zero.
  2. Cria três usuários de demonstração:
       usuário: demo   | senha: demo123   | perfil: Administrador
       usuário: ana    | senha: ana123    | perfil: Atendente
       usuário: carlos | senha: carlos123 | perfil: Atendente
  3. Cadastra 4 clientes fictícios, 8 categorias, 10 produtos (2 deles
     com o estoque abaixo do mínimo, para mostrar o alerta), 10 chamados
     de exemplo (com cliente, responsável e prazo — 2 deles atrasados)
     e comentários e registros de histórico nos chamados.

Os produtos, clientes e chamados são inventados só para testar o sistema.
Nenhum dado real da empresa foi usado aqui.
"""

import os
import sqlite3
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")

USUARIOS_EXEMPLO = [
    # (nome, usuario, senha, perfil)
    ("Administrador Demo", "demo", "demo123", "Administrador"),
    ("Ana Souza", "ana", "ana123", "Atendente"),
    ("Carlos Lima", "carlos", "carlos123", "Atendente"),
]

CLIENTES_EXEMPLO = [
    # (nome, telefone, email)
    ("Mercado Bom Preço", "(11) 4002-1001", "contato@mercadobompreco.com.br"),
    ("Papelaria Central", "(11) 4002-1002", "atendimento@papelariacentral.com.br"),
    ("Clínica Vida Plena", "(11) 4002-1003", "recepcao@clinicavidaplena.com.br"),
    ("Oficina do Zé", "(11) 4002-1004", "oficinadoze@gmail.com"),
]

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
    # (codigo, nome, categoria, preco, estoque, estoque_minimo)
    ("TEC-001", "Teclado ABNT2 com fio", "Periféricos", 89.90, 25, 5),
    ("TEC-002", "Mouse óptico USB", "Periféricos", 45.00, 40, 10),
    ("MON-001", 'Monitor LED 24" Full HD', "Monitores", 749.00, 12, 3),
    # Impressora com estoque (5) abaixo do mínimo (8): aparece o alerta.
    ("IMP-001", "Impressora multifuncional jato de tinta", "Impressoras", 899.90, 5, 8),
    # Notebook com estoque (8) abaixo do mínimo (10): aparece o alerta.
    ("NOT-001", 'Notebook 14" 8GB RAM 256GB SSD', "Computadores", 2899.00, 8, 10),
    ("CAB-001", "Cabo HDMI 2 metros", "Cabos e adaptadores", 29.90, 100, 20),
    ("ROT-001", "Roteador Wi-Fi dual band", "Redes", 249.00, 15, 5),
    ("SSD-001", "SSD 480GB SATA", "Armazenamento", 199.90, 30, 5),
    ("FON-001", "Fone de ouvido com microfone", "Áudio", 129.90, 18, 5),
    ("WEB-001", "Webcam Full HD 1080p", "Periféricos", 159.90, 22, 5),
]


def prazo(dias):
    """Devolve uma data AAAA-MM-DD daqui a `dias` (negativo = no passado).

    Usado para os prazos dos chamados de exemplo: alguns já venceram
    (atrasados) e outros ainda estão dentro do prazo.
    """
    return (date.today() + timedelta(days=dias)).isoformat()


CHAMADOS_EXEMPLO = [
    # (produto_id, cliente_id, responsavel_id, titulo, descricao,
    #  prioridade, status, data_limite)
    # produto: 4 = impressora, 3 = monitor, 1 = teclado, 5 = notebook,
    # 7 = roteador, 8 = SSD, 9 = fone, 2 = mouse, 10 = webcam
    # cliente: 1 = Mercado Bom Preço, 2 = Papelaria Central,
    # 3 = Clínica Vida Plena, 4 = Oficina do Zé
    # responsável: 1 = demo, 2 = Ana, 3 = Carlos (None = sem responsável)
    # Prazo vencido há 3 dias, ainda Aberto -> ATRASADO.
    (4, 1, 2, "Impressora não imprime", "A impressora liga, mas não imprime nenhuma página.", "Alta", "Aberto", prazo(-3)),
    (3, 2, 2, "Monitor piscando", "A tela do monitor fica piscando de tempos em tempos.", "Média", "Em atendimento", prazo(2)),
    (1, 3, 3, "Tecla espaço falhando", "A tecla de espaço só funciona às vezes.", "Baixa", "Resolvido", prazo(5)),
    (5, 1, 3, "Notebook lento na inicialização", "O notebook demora mais de 5 minutos para ligar.", "Média", "Aberto", prazo(4)),
    # Prazo vencido ontem, ainda Em atendimento -> ATRASADO.
    (7, 4, 2, "Wi-Fi caindo toda hora", "O roteador perde a conexão várias vezes ao dia.", "Alta", "Em atendimento", prazo(-1)),
    (8, 2, None, "SSD não aparece no sistema", "O SSD novo não é reconhecido pelo Windows.", "Alta", "Fechado", prazo(-10)),
    (9, 3, 3, "Microfone do fone com ruído", "O microfone capta muito ruído durante as chamadas.", "Baixa", "Resolvido", prazo(1)),
    (2, 4, None, "Mouse com duplo clique", "O botão esquerdo registra dois cliques de uma vez.", "Média", "Aberto", None),
    (10, 1, 2, "Webcam com imagem escura", "A imagem da webcam fica muito escura mesmo com luz.", "Baixa", "Aberto", prazo(7)),
    (4, 2, 3, "Impressora com papel atolado", "O papel atola toda vez que imprime frente e verso.", "Média", "Em atendimento", prazo(3)),
]

COMENTARIOS_EXEMPLO = [
    # (chamado_id, autor, texto)
    (2, "Ana Souza", "Testei outro cabo HDMI e o problema continuou. Vou verificar a fonte de alimentação do monitor."),
    (2, "Ana Souza", "O cliente informou que o pisca-pisca acontece só no período da tarde."),
    (5, "Ana Souza", "Atualizei o firmware do roteador para a versão mais recente e vou acompanhar por 2 dias."),
    (6, "Carlos Lima", "O problema era o cabo SATA com defeito. Troquei o cabo e o SSD foi reconhecido."),
    (3, "Carlos Lima", "Troquei a tecla e testei por 2 dias. Problema resolvido."),
]

HISTORICO_EXEMPLO = [
    # (chamado_id, autor, acao)
    (2, "Ana Souza", "Chamado aberto."),
    (2, "Ana Souza", "Status alterado de Aberto para Em atendimento."),
    (2, "Administrador Demo", "Responsável alterado de sem responsável para Ana Souza."),
    (5, "Ana Souza", "Chamado aberto."),
    (5, "Ana Souza", "Status alterado de Aberto para Em atendimento."),
    (6, "Carlos Lima", "Chamado aberto."),
    (6, "Carlos Lima", "Status alterado de Aberto para Em atendimento."),
    (6, "Carlos Lima", "Status alterado de Em atendimento para Resolvido."),
    (6, "Carlos Lima", "Status alterado de Resolvido para Fechado."),
    (3, "Carlos Lima", "Chamado aberto."),
    (3, "Carlos Lima", "Status alterado de Aberto para Resolvido."),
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

    # Usuários de demonstração. As senhas são guardadas como hash,
    # nunca em texto claro.
    db.executemany(
        "INSERT INTO usuarios (nome, usuario, senha_hash, perfil) VALUES (?, ?, ?, ?)",
        [
            (nome, usuario, generate_password_hash(senha), perfil)
            for nome, usuario, senha, perfil in USUARIOS_EXEMPLO
        ],
    )

    # Clientes de exemplo.
    db.executemany(
        "INSERT INTO clientes (nome, telefone, email) VALUES (?, ?, ?)",
        CLIENTES_EXEMPLO,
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

    # Produtos (agora com estoque mínimo) e chamados de exemplo.
    db.executemany(
        "INSERT INTO produtos (codigo, nome, categoria_id, preco, estoque, estoque_minimo)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [
            (codigo, nome, categorias[categoria], preco, estoque, estoque_minimo)
            for codigo, nome, categoria, preco, estoque, estoque_minimo
            in PRODUTOS_EXEMPLO
        ],
    )
    db.executemany(
        "INSERT INTO chamados (produto_id, cliente_id, responsavel_id, titulo,"
        " descricao, prioridade, status, data_limite)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        CHAMADOS_EXEMPLO,
    )
    db.executemany(
        "INSERT INTO chamado_comentarios (chamado_id, autor, texto)"
        " VALUES (?, ?, ?)",
        COMENTARIOS_EXEMPLO,
    )
    db.executemany(
        "INSERT INTO chamado_historico (chamado_id, autor, acao)"
        " VALUES (?, ?, ?)",
        HISTORICO_EXEMPLO,
    )

    db.commit()
    db.close()

    print("Banco de dados criado com sucesso!")
    print("Logins de demonstração:")
    print("  Administrador -> usuário: demo   | senha: demo123")
    print("  Atendente     -> usuário: ana    | senha: ana123")
    print("  Atendente     -> usuário: carlos | senha: carlos123")
    print("Rode 'python app.py' e abra http://127.0.0.1:5000")


if __name__ == "__main__":
    main()
