# Sistema de Suporte e Cadastro de Produtos

Aplicação web feita com **Python + Flask + SQLite**, criada como projeto
de portfólio para quem está começando em TI e buscando estágio ou vaga de
entrada com foco em **suporte técnico** e **segurança da informação**.

## O que o sistema faz

1. **Cadastro de produtos** — código, nome, categoria, preço, estoque e
   **estoque mínimo**. Criar, listar, editar e excluir (CRUD completo).
   A categoria é escolhida de uma lista ou criada na hora, e fica
   guardada numa tabela própria no banco. Produto com estoque abaixo do
   mínimo aparece destacado como **alerta de estoque baixo** na lista e
   no painel.
2. **Chamados de suporte** — cada chamado pertence a um produto e a um
   **cliente**, e tem título, descrição, prioridade (Baixa / Média /
   Alta), status (Aberto / Em atendimento / Resolvido / Fechado),
   **responsável** e **prazo (data limite)**. Cada chamado tem uma
   página de detalhe com troca de status, troca de responsável, alteração
   de prazo e **comentários**.
3. **Prazo e atraso** — chamado com prazo vencido e ainda aberto ou em
   atendimento aparece destacado como **atrasado** na lista, no detalhe
   e no painel (com contador e link direto para os atrasados).
4. **Histórico automático do chamado** — o sistema registra sozinho cada
   mudança (criação, troca de status, troca de responsável e mudança de
   prazo) com data, hora e quem fez. É a "auditoria" do atendimento.
5. **Clientes** — cadastro simples (nome, telefone, e-mail) e a página
   de cada cliente mostra todos os chamados dele.
6. **Usuários e perfis** — **Administrador** pode tudo, inclusive
   cadastrar, editar e excluir usuários; **Atendente** usa o sistema no
   dia a dia, mas não gerencia usuários. Todo usuário pode **trocar a
   própria senha**.
7. **Painel (dashboard) com estatísticas** — cartões com os totais e
   gráficos de barras (só CSS, sem biblioteca): chamados por status,
   chamados por prioridade e produtos por categoria, além dos últimos
   chamados — e alertas de chamados atrasados e de estoque baixo.
8. **Relatórios** — chamados por período, por status, por responsável e
   por cliente, e produtos por categoria.
9. **Busca e filtros** — produtos por nome ou código e por categoria;
   chamados por status, prioridade, responsável, cliente e "só
   atrasados". As listas têm **paginação** (10 por página).
10. **Exportar para CSV** — baixa a lista de produtos e a lista de
    chamados (com os filtros aplicados) num arquivo que abre no Excel ou
    no Planilhas.
11. **Segurança básica** — login com senha guardada com **hash** (nunca
    em texto claro), sessão de usuário, controle por perfil, validação
    das entradas e consultas **parametrizadas** (proteção contra SQL
    injection).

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

Abra o navegador em **http://127.0.0.1:5000** e entre com um dos
logins de demonstração:

| Usuário  | Senha     | Perfil         |
| -------- | --------- | -------------- |
| `demo`   | `demo123` | Administrador  |
| `ana`    | `ana123`  | Atendente      |
| `carlos` | `carlos123` | Atendente    |

> Se você já tinha o banco da versão anterior do projeto, apague o arquivo
> `database.db` e rode `python seed.py` de novo: o esquema do banco mudou
> (agora tem as tabelas `clientes` e `chamado_historico`, perfil e nome nos
> `usuarios`, cliente, responsável e prazo nos `chamados`, e estoque mínimo
> nos `produtos`). O `seed.py` sempre recria tudo do zero.

## O que testar depois de rodar

1. Fazer login com `demo` / `demo123` e ver o painel com os cartões e os
   gráficos de chamados por status, por prioridade e produtos por categoria.
2. Cadastrar um produto novo em **Produtos → Novo produto**, escolhendo uma
   categoria da lista ou digitando uma categoria nova, e definindo o
   estoque mínimo.
3. Buscar um produto pelo nome em **Produtos** e filtrar por categoria.
   Cadastrar mais produtos até passar de 10 e mudar de página para ver a
   paginação.
4. Clicar em **Exportar CSV** em Produtos e abrir o arquivo no Excel ou no
   Planilhas.
5. Editar o preço ou o estoque de um produto. Abaixe o estoque da
   impressora para menos que o mínimo e veja o alerta de estoque baixo na
   lista e no painel.
6. Abrir um chamado para ele em **Chamados → Abrir chamado**, escolhendo
   cliente, responsável e prazo.
7. Clicar no título do chamado para abrir a página de detalhe, adicionar um
   comentário, trocar o responsável e o prazo, e mudar o status para
   **Em atendimento**, depois **Resolvido** e **Fechado** — o **Histórico**
   registra cada mudança e o painel atualiza as contagens.
8. Filtrar os chamados por status, prioridade, responsável, cliente e
   marcar "Só atrasados" para ver os 2 chamados com prazo vencido.
9. Exportar os chamados em CSV e abrir o arquivo: a coluna "atrasado"
   mostra Sim/Não.
10. Abrir **Relatórios**, filtrar por um período e ver os chamados por
    status, por responsável e por cliente, e os produtos por categoria.
