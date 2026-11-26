from pydantic import BaseModel, Field

from app.core.config import DEFAULT_TOP_K


class SearchRequest(BaseModel):
    query: str
    top_k: int = Field(DEFAULT_TOP_K, ge=1, le=20)
    document_id: str | None = None   # limit the search to one document


class SearchHit(BaseModel):
    document_id: str
    document: str
    page: int
    chunk_index: int
    score: float                      # cosine similarity, higher is closer
    content: str


class SearchResponse(BaseModel):
    query: str
    results: list[SearchHit]