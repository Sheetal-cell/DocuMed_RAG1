import threading
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_embedding_model = None
_model_lock = threading.Lock()


def _get_model():
    global _embedding_model
    if _embedding_model is None:
        with _model_lock:
            if _embedding_model is None:
                print(f"Loading embedding model: {MODEL_NAME}", flush=True)
                _embedding_model = SentenceTransformer(MODEL_NAME, device="cpu")
                print("Embedding model loaded.", flush=True)
    return _embedding_model


def embed_texts(texts):
    if not texts:
        return []
    embeddings = _get_model().encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return embeddings.tolist()


def embed_query(query):
    embedding = _get_model().encode(
        query,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return embedding.tolist()
