from app.core.database import SessionLocal
from app.repositories.models import ChatMessage, ChatSession


def create():
    with SessionLocal() as db:
        session = ChatSession()
        db.add(session)
        db.commit()
        return session


def get(session_id):
    with SessionLocal() as db:
        return db.get(ChatSession, session_id)


def add_message(session_id, question, answer, confidence, citations):
    with SessionLocal() as db:
        db.add(ChatMessage(
            session_id=session_id,
            question=question,
            answer=answer,
            confidence=confidence,
            citations=citations,
        ))
        db.commit()