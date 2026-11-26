from pydantic import BaseModel, Field

from app.core.config import DEFAULT_TOP_K


class ChatRequest(BaseModel):
    question: str
    document_id: str | None = None   # limit the answer to one document
    top_k: int = Field(DEFAULT_TOP_K, ge=1, le=20)
    session_id: str | None = None


class Citation(BaseModel):
    ref: int            # matches the [n] in the answer
    document_id: str
    document: str
    page: int
    chunk_index: int
    score: float
    quote: str          # start of the cited passage


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    confidence: float          # 0 to 1, derived from the retrieval score
    missing_info: list[str]    # what couldn't be found, empty when answered
    session_id: str