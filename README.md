# Sistema de Suporte e Cadastro de Produtos

Aplicação web feita com **Python + Flask + SQLite**, criada como projeto
de portfólio para quem está começando em TI e buscando estágio ou vaga de
entrada com foco em **suporte técnico** e **segurança da informação**.

## O que o sistema faz

1. **Cadastro de produtos** — código, nome, categoria, preço e estoque.
   Criar, listar, editar e excluir (CRUD completo). A categoria é
   escolhida de uma lista ou criada na hora, e fica guardada numa tabela
   própria no banco.
2. **Chamados de suporte** — cada chamado pertence a um produto e tem
   título, descrição, prioridade (Baixa / Média / Alta) e status
   (Aberto / Em atendimento / Resolvido / Fechado). Cada chamado tem uma
   página de detalhe com troca de status e **comentários** (o histórico
   do atendimento).
3. **Painel (dashboard) com estatísticas** — cartões com os totais e
   gráficos de barras (só CSS, sem biblioteca): chamados por status,
   chamados por prioridade e produtos por categoria, além dos últimos
   chamados.
4. **Busca e filtros** — produtos por nome ou código e por categoria;
   chamados por status e prioridade.
5. **Exportar produtos para CSV** — baixa a lista (com os filtros
   aplicados) num arquivo que abre no Excel ou no Planilhas.
6. **Segurança básica** — login com senha guardada com **hash** (nunca em
   texto claro), sessão de usuário, validação das entradas e consultas
   **parametrizadas** (proteção contra SQL injection).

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

> Se você já tinha o banco da versão anterior do projeto, apague o arquivo
> `database.db` e rode `python seed.py` de novo: o esquema do banco mudou
> (agora tem as tabelas `categorias` e `chamado_comentarios`, e o status
> `Fechado` nos chamados). O `seed.py` sempre recria tudo do zero.

## O que testar depois de rodar

1. Fazer login com `demo` / `demo123` e ver o painel com os cartões e os
   gráficos de chamados por status, por prioridade e produtos por categoria.
2. Cadastrar um produto novo em **Produtos → Novo produto**, escolhendo uma
   categoria da lista ou digitando uma categoria nova.
3. Buscar um produto pelo nome em **Produtos** e filtrar por categoria.
4. Clicar em **Exportar CSV** e abrir o arquivo no Excel ou no Planilhas.
5. Editar o preço ou o estoque de um produto.
6. Abrir um chamado para ele em **Chamados → Abrir chamado**.
7. Clicar no título do chamado para abrir a página de detalhe, adicionar um
   comentário e mudar o status para **Em atendimento**, depois **Resolvido**
   e **Fechado** — o painel atualiza as contagens.
8. Filtrar os chamados por status e por prioridade.
9. Tentar excluir um produto que tem chamado: o sistema impede e explica o motivo.
10. Tentar cadastrar dois produtos com o mesmo código: o sistema avisa que o código já existe.
11. Sair e tentar abrir `http://127.0.0.1:5000/produtos` sem login: o sistema manda para o login.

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
│   └── style.css      # Estilo das páginas (layout, cartões, gráficos, responsivo)
└── templates/
    ├── base.html          # Layout comum a todas as páginas
    ├── login.html         # Tela de login
    ├── dashboard.html     # Painel com estatísticas e gráficos
    ├── produtos.html      # Lista de produtos com busca, filtro e exportar CSV
    ├── produto_form.html  # Formulário de produto (novo e editar)
    ├── chamados.html      # Lista de chamados com filtros
    ├── chamado_detalhe.html  # Detalhe do chamado, status e comentários
    └── chamado_form.html  # Formulário para abrir chamado
```

## O que este projeto demonstra

| Assunto | Onde está no código |
| ------- | ------------------- |
| Rotas e formulários web | `app.py` — `@app.route(...)` |
| CRUD completo | Rotas de `/produtos` (criar, listar, editar, excluir) |
| Banco de dados relacional | `schema.sql` — 5 tabelas com chaves estrangeiras |
| Relacionamento entre tabelas | Chamado pertence a um produto (`produto_id`, `JOIN`); produto pertence a uma categoria; comentário pertence a um chamado |
| Normalização | Categorias numa tabela própria (`categorias`) em vez de texto repetido |
| Agregações em SQL | `COUNT` + `GROUP BY` no painel (chamados por status/prioridade, produtos por categoria) |
| Busca e filtros | `LIKE` e filtros por `request.args` (GET) nas listas |
| Exportação de dados | Rota `/produtos/exportar.csv` com `csv.writer` e `Response` |
| Autenticação | Login com sessão e o decorador `@login_obrigatorio` |
| Senha com hash | `werkzeug.security.generate_password_hash` / `check_password_hash` |
| Proteção contra SQL injection | Consultas com `?` (parametrizadas) em todo o `app.py` |
| Validação de entradas | Função `validar_produto()` e checagens nas rotas |
| Templates | Pasta `templates/` com Jinja2 e herança (`base.html`) |
| Gráficos sem biblioteca | Barras em CSS puro no painel (`preparar_barras()` no `app.py`) |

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
- **Categorias em tabela própria:** evita o mesmo nome de categoria escrito
  de jeitos diferentes ("Periféricos" e "perifericos" seriam categorias
  diferentes se fosse texto livre) e permite contar produtos por categoria.
- **Gráficos em CSS puro:** sem instalar biblioteca de gráficos, o painel
  mostra as estatísticas com barras simples — e o cálculo da largura fica
  no Python, fácil de explicar.
- **Sem JavaScript no front-end:** as páginas são HTML + formulários comuns.
  O objetivo é demonstrar o back-end; JavaScript pode ser o próximo passo.
- **Senha de demonstração fraca de propósito:** `demo123` existe só para
  testar. Em um sistema real, cada usuário teria sua própria senha forte e a
  chave secreta viria de variável de ambiente.

## Próximos passos sugeridos (para continuar estudando)

1. Permitir cadastrar novos usuários (com senha forte) pela própria aplicação.
2. Escrever testes automatizados com `pytest` para as rotas principais.
3. Adicionar paginação nas listas de produtos e chamados.
4. Publicar no GitHub e colocar o link no currículo e no LinkedIn.
5. Criar um gráfico com JavaScript (ex.: Chart.js) no lugar das barras de CSS.

## Certificações

Microcertificados da Universidade São Judas Tadeu (160h cada, concluídos):

- **Ambientes computacionais e conectividade** — Universidade São Judas Tadeu — jul/2025 — 160h
- **Sistemas computacionais e segurança** — Universidade São Judas Tadeu — jul/2025 — 160h
- **Programação de soluções computacionais** — Universidade São Judas Tadeu — dez/2025 — 160h
- **Modelagem de software** — Universidade São Judas Tadeu — dez/2025 — 160h
- **Exploração Digital e Fundamentos Tecnológicos** — Universidade São Judas Tadeu — jul/2026 — 160h
- **Matemática Computacional Aplicada** — Universidade São Judas Tadeu — jul/2026 — 160h
