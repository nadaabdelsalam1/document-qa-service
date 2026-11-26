import logging

from fastapi import APIRouter, HTTPException

from app.repositories import documents
from app.schemas.search import SearchRequest, SearchResponse
from app.services import retrieval

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1", tags=["search"])


# plain `def`: runs in a thread pool, so embedding doesn't block the event loop
@router.post("/search", response_model=SearchResponse)
def search(body: SearchRequest):
    query = body.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    if body.document_id and documents.get(body.document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    results = retrieval.search_chunks(query, body.top_k, body.document_id)
    logger.info("Search '%s' returned %s results", query[:60], len(results))
    return {"query": query, "results": results}