from sqlalchemy import select

from app.core.database import SessionLocal
from app.repositories.models import Document


def get(document_id):
    with SessionLocal() as session:
        return session.get(Document, document_id)


def get_by_hash(sha256):
    with SessionLocal() as session:
        return session.scalar(select(Document).where(Document.sha256 == sha256))


def create(filename, sha256):
    with SessionLocal() as session:
        doc = Document(filename=filename, sha256=sha256)
        session.add(doc)
        session.commit()
        return doc


def mark_ready(document_id, page_count, chunk_count):
    with SessionLocal() as session:
        doc = session.get(Document, document_id)
        doc.status = "ready"
        doc.page_count = page_count
        doc.chunk_count = chunk_count
        session.commit()


def mark_failed(document_id):
    with SessionLocal() as session:
        doc = session.get(Document, document_id)
        doc.status = "failed"
        session.commit()