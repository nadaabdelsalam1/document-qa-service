import hashlib
import logging
import time

from sqlalchemy.exc import IntegrityError

from app.clients.embedding import embed_passages
from app.repositories import documents, vector_store
from app.services.chunking import chunk_pages
from app.services.extraction import ExtractionError, extract_pages

logger = logging.getLogger(__name__)


def ingest_document(name, data):
    """Returns (document, created). created is False if this exact content was already ingested."""
    started = time.time()
    sha256 = hashlib.sha256(data).hexdigest()

    doc = documents.get_by_hash(sha256)
    if doc and doc.status == "ready":
        return doc, False

    if doc is None:
        try:
            doc = documents.create(name, sha256)
        except IntegrityError:
            # another request created the same document at the same moment
            return documents.get_by_hash(sha256), False

    try:
        pages = extract_pages(data, name)
        chunks = chunk_pages(pages)
        if not chunks:
            raise ExtractionError("no text could be chunked")
        vectors = embed_passages([c["text"] for c in chunks])
        vector_store.upsert_chunks(doc.id, name, chunks, vectors)
        documents.mark_ready(doc.id, len(pages), len(chunks))
    except Exception:
        documents.mark_failed(doc.id)
        raise

    logger.info(
        "Ingested %s (%s): %s pages, %s chunks in %.2fs",
        name, doc.id, len(pages), len(chunks), time.time() - started,
    )
    return documents.get(doc.id), True