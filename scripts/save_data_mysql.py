"""
Criação de banco de dados, tabela e carga de dados CSV no MySQL.

Fluxo:
    1. Conecta ao servidor MySQL via credenciais definidas no ``.env``.
    2. Cria o banco de dados e a tabela de produtos (se não existirem).
    3. Lê o CSV de livros gerado pelo pipeline anterior.
    4. Insere os registros na tabela via ``executemany``.
    5. Fecha cursor e conexão.

Dependências:
    mysql-connector-python>=8.0
    pandas>=1.5
    python-dotenv>=1.0

Variáveis de ambiente obrigatórias (.env):
    DB_HOST        Endereço do servidor MySQL  (ex: localhost)
    DB_USERNAME    Usuário do banco            (ex: root)
    DB_PASSWORD    Senha do usuário
"""

import os

import pandas as pd
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configurações
# ---------------------------------------------------------------------------

load_dotenv()

DB_HOST     = os.getenv("DB_HOST")
DB_USERNAME = os.getenv("DB_USERNAME")
DB_PASSWORD = os.getenv("DB_PASSWORD")

DB_NAME     = "db_produtos_teste"
TB_NAME     = "tb_livros"
CSV_PATH    = "data/tabela_livros_script.csv"


# ---------------------------------------------------------------------------
# Funções
# ---------------------------------------------------------------------------

def connect_mysql(host_name: str, username: str, pw: str):
    """
    Cria e retorna uma conexão com o servidor MySQL.

    Args:
        host_name (str): Endereço do servidor (ex: ``"localhost"``).
        username  (str): Nome do usuário MySQL.
        pw        (str): Senha do usuário.

    Returns:
        mysql.connector.connection.MySQLConnection: Conexão ativa.

    Raises:
        mysql.connector.Error: Se as credenciais forem inválidas ou o
                               servidor estiver inacessível.
        ValueError: Se qualquer parâmetro for None ou vazio.
    """
    if not all([host_name, username, pw]):
        raise ValueError(
            "DB_HOST, DB_USERNAME e DB_PASSWORD devem estar definidos no .env."
        )

    try:
        cnx = mysql.connector.connect(
            host=host_name,
            user=username,
            password=pw
        )
        print("[OK] Conexão com o MySQL estabelecida.")
        return cnx
    except Error as exc:
        raise Error(f"Falha ao conectar ao MySQL: {exc}") from exc


def create_cursor(cnx):
    """
    Cria e retorna um cursor a partir da conexão ativa.

    Args:
        cnx (MySQLConnection): Conexão MySQL ativa.

    Returns:
        mysql.connector.cursor.MySQLCursor: Cursor para execução de comandos SQL.
    """
    return cnx.cursor()


def create_database(cursor, db_name: str) -> None:
    """
    Cria um banco de dados caso ele ainda não exista.

    Usa ``CREATE DATABASE IF NOT EXISTS`` para evitar erros em execuções
    repetidas do script.

    Args:
        cursor  (MySQLCursor): Cursor ativo.
        db_name (str): Nome do banco de dados a criar.
    """
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name};")
    print(f"[OK] Banco de dados '{db_name}' criado (ou já existia).")


def show_databases(cursor) -> None:
    """
    Lista e imprime todos os bancos de dados do servidor MySQL.

    Args:
        cursor (MySQLCursor): Cursor ativo.
    """
    cursor.execute("SHOW DATABASES;")
    print("\nBancos de dados disponíveis:")
    for db in cursor:
        print(f"  - {db[0]}")


