from app.clients.embedding import embed_query
from app.repositories import vector_store


def search_chunks(query, top_k, document_id=None):
    # shared by /v1/search now, and by /v1/chat later
    return vector_store.search(embed_query(query), top_k, document_id)