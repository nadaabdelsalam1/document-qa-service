import os

from fastapi import APIRouter, File, HTTPException, Response, UploadFile

from app.core.config import MAX_UPLOAD_SIZE
from app.repositories import documents
from app.schemas.documents import DocumentIngestResponse, DocumentOut
from app.services.extraction import ExtractionError
from app.services.ingestion import ingest_document

router = APIRouter(prefix="/v1/documents", tags=["documents"])


# plain `def`: FastAPI runs it in a thread pool, so the CPU-heavy work doesn't block other requests
@router.post("", response_model=DocumentIngestResponse)
def create_document(response: Response, file: UploadFile = File(...)):
    name = os.path.basename(file.filename or "")
    if not name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    data = file.file.read()
    if len(data) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"{name} is larger than {MAX_UPLOAD_SIZE // (1024 * 1024)} MB.",
        )

    try:
        doc, created = ingest_document(name, data)
    except ExtractionError as e:
        raise HTTPException(status_code=400, detail=f"{name}: {e}")

    response.status_code = 201 if created else 200
    return {"document": DocumentOut.model_validate(doc), "created": created}


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: str):
    doc = documents.get(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentOut.model_validate(doc)