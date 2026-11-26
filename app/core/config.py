import os

QDRANT_HOST = os.getenv("QDRANT_HOST","qdrant")
QDRANT_PORT = int(os.getenv("QDRANT_PORT","6333"))
COLLECTION_NAME = os.getenv("COLLECTION_NAME","documents")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL","BAAI/bge-small-en-v1.5")
MODEL_CACHE_DIR = os.getenv("MODEL_CACHE_DIR", "/models")
CHUNK_SIZE_CHARS = int(os.getenv("CHUNK_SIZE_CHARS", "500"))
CHUNK_OVERLAP_CHARS = int(os.getenv("CHUNK_OVERLAP_CHARS", "50"))
DEFAULT_TOP_K = int(os.getenv("DEFAULT_TOP_K","5"))
MAX_UPLOAD_SIZE = int(os.getenv("MAX_UPLOAD_SIZE",str(10*1024*1024)))
DATA_DIR = os.getenv("DATA_DIR", "/data")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://docqa:docqa@localhost:5432/docqa")