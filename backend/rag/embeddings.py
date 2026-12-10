import threading

from fastembed import TextEmbedding

# Same 384-dimensional MiniLM embedding space as the previous
# sentence-transformers implementation, executed through ONNX Runtime
# to reduce the Python/PyTorch memory overhead on small Render instances.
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
                # Force model initialization/download now so failures are
                # reported at this stage rather than halfway through upload.
                next(_embedding_model.embed(["DocuMed model initialization"]))
                print("Embedding model loaded successfully.", flush=True)
    return _embedding_model


def embed_texts(texts, batch_size=16):
    if not texts:
        return []

    model = _get_model()
    embeddings = []

    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        batch_embeddings = model.embed(batch, batch_size=batch_size)
        embeddings.extend(vector.tolist() for vector in batch_embeddings)

    return embeddings


def embed_query(query):
    model = _get_model()
    return next(model.embed([query])).tolist()
