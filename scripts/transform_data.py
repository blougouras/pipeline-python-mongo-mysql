"""
Transformação e exportação de dados do MongoDB Atlas para arquivos CSV.

Fluxo:
    1. Conecta ao MongoDB Atlas (reutilizando funções de ``extract_and_save_data.py``).
    2. Renomeia campos geográficos (``lat`` → ``Latitude``, ``lon`` → ``Longitude``).
    3. Filtra documentos por categoria e por intervalo de datas via regex.
    4. Converte cada resultado em um DataFrame pandas.
    5. Formata a coluna de data e exporta os CSVs para a pasta ``data/``.

Dependências:
    pymongo>=4.0
    pandas>=1.5
    python-dotenv>=1.0

Variáveis de ambiente (mesmo ``.env`` de ``extract_and_save_data.py``):
    MONGO_URI   URI de conexão do MongoDB Atlas
    MONGO_DB    Nome do banco de dados       (padrão: db_produtos_desafio)
    MONGO_COL   Nome da collection           (padrão: produtos)
"""

import os

import pandas as pd
from dotenv import load_dotenv

from extract_and_save_data import connect_mongo, get_database, get_collection

# ---------------------------------------------------------------------------
# Configurações
# ---------------------------------------------------------------------------

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME   = os.getenv("MONGO_DB",  "db_produtos_desafio")
COL_NAME  = os.getenv("MONGO_COL", "produtos")


# ---------------------------------------------------------------------------
# Funções
# ---------------------------------------------------------------------------

def visualize_collection(col) -> None:
    """
    Imprime todos os documentos da collection no stdout.

    Útil para inspeção rápida durante o desenvolvimento.
    Em collections grandes, prefira usar ``find()`` com ``limit()``.

    Args:
        col (pymongo.collection.Collection): Collection a ser exibida.
    """
    for doc in col.find():
        print(doc)


def rename_column(col, old_name: str, new_name: str) -> None:
    """
    Renomeia um campo em todos os documentos da collection.

    Usa o operador ``$rename`` do MongoDB, que opera no servidor
    e não carrega os documentos na memória do cliente.

    Args:
        col      (pymongo.collection.Collection): Collection alvo.
        old_name (str): Nome atual do campo.
        new_name (str): Novo nome do campo.

    Example:
        >>> rename_column(col, "lat", "Latitude")
        >>> rename_column(col, "lon", "Longitude")
    """
    col.update_many({}, {"$rename": {old_name: new_name}})


def select_category(col, category: str) -> list[dict]:
    """
    Retorna todos os documentos de uma determinada categoria de produto.

    A busca é feita no campo ``Categoria do Produto`` por igualdade exata
    (case-sensitive).

    Args:
        col      (pymongo.collection.Collection): Collection a consultar.
        category (str): Valor exato da categoria (ex: ``"livros"``).

    Returns:
        list[dict]: Lista de documentos que pertencem à categoria informada.
                    Retorna lista vazia se nenhum documento for encontrado.
    """
    query = {"Categoria do Produto": category}
    return list(col.find(query))


def make_regex(col, regex: str) -> list[dict]:
    """
    Filtra documentos cujo campo ``Data da Compra`` corresponde à regex.

    Utiliza o operador ``$regex`` do MongoDB para buscas por padrão
    de texto no campo de data (armazenado como string no formato ``dd/mm/YYYY``).

    Args:
        col   (pymongo.collection.Collection): Collection a consultar.
        regex (str): Expressão regular compatível com PCRE.
                     Exemplo: ``"/202[1-9]"`` filtra compras de 2021 a 2029.

    Returns:
        list[dict]: Lista de documentos cujo campo de data corresponde ao padrão.
                    Retorna lista vazia se nenhum documento for encontrado.
    """
    query = {"Data da Compra": {"$regex": regex}}
    return list(col.find(query))


def create_dataframe(data: list[dict]) -> pd.DataFrame:
    """
    Converte uma lista de documentos MongoDB em um DataFrame pandas.

    A coluna ``_id`` (ObjectId do MongoDB) é mantida por padrão.
    Remova-a manualmente se não for necessária na exportação.

    Args:
        data (list[dict]): Lista de documentos retornada por uma query MongoDB.

    Returns:
        pd.DataFrame: DataFrame com uma linha por documento e uma coluna por campo.
    """
    return pd.DataFrame(data)


def format_date(df: pd.DataFrame) -> None:
    """
    Converte a coluna ``Data da Compra`` de ``dd/mm/YYYY`` para ``YYYY-mm-dd``.

    A conversão é feita em duas etapas:
        1. Parse com ``pd.to_datetime`` usando o formato de entrada.
        2. Reformatação como string no padrão ISO 8601 (``YYYY-mm-dd``).

    A operação altera o DataFrame **in-place**.

    Args:
        df (pd.DataFrame): DataFrame contendo a coluna ``Data da Compra``.

    Raises:
        ValueError: Se algum valor não corresponder ao formato ``%d/%m/%Y``.
    """
    df["Data da Compra"] = (
        pd.to_datetime(df["Data da Compra"], format="%d/%m/%Y")
        .dt.strftime("%Y-%m-%d")
    )


def save_csv(df: pd.DataFrame, path: str) -> None:
    """
    Exporta o DataFrame para um arquivo CSV sem o índice do pandas.

    O diretório de destino deve existir previamente.

    Args:
        df   (pd.DataFrame): DataFrame a ser exportado.
        path (str): Caminho completo do arquivo de saída
                    (ex: ``"data/tabela_livros_script.csv"``).
    """
    df.to_csv(path, index=False)
    print(f"[OK] Arquivo salvo em: {path}")


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Orquestra o pipeline de transformação e exportação.

    Etapas:
        1. Conectar ao MongoDB e obter a collection.
        2. Renomear campos geográficos (``lat``/``lon``).
        3. Exportar livros → ``data/tabela_livros_script.csv``.
        4. Exportar produtos de 2021-2029 → ``data/tabela_produtos_script.csv``.
        5. Fechar a conexão.
    """
    client = connect_mongo(MONGO_URI)

    try:
        db  = get_database(client, DB_NAME)
        col = get_collection(db, COL_NAME)

        # Padroniza nomes dos campos geográficos
        rename_column(col, "lat", "Latitude")
        rename_column(col, "lon", "Longitude")

        # Exporta livros
        lista_livros = select_category(col, "livros")
        df_livros    = create_dataframe(lista_livros)
        format_date(df_livros)
        save_csv(df_livros, "data/tabela_livros_script.csv")

        # Exporta produtos comprados entre 2021 e 2029
        lista_produtos = make_regex(col, "/202[1-9]")
        df_produtos    = create_dataframe(lista_produtos)
        format_date(df_produtos)
        save_csv(df_produtos, "data/tabela_produtos_script.csv")

    finally:
        client.close()
        print("[OK] Conexão encerrada.")


if __name__ == "__main__":
    main()