11. Abrir **Clientes**, clicar num cliente e ver os chamados dele.
12. Como administrador, abrir **Usuários**, cadastrar um usuário novo como
    Atendente e entrar com ele: o menu Usuários some (só o administrador
    vê). Tentar abrir `/usuarios` logado como atendente: o sistema barra.
13. Trocar a própria senha em **Trocar senha** (no rodapé da barra lateral)
    e entrar de novo com a senha nova.
14. Tentar excluir um produto que tem chamado: o sistema impede e explica
    o motivo.
15. Tentar cadastrar dois produtos com o mesmo código: o sistema avisa que
    o código já existe.
16. Sair e tentar abrir `http://127.0.0.1:5000/produtos` sem login: o
    sistema manda para o login.

## Estrutura de pastas

```
sistema-suporte-produtos/
├── app.py             # A aplicação Flask: rotas, login e regras do sistema
├── schema.sql         # A estrutura das tabelas do banco de dados
├── seed.py            # Cria o banco com usuários, clientes e dados de exemplo
├── requirements.txt   # Dependências do Python (só o Flask)
├── .gitignore         # O que o Git deve ignorar (banco, venv, cache)
├── README.md          # Este arquivo
├── static/
│   └── style.css      # Estilo das páginas (layout, cartões, gráficos, responsivo)
└── templates/
    ├── base.html          # Layout comum a todas as páginas
    ├── login.html         # Tela de login
    ├── dashboard.html     # Painel com estatísticas, gráficos e alertas
    ├── produtos.html      # Lista de produtos com busca, filtro, paginação e CSV
    ├── produto_form.html  # Formulário de produto (novo e editar)
    ├── chamados.html      # Lista de chamados com filtros, paginação e CSV
    ├── chamado_detalhe.html  # Detalhe do chamado, status, responsável, prazo, histórico e comentários
    ├── chamado_form.html  # Formulário para abrir chamado
    ├── clientes.html      # Lista de clientes
    ├── cliente_form.html  # Formulário de cliente (novo e editar)
    ├── cliente_detalhe.html  # Cliente e os chamados dele
    ├── usuarios.html      # Lista de usuários (só administrador)
    ├── usuario_form.html  # Formulário de usuário (novo e editar)
    ├── relatorios.html    # Relatórios por período, status, responsável e cliente
    └── trocar_senha.html  # Troca da própria senha
```

## O que este projeto demonstra

| Assunto | Onde está no código |
| ------- | ------------------- |
| Rotas e formulários web | `app.py` — `@app.route(...)` |
| CRUD completo | Rotas de `/produtos` (criar, listar, editar, excluir) |
| Banco de dados relacional | `schema.sql` — 8 tabelas com chaves estrangeiras |
| Relacionamento entre tabelas | Chamado pertence a um produto (`produto_id`, `JOIN`), a um cliente e a um responsável; produto pertence a uma categoria; comentário e histórico pertencem a um chamado |
| Normalização | Categorias numa tabela própria (`categorias`) em vez de texto repetido |
| Agregações em SQL | `COUNT` + `GROUP BY` no painel e nos relatórios (chamados por status/prioridade/responsável/cliente, produtos por categoria) |
| Busca e filtros | `LIKE` e filtros por `request.args` (GET) nas listas |
| Paginação | `LIMIT` + `OFFSET` e contagem total nas listas de produtos e chamados |
| Exportação de dados | Rotas `/produtos/exportar.csv` e `/chamados/exportar.csv` com `csv.writer` e `Response` |
| Autenticação | Login com sessão e o decorador `@login_obrigatorio` |
| Controle de acesso por perfil | Decorador `@admin_obrigatorio` e menu condicional no template |
| Senha com hash | `werkzeug.security.generate_password_hash` / `check_password_hash` |
| Proteção contra SQL injection | Consultas com `?` (parametrizadas) em todo o `app.py` |
| Validação de entradas | Funções `validar_produto()`, `validar_usuario()` e `validar_data_limite()` e checagens nas rotas |
| Datas e prazos | Comparação de datas em texto AAAA-MM-DD para detectar chamado atrasado |
| Histórico e auditoria | Tabela `chamado_historico` preenchida automaticamente a cada mudança |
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

1. Escrever testes automatizados com `pytest` para as rotas principais.
2. Criar um gráfico com JavaScript (ex.: Chart.js) no lugar das barras de CSS.
3. Enviar e-mail quando um chamado ficar atrasado ou for atribuído a alguém.
4. Anexar arquivos (fotos, notas fiscais) aos chamados.

## Certificações

Microcertificados da Universidade São Judas Tadeu (160h cada, concluídos):

- **Ambientes computacionais e conectividade** — Universidade São Judas Tadeu — jul/2025 — 160h
- **Sistemas computacionais e segurança** — Universidade São Judas Tadeu — jul/2025 — 160h
- **Programação de soluções computacionais** — Universidade São Judas Tadeu — dez/2025 — 160h
- **Modelagem de software** — Universidade São Judas Tadeu — dez/2025 — 160h
- **Exploração Digital e Fundamentos Tecnológicos** — Universidade São Judas Tadeu — jul/2026 — 160h
- **Matemática Computacional Aplicada** — Universidade São Judas Tadeu — jul/2026 — 160h
