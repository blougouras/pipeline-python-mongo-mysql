"""
=================
Pipeline de ingestão de dados: API REST → MongoDB Atlas.

Fluxo:
    1. Conecta ao cluster MongoDB Atlas via URI configurada em variável de ambiente.
    2. Seleciona (ou cria) o banco de dados e a collection de destino.
    3. Faz uma requisição GET à API de produtos.
    4. Insere os registros retornados na collection.

Dependências:
    pymongo>=4.0
    requests>=2.28
    python-dotenv>=1.0

Variáveis de ambiente obrigatórias:
    MONGO_URI   URI de conexão do MongoDB Atlas
                Exemplo: mongodb+srv://<user>:<password>@<cluster>.mongodb.net/
"""

import os
import sys

import requests
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, BulkWriteError
from pymongo.server_api import ServerApi
from dotenv import load_dotenv



# ---------------------------------------------------------------------------
# Configurações (lidas do ambiente — nunca hardcode credenciais no código)
# ---------------------------------------------------------------------------

load_dotenv()  # carrega o .env antes de qualquer os.getenv()

MONGO_URI   = os.getenv("MONGO_URI")
DB_NAME     = os.getenv("MONGO_DB",  "db_produtos_desafio")
COL_NAME    = os.getenv("MONGO_COL", "produtos")
API_URL     = os.getenv("API_URL",   "https://labdados.com/produtos")


# ---------------------------------------------------------------------------
# Funções
# ---------------------------------------------------------------------------

def connect_mongo(uri: str | None) -> MongoClient:
    """
    Cria e valida uma conexão com o MongoDB Atlas.

    Usa a Stable API v1 para garantir compatibilidade com versões futuras
    do servidor. Lança uma exceção se o ping inicial falhar.

    Args:
        uri (str): URI de conexão no formato
                   ``mongodb+srv://<user>:<password>@<host>/``.

    Returns:
        MongoClient: Cliente conectado e validado.

    Raises:
        ConnectionFailure: Se o servidor não responder ao ping.
        ValueError: Se ``uri`` for None ou vazio.
    """
    if not uri:
        raise ValueError(
            "MONGO_URI não definida. "
            "Exporte a variável de ambiente antes de executar o script."
        )

    client = MongoClient(uri, server_api=ServerApi("1"))

    try:
        client.admin.command("ping")
        print("[OK] Conexão com o MongoDB Atlas estabelecida.")
    except ConnectionFailure as exc:
        client.close()
        raise ConnectionFailure(f"Falha ao conectar ao MongoDB: {exc}") from exc

    return client


def get_database(client: MongoClient, db_name: str):
    """
    Retorna o objeto de banco de dados.

    O MongoDB cria o banco automaticamente no primeiro documento inserido,
    portanto esta chamada não gera tráfego de rede.

    Args:
        client (MongoClient): Cliente ativo.
        db_name (str): Nome do banco de dados.

    Returns:
        pymongo.database.Database: Referência ao banco de dados.
    """
    return client[db_name]


def get_collection(db, col_name: str):
    """
    Retorna o objeto de collection.

    Assim como o banco de dados, a collection é criada automaticamente
    na primeira inserção.

    Args:
        db (pymongo.database.Database): Banco de dados de destino.
        col_name (str): Nome da collection.

    Returns:
        pymongo.collection.Collection: Referência à collection.
    """
    return db[col_name]


def extract_api_data(url: str) -> list[dict]:
    """
    Faz uma requisição GET à URL informada e retorna o corpo como lista.

    Args:
        url (str): Endpoint da API que retorna um array JSON.

    Returns:
        list[dict]: Lista de registros retornados pela API.

    Raises:
        requests.HTTPError: Se a API retornar status HTTP ≥ 400.
        requests.ConnectionError: Se não for possível alcançar o servidor.
        ValueError: Se o corpo da resposta não for uma lista JSON.
    """
    response = requests.get(url, timeout=30)
    response.raise_for_status()

    data = response.json()

    if not isinstance(data, list):
        raise ValueError(
            f"A API deveria retornar uma lista, mas retornou {type(data).__name__}."
        )

    print(f"[OK] {len(data)} registro(s) extraído(s) da API.")
    return data


def insert_data(col, data: list[dict]) -> int:
    """
    Insere múltiplos documentos na collection e retorna a contagem.

    Args:
        col (pymongo.collection.Collection): Collection de destino.
        data (list[dict]): Lista de documentos a inserir.

    Returns:
        int: Número de documentos efetivamente inseridos.

    Raises:
        BulkWriteError: Se houver erro parcial durante a inserção em lote.
        ValueError: Se ``data`` estiver vazio.
    """
    if not data:
        raise ValueError("A lista de dados está vazia — nada a inserir.")

    try:
        result = col.insert_many(data, ordered=False)
        n_inserted = len(result.inserted_ids)
        print(f"[OK] {n_inserted} documento(s) inserido(s) na collection '{col.name}'.")

        return n_inserted
    
    except BulkWriteError as exc:
        n_inserted = exc.details.get("nInserted", 0)
        print(f"[AVISO] Inserção parcial: {n_inserted} documento(s) inserido(s). "
              f"Detalhes: {exc.details}")
        
        return n_inserted


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Orquestra o pipeline completo de ingestão.

    Etapas:
        1. Conectar ao MongoDB Atlas.
        2. Obter referências ao banco e à collection.
        3. Extrair dados da API.
        4. Inserir dados no MongoDB.
        5. Fechar a conexão.
    """
    client = connect_mongo(MONGO_URI)

    try:
        db  = get_database(client, DB_NAME)
        col = get_collection(db, COL_NAME)

        data      = extract_api_data(API_URL)
        n_docs    = insert_data(col, data)

        print(f"\nResumo — documentos inseridos: {n_docs}")
    finally:
        client.close()
        print("[OK] Conexão encerrada.")


if __name__ == "__main__":
    main()