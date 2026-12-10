import threading

from fastembed import TextEmbedding

# ONNX implementation of the same 384-dimensional MiniLM embedding model.
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_embedding_model = None
_model_lock = threading.Lock()


def _get_model():
    global _embedding_model
    if _embedding_model is None:
        with _model_lock:
            if _embedding_model is None:
                print(f"Loading ONNX embedding model: {MODEL_NAME}", flush=True)
                _embedding_model = TextEmbedding(
                    model_name=MODEL_NAME,
                    threads=1,
                )
                next(_embedding_model.embed(["DocuMed model initialization"]))
                print("Embedding model loaded successfully.", flush=True)
    return _embedding_model


def embed_texts(texts, batch_size=4):
    if not texts:
        return []

    model = _get_model()
    embeddings = []

    # Feed ONNX Runtime only a few texts at a time to limit peak memory.
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        for vector in model.embed(batch, batch_size=batch_size):
            embeddings.append(vector.tolist())

    return embeddings


def embed_query(query):
    model = _get_model()
    return next(model.embed([query])).tolist()
