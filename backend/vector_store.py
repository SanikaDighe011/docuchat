import os
import threading

import chromadb

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHROMA_PATH = os.path.join(BASE_DIR, "chroma_data")

_client = None
_embedder = None
_lock = threading.Lock()


def get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_PATH)
    return _client


def get_embedder():
    """Load the embedding model once, the first time it is needed."""
    global _embedder
    with _lock:
        if _embedder is None:
            from sentence_transformers import SentenceTransformer
            _embedder = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedder


def user_collection(user_id: int):
    """Each user has their own private collection."""
    return get_client().get_or_create_collection(
        name=f"user_{user_id}",
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(user_id, document_id, chunks, metas, embeddings):
    collection = user_collection(user_id)
    ids = [f"doc{document_id}_c{i}" for i in range(len(chunks))]
    batch = 500
    for start in range(0, len(chunks), batch):
        end = start + batch
        collection.add(
            ids=ids[start:end],
            documents=chunks[start:end],
            metadatas=metas[start:end],
            embeddings=embeddings[start:end],
        )


def delete_document_chunks(user_id, document_id):
    user_collection(user_id).delete(where={"document_id": document_id})