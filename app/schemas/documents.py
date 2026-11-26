from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # lets it read database objects

    id: str
    filename: str
    status: str            # processing | ready | failed
    page_count: int
    chunk_count: int
    created_at: datetime


class DocumentIngestResponse(BaseModel):
    document: DocumentOut
    created: bool          # False when identical content was already ingested