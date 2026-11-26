import hashlib
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.repositories import vector_store as store
from app.services.chunking import chunk_pages
from app.core.config import DATA_DIR, DEFAULT_TOP_K, MAX_UPLOAD_SIZE
from app.clients.embedding import embed_passages, embed_query, load_model, vector_size
from app.services.extraction import ExtractionError, extract_pages
from app.core.database import Base, engine
from app.repositories import models  # noqa: F401  (importing registers the tables)

from app.api.health import router as health_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app):
    logger.info("Loading embedding model...")
    load_model()
    store.connect_and_prepare(vector_size())
    Base.metadata.create_all(engine)
    logger.info("Startup complete")
    yield

app = FastAPI(title="PDF Ingestor & Semantic Search API", lifespan=lifespan)
app.include_router(health_router)

class SearchRequest(BaseModel):
    query: str

# Starlette's class, so framework 404s and 405s also come back as {"error": ...}
@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        status_code=400,
        content={"error": "Request body must be JSON with a 'query' field."},
    )

@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    # full traceback goes to the logs, the client only gets a generic message
    logger.exception("Unexpected error: %s", exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error."})

def _check_pdf_name_and_size(name, data):
    if not name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")
    if len(data) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"{name} is larger than {MAX_UPLOAD_SIZE // (1024 * 1024)} MB.",
        )

def _ingest_document(name, data):
    started = time.time()
    doc_hash = hashlib.sha256(data).hexdigest()
    pages = extract_pages(data, name)
    chunks = chunk_pages(pages)
    if not chunks:
        raise ExtractionError("no text could be chunked")
    vectors = embed_passages([c["text"] for c in chunks])
    store.upsert_chunks(name, doc_hash, chunks, vectors)
    logger.info(
        "Ingested %s: %s pages, %s chunks in %.2fs",
        name, len(pages), len(chunks), time.time() - started,
    )

@app.post("/ingest/")
async def ingest(request: Request):
    form = await request.form()
    items = form.getlist("input")

    if not items:
        raise HTTPException(status_code=400, detail="No input provided.")

    # phase 1: collect and validate everything before doing any heavy work
    documents = []  # (name, bytes)
    for item in items:
        if hasattr(item, "filename"):
            name = os.path.basename(item.filename or "")
            data = await item.read()
            _check_pdf_name_and_size(name, data)
            documents.append((name, data))
        elif isinstance(item, str):
            if not item.strip():
                raise HTTPException(status_code=400, detail="Input path is empty.")
            # only allow paths inside DATA_DIR
            base = Path(DATA_DIR).resolve()
            path = Path(item).resolve()
            if path != base and base not in path.parents:
                raise HTTPException(status_code=400, detail=f"Directory must be inside {DATA_DIR}.")
            if not path.is_dir():
                raise HTTPException(status_code=400, detail=f"Directory not found: {item}")
            pdfs = sorted(path.rglob("*.pdf"))
            if not pdfs:
                raise HTTPException(status_code=400, detail=f"No PDF files found in {item}.")
            for pdf in pdfs:
                data = pdf.read_bytes()
                _check_pdf_name_and_size(pdf.name, data)
                documents.append((pdf.name, data))
        else:
            raise HTTPException(
                status_code=400,
                detail="Input must be an uploaded file or a directory path.",
            )

    # phase 2: process one by one; stop at the first bad file.
    # Re-uploading is safe because chunk ids are deterministic.
    for name, data in documents:
        try:
            await run_in_threadpool(_ingest_document, name, data)
        except ExtractionError as e:
            raise HTTPException(status_code=400, detail=f"{name}: {e}")

    return {
        "message": f"Successfully ingested {len(documents)} PDF documents.",
        "files": [name for name, _ in documents],
    }

@app.post("/search/")
async def search(body: SearchRequest):
    query = body.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    def _run():
        return store.search(embed_query(query), DEFAULT_TOP_K)

    results = await run_in_threadpool(_run)
    logger.info("Search '%s' returned %s results", query[:60], len(results))
    return {"results": results}