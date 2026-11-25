import threading
from fastembed import TextEmbedding
from app.core.config import EMBEDDING_MODEL, MODEL_CACHE_DIR

_model = None
_lock = threading.Lock()

def load_model():
    global _model
    _model = TextEmbedding(model_name=EMBEDDING_MODEL, cache_dir=MODEL_CACHE_DIR)

def embed_passages(texts):
    with _lock:
        return [v.tolist() for v in _model.embed(texts)]

def embed_query(text):
    with _lock:
        return next(iter(_model.query_embed(text))).tolist()

def vector_size():
    return len(embed_passages(["size probe"])[0])