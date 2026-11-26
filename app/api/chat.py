import logging

from fastapi import APIRouter, HTTPException

from app.repositories import documents, sessions
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import chat

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1", tags=["chat"])


# plain `def`: runs in a thread pool, so embedding doesn't block the event loop
@router.post("/chat", response_model=ChatResponse)
def create_chat(body: ChatRequest):
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    if body.document_id and documents.get(body.document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if body.session_id:
        if sessions.get(body.session_id) is None:
            raise HTTPException(status_code=404, detail="Session not found.")
        session_id = body.session_id
    else:
        session_id = sessions.create().id

    result = chat.answer_question(question, body.top_k, body.document_id)
    sessions.add_message(
        session_id, question, result["answer"], result["confidence"], result["citations"]
    )
    result["session_id"] = session_id
    logger.info(
        "Chat '%s': %s citations, confidence %.2f",
        question[:60], len(result["citations"]), result["confidence"],
    )
    return result