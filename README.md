# Pipeline de Dados: API REST → MongoDB Atlas → MySQL

Pipeline completo de engenharia de dados que extrai registros de uma API REST, persiste no **MongoDB Atlas**, aplica transformações e exporta para **MySQL** e arquivos **CSV**.

---

## 📐 Arquitetura do Pipeline

```
┌─────────────┐
│   API REST  │  GET /produtos  (9.435 registros)
└──────┬──────┘
       │ JSON
       ▼
┌────────────────────────────┐
│  scripts/                  │
│  extract_and_save_data.py  │  Ingestão bruta no MongoDB Atlas
└──────┬─────────────────────┘
       │ MongoDB Atlas
       ▼
┌────────────────────────────┐       ┌──────────────────────────────────────┐
│  scripts/                  │       │  data/tabela_livros_script.csv       │
│  transform_data.py         │──────►│  data/tabela_produtos_script.csv     │
└──────┬─────────────────────┘       └──────────────────────────────────────┘
       │ CSV
       ▼
┌────────────────────────────┐
│  scripts/                  │  Carga no MySQL (db_produtos_teste)
│  save_data_mysql.py        │
└────────────────────────────┘
```

---

## 🗂️ Estrutura do Projeto

```
pipeline-python-mongo-mysql/
│
├── scripts/
│   ├── extract_and_save_data.py    # Etapa 1 — Extração da API e ingestão no MongoDB
│   ├── transform_data.py           # Etapa 2 — Transformação e exportação para CSV
│   └── save_data_mysql.py          # Etapa 3 — Carga no MySQL
│
├── notebooks/
│   ├── extract_and_save_data.ipynb # Exploração interativa da etapa 1
│   ├── transform_data.ipynb        # Exploração interativa da etapa 2
│   └── save_data_mysql.ipynb       # Exploração interativa da etapa 3
│
├── data/
│   ├── tabela_livros.csv                  # CSV completo de livros
│   ├── tabela_livros_script.csv           # CSV de livros gerado pela etapa 2
│   ├── tabela_produtos_2021_em_diante.csv # CSV de produtos filtrados por ano
│   └── tabela_produtos_script.csv         # CSV de produtos gerado pela etapa 2
│
├── src/                        # Módulos auxiliares
├── .env.example                # Template de variáveis de ambiente
├── .gitignore
└── README.md
```

---

## 🚀 Etapas do Pipeline

### Etapa 1 — `scripts/extract_and_save_data.py`
Conecta ao MongoDB Atlas, extrai os dados da API REST de produtos e os insere na collection `produtos`.

### Etapa 2 — `scripts/transform_data.py`
Lê os documentos da collection, renomeia campos geográficos (`lat` → `Latitude`, `lon` → `Longitude`), filtra por categoria e por intervalo de anos via regex, formata datas para ISO 8601 e exporta dois CSVs para `data/`.

### Etapa 3 — `scripts/save_data_mysql.py`
Cria o banco `db_produtos_teste` e a tabela `tb_livros` no MySQL (idempotente), lê o CSV de livros gerado na etapa anterior e faz a carga em lote com `executemany`.

---

## ⚙️ Pré-requisitos

| Ferramenta             | Versão mínima |
|------------------------|---------------|
| Python                 | 3.10+         |
| MongoDB Atlas          | Cluster ativo |
| MySQL Server           | 8.0+          |
| pymongo                | 4.0+          |
| requests               | 2.28+         |
| pandas                 | 1.5+          |
| mysql-connector-python | 8.0+          |
| python-dotenv          | 1.0+          |

---

## 🔧 Instalação

```bash
# 1. Clone o repositório
git clone https://github.com/blougouras/pipeline-python-mongo-mysql.git
cd pipeline-python-mongo-mysql

# 2. Crie e ative o ambiente virtual
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Configure as variáveis de ambiente
cp .env.example .env
# edite o .env com suas credenciais
```

---

## 🔑 Variáveis de Ambiente

Copie `.env.example` para `.env` e preencha os valores:

| Variável      | Obrigatória | Padrão                          | Descrição                       |
|---------------|-------------|----------------------------------|---------------------------------|
| `MONGO_URI`   | ✅ Sim      | —                                | URI de conexão do MongoDB Atlas |
| `MONGO_DB`    | ❌ Não      | `db_produtos_desafio`            | Nome do banco MongoDB           |
| `MONGO_COL`   | ❌ Não      | `produtos`                       | Nome da collection MongoDB      |
| `API_URL`     | ❌ Não      | `https://labdados.com/produtos`  | Endpoint da API de origem       |
| `DB_HOST`     | ✅ Sim      | —                                | Host do servidor MySQL          |
| `DB_USERNAME` | ✅ Sim      | —                                | Usuário do MySQL                |
| `DB_PASSWORD` | ✅ Sim      | —                                | Senha do MySQL                  |

