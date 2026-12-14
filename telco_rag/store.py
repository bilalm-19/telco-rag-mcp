"""The one place that opens the Chroma collection, so ingest and search match."""
import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from telco_rag import config


def open_collection(data_dir=None):
    """Open (or create) the Chroma collection with our model and cosine distance."""
    client = chromadb.PersistentClient(path=str(data_dir or config.DATA_DIR))
    return client.get_or_create_collection(
        config.COLLECTION,
        embedding_function=ONNXMiniLM_L6_V2(),
        configuration={"hnsw": {"space": "cosine"}},
    )
