# Sistema de Suporte e Cadastro de Produtos

Aplicação web simples feita com **Python + Flask + SQLite**, criada como projeto
de portfólio para quem está começando em TI e buscando estágio ou vaga de
entrada com foco em **suporte técnico** e **segurança da informação**.

## O que o sistema faz

1. **Cadastro de produtos** — código, nome, categoria, preço e estoque.
   Criar, listar, editar e excluir (CRUD completo).
2. **Chamados de suporte** — cada chamado pertence a um produto e tem
   título, descrição, prioridade (Baixa / Média / Alta) e status
   (Aberto / Em atendimento / Resolvido).
3. **Segurança básica** — login com senha guardada com **hash** (nunca em
   texto claro), sessão de usuário, validação das entradas e consultas
   **parametrizadas** (proteção contra SQL injection).
4. **Painel (dashboard)** — contagens de produtos, chamados abertos e
   resolvidos, e os últimos chamados.

## Como rodar

Você só precisa do Python 3.10 ou mais novo instalado.

```bash
# 1. Entrar na pasta do projeto
cd sistema-suporte-produtos

# 2. Criar e ativar o ambiente virtual (isola as dependências do projeto)
python -m venv venv

# No Windows:
venv\Scripts\activate
# No Linux/Mac:
source venv/bin/activate

# 3. Instalar as dependências
pip install -r requirements.txt

# 4. Criar o banco com dados de exemplo
python seed.py

# 5. Rodar o sistema
python app.py
```

Abra o navegador em **http://127.0.0.1:5000** e entre com:

| Campo   | Valor   |
| ------- | ------- |
| Usuário | `demo`  |
| Senha   | `demo123` |

## O que testar depois de rodar

1. Fazer login com `demo` / `demo123` e ver o painel.
2. Cadastrar um produto novo em **Produtos → Novo produto**.
3. Editar o preço ou o estoque desse produto.
4. Abrir um chamado para ele em **Chamados → Abrir chamado**.
5. Mudar o status do chamado para **Em atendimento** e depois **Resolvido**.
6. Tentar excluir um produto que tem chamado: o sistema impede e explica o motivo.
7. Tentar cadastrar dois produtos com o mesmo código: o sistema avisa que o código já existe.
8. Sair e tentar abrir `http://127.0.0.1:5000/produtos` sem login: o sistema manda para o login.

## Estrutura de pastas

```
sistema-suporte-produtos/
├── app.py             # A aplicação Flask: rotas, login e regras do sistema
├── schema.sql         # A estrutura das tabelas do banco de dados
├── seed.py            # Cria o banco com usuário demo e dados de exemplo
├── requirements.txt   # Dependências do Python (só o Flask)
├── .gitignore         # O que o Git deve ignorar (banco, venv, cache)
├── README.md          # Este arquivo
├── static/
│   └── style.css      # Estilo mínimo das páginas
└── templates/
    ├── base.html          # Layout comum a todas as páginas
    ├── login.html         # Tela de login
    ├── dashboard.html     # Painel com contagens
    ├── produtos.html      # Lista de produtos
    ├── produto_form.html  # Formulário de produto (novo e editar)
    ├── chamados.html      # Lista de chamados
    └── chamado_form.html  # Formulário para abrir chamado
```

## O que este projeto demonstra

| Assunto | Onde está no código |
| ------- | ------------------- |
| Rotas e formulários web | `app.py` — `@app.route(...)` |
| CRUD completo | Rotas de `/produtos` (criar, listar, editar, excluir) |
| Banco de dados relacional | `schema.sql` — 3 tabelas com chave estrangeira |
| Relacionamento entre tabelas | Chamado pertence a um produto (`produto_id`, `JOIN`) |
| Autenticação | Login com sessão e o decorador `@login_obrigatorio` |
| Senha com hash | `werkzeug.security.generate_password_hash` / `check_password_hash` |
| Proteção contra SQL injection | Consultas com `?` (parametrizadas) em todo o `app.py` |
| Validação de entradas | Função `validar_produto()` e checagens nas rotas |
| Templates | Pasta `templates/` com Jinja2 e herança (`base.html`) |

## Decisões técnicas (por que foi feito assim)

- **Flask em vez de Django:** o Django faz muita coisa sozinho e esconde o
  funcionamento. O Flask mostra cada parte (rota, banco, sessão), o que é
  melhor para aprender e para explicar numa entrevista.
- **SQLite em vez de MySQL/PostgreSQL:** o banco é um arquivo só, não precisa
  instalar nem configurar servidor. Para um projeto de estudo, é o suficiente —
  e o SQL aprendido aqui vale para os outros bancos.
- **Tudo em um arquivo `app.py`:** o projeto é pequeno e fica mais fácil de
  acompanhar o fluxo. Quando crescer, o natural é separar em pacotes
  (`routes/`, `models/`), o que é um bom próximo passo de estudo.
- **Sem JavaScript no front-end:** as páginas são HTML + formulários comuns.
  O objetivo é demonstrar o back-end; JavaScript pode ser o próximo passo.
- **Senha de demonstração fraca de propósito:** `demo123` existe só para
  testar. Em um sistema real, cada usuário teria sua própria senha forte e a
  chave secreta viria de variável de ambiente.

## Próximos passos sugeridos (para continuar estudando)

1. Criar uma página de detalhe do chamado com o histórico de mudanças.
2. Permitir cadastrar novos usuários (com senha forte) pela própria aplicação.
3. Adicionar busca e filtro na lista de produtos e de chamados.
4. Escrever testes automatizados com `pytest` para as rotas principais.
5. Publicar no GitHub e colocar o link no currículo e no LinkedIn.


## Certificações
Microcertificados da Universidade São Judas Tadeu (160h cada, concluídos):
- **Ambientes computacionais e conectividade** — Universidade São Judas Tadeu — jul/2025 — 160h
- **Sistemas computacionais e segurança** — Universidade São Judas Tadeu — jul/2025 — 160h
- **Programação de soluções computacionais** — Universidade São Judas Tadeu — dez/2025 — 160h
- **Modelagem de software** — Universidade São Judas Tadeu — dez/2025 — 160h
- **Exploração Digital e Fundamentos Tecnológicos** — Universidade São Judas Tadeu — jul/2026 — 160h
- **Matemática Computacional Aplicada** — Universidade São Judas Tadeu — jul/2026 — 160h
