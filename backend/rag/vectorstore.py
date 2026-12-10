import os
import uuid

import chromadb
from chromadb.config import Settings


# Keep the existing local database path by default. On Render, set
# CHROMA_PATH=data/chroma_render_v2 to use a clean database directory.
CHROMA_PATH = os.getenv("CHROMA_PATH", "data/chroma")

client = chromadb.PersistentClient(
    path=CHROMA_PATH,
    settings=Settings(anonymized_telemetry=False),
)

collection = client.get_or_create_collection(
    name="documed_documents"
)


def add_documents(chunks, embeddings, document_id_prefix=None):
    if not chunks:
        return 0

    prefix = document_id_prefix or uuid.uuid4().hex
    ids = [
        f"{prefix}_{chunk['page']}_{i}"
        for i, chunk in enumerate(chunks)
    ]

    documents = [chunk["text"] for chunk in chunks]
    metadatas = [
        {
            "source": chunk["source"],
            "page": chunk["page"],
        }
        for chunk in chunks
    ]

    collection.add(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    return len(chunks)


def search(query_embedding, top_k=5):
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
    )
    return results