> ⚠️ O arquivo `.env` está no `.gitignore` e **nunca** deve ser versionado.

---

## ▶️ Execução

Execute as etapas **em ordem** a partir da raiz do projeto:

```bash
# Etapa 1 — Extração e ingestão no MongoDB
python scripts/extract_and_save_data.py

# Etapa 2 — Transformação e exportação para CSV
python scripts/transform_data.py

# Etapa 3 — Carga no MySQL
python scripts/save_data_mysql.py
```

Saída esperada (etapa 1):
```
[OK] Conexão com o MongoDB Atlas estabelecida.
[OK] 9435 registro(s) extraído(s) da API.
[OK] 9435 documento(s) inserido(s) na collection 'produtos'.

Resumo — documentos inseridos: 9435
[OK] Conexão encerrada.
```

---

## 🧩 Referência das Funções

### `extract_and_save_data.py`

| Função             | Descrição                                             |
|--------------------|-------------------------------------------------------|
| `connect_mongo`    | Cria o `MongoClient` e valida a conexão via ping     |
| `get_database`     | Retorna referência ao banco de dados                 |
| `get_collection`   | Retorna referência à collection                      |
| `extract_api_data` | GET na API com validação de status e formato         |
| `insert_data`      | Inserção em lote com tratamento de erros parciais    |

### `transform_data.py`

| Função                 | Descrição                                              |
|------------------------|--------------------------------------------------------|
| `visualize_collection` | Imprime todos os documentos (uso em desenvolvimento)  |
| `rename_column`        | Renomeia campo via `$rename` diretamente no servidor  |
| `select_category`      | Filtra documentos por `Categoria do Produto`          |
| `make_regex`           | Filtra documentos por padrão regex no campo de data   |
| `create_dataframe`     | Converte lista de documentos em `pd.DataFrame`        |
| `format_date`          | Converte datas `dd/mm/YYYY` → `YYYY-mm-dd` (in-place)|
| `save_csv`             | Exporta DataFrame para CSV sem índice                 |

### `save_data_mysql.py`

| Função                 | Descrição                                              |
|------------------------|--------------------------------------------------------|
| `connect_mysql`        | Conecta ao MySQL com validação de credenciais         |
| `create_cursor`        | Cria cursor a partir da conexão                       |
| `create_database`      | `CREATE DATABASE IF NOT EXISTS` (idempotente)         |
| `create_product_table` | Cria tabela com schema completo (idempotente)         |
| `show_databases`       | Lista bancos disponíveis no servidor                  |
| `show_tables`          | Lista tabelas do banco especificado                   |
| `read_csv`             | Lê CSV com validação de existência do arquivo         |
| `add_product_data`     | Inserção em lote com `executemany`, commit e rollback |

---

## 🛡️ Tratamento de Erros

| Situação                       | Comportamento                                              |
|--------------------------------|------------------------------------------------------------|
| `MONGO_URI` ausente            | `ValueError` com mensagem orientativa antes de conectar   |
| MongoDB inacessível            | `ConnectionFailure` com encerramento seguro do cliente     |
| API retorna HTTP ≥ 400         | `HTTPError` com o código de status                        |
| API retorna formato inesperado | `ValueError` descrevendo o tipo recebido                  |
| Inserção parcial no MongoDB    | Log de aviso com contagem — não aborta o processo         |
| Credenciais MySQL ausentes     | `ValueError` via `assert` antes de qualquer conexão       |
| Erro durante carga no MySQL    | `rollback` automático e log do erro                       |
| CSV não encontrado             | `FileNotFoundError` com o caminho informado               |

---

## 📓 Notebooks

Os notebooks em `notebooks/` espelham cada script `.py` e registram o raciocínio exploratório de cada etapa. São úteis para entender o pipeline passo a passo antes de rodar os scripts em produção.

> Os notebooks foram desenvolvidos com **Python 3.12.3** usando o kernel `venv`.

---

## 📦 `requirements.txt`

```
pymongo>=4.0
requests>=2.28
pandas>=1.5
mysql-connector-python>=8.0
python-dotenv>=1.0
```

---

## 🤝 Contribuindo

1. Faça um fork do projeto
2. Crie sua branch: `git checkout -b feature/minha-feature`
3. Commit: `git commit -m 'feat: descrição da mudança'`
4. Push: `git push origin feature/minha-feature`
5. Abra um Pull Request