def create_product_table(cursor, db_name: str, tb_name: str) -> None:
    """
    Cria a tabela de produtos dentro do banco de dados especificado.

    A tabela armazena informações de vendas de produtos, incluindo preço,
    frete, localização geográfica e dados de pagamento. A coluna ``id`` é
    definida como chave primária.

    Usa ``CREATE TABLE IF NOT EXISTS`` para idempotência.

    Schema:
        - id                VARCHAR(100)  PK
        - Produto           VARCHAR(100)
        - Categoria_Produto VARCHAR(100)
        - Preco             FLOAT(10,2)
        - Frete             FLOAT(10,2)
        - Data_Compra       DATE
        - Vendedor          VARCHAR(100)
        - Local_Compra      VARCHAR(100)
        - Avaliacao_Compra  INT
        - Tipo_Pagamento    VARCHAR(100)
        - Qntd_Parcelas     INT
        - Latitude          FLOAT(10,2)
        - Longitude         FLOAT(10,2)

    Args:
        cursor  (MySQLCursor): Cursor ativo.
        db_name (str): Banco de dados onde a tabela será criada.
        tb_name (str): Nome da tabela a criar.
    """
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {db_name}.{tb_name} (
            id                VARCHAR(100),
            Produto           VARCHAR(100),
            Categoria_Produto VARCHAR(100),
            Preco             FLOAT(10,2),
            Frete             FLOAT(10,2),
            Data_Compra       DATE,
            Vendedor          VARCHAR(100),
            Local_Compra      VARCHAR(100),
            Avaliacao_Compra  INT,
            Tipo_Pagamento    VARCHAR(100),
            Qntd_Parcelas     INT,
            Latitude          FLOAT(10,2),
            Longitude         FLOAT(10,2),
            PRIMARY KEY (id)
        );
    """)
    print(f"[OK] Tabela '{tb_name}' criada (ou já existia).")


def show_tables(cursor, db_name: str) -> None:
    """
    Lista e imprime todas as tabelas do banco de dados especificado.

    Args:
        cursor  (MySQLCursor): Cursor ativo.
        db_name (str): Nome do banco de dados a inspecionar.
    """
    cursor.execute(f"USE {db_name};")
    cursor.execute("SHOW TABLES;")
    print(f"\nTabelas em '{db_name}':")
    for tb in cursor:
        print(f"  - {tb[0]}")


def read_csv(path: str) -> pd.DataFrame:
    """
    Lê um arquivo CSV e retorna um DataFrame pandas.

    Args:
        path (str): Caminho para o arquivo CSV.

    Returns:
        pd.DataFrame: Dados do CSV com colunas inferidas automaticamente.

    Raises:
        FileNotFoundError: Se o arquivo não existir no caminho informado.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Arquivo não encontrado: '{path}'")

    df = pd.read_csv(path)
    print(f"[OK] CSV lido: {len(df)} registro(s) carregado(s) de '{path}'.")
    return df


def add_product_data(cnx, cursor, df: pd.DataFrame, db_name: str, tb_name: str) -> None:
    """
    Insere em lote os registros do DataFrame na tabela MySQL.

    Converte cada linha do DataFrame em uma tupla e usa ``executemany``
    para inserção eficiente. Realiza ``commit`` ao final.

    Args:
        cnx     (MySQLConnection): Conexão ativa (usada para o commit).
        cursor  (MySQLCursor): Cursor ativo.
        df      (pd.DataFrame): DataFrame com os dados a inserir.
                                As colunas devem estar na mesma ordem
                                que as colunas da tabela.
        db_name (str): Nome do banco de dados de destino.
        tb_name (str): Nome da tabela de destino.

    Raises:
        mysql.connector.Error: Se houver violação de chave primária ou
                               incompatibilidade de tipos.
    """
    records = [tuple(row) for _, row in df.iterrows()]
    sql = (
        f"INSERT INTO {db_name}.{tb_name} "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )

    cursor.executemany(sql, records)
    cnx.commit()
    print(f"[OK] {cursor.rowcount} registro(s) inserido(s) em '{db_name}.{tb_name}'.")


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Orquestra o pipeline de carga no MySQL.

    Etapas:
        1. Conectar ao MySQL.
        2. Criar banco de dados e tabela (idempotente).
        3. Ler o CSV de livros.
        4. Inserir os dados na tabela.
        5. Fechar cursor e conexão.
    """
    assert DB_HOST and DB_USERNAME and DB_PASSWORD, (
        "DB_HOST, DB_USERNAME e DB_PASSWORD devem estar definidos no .env."
    )

    cnx    = connect_mysql(DB_HOST, DB_USERNAME, DB_PASSWORD)
    cursor = create_cursor(cnx)

    try:
        create_database(cursor, DB_NAME)
        show_databases(cursor)

        create_product_table(cursor, DB_NAME, TB_NAME)
        show_tables(cursor, DB_NAME)

        df_livros = read_csv(CSV_PATH)
        add_product_data(cnx, cursor, df_livros, DB_NAME, TB_NAME)
    except Error as exc:
        print(f"[ERRO] Operação MySQL falhou: {exc}")
        cnx.rollback()
        print("[INFO] Rollback realizado.")
    finally:
        cursor.close()
        cnx.close()
        print("[OK] Conexão encerrada.")


if __name__ == "__main__":
    main()