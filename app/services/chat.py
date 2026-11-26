import re

from app.clients.llm import Passage, get_llm_client
from app.core.config import ANSWER_MIN_SCORE
from app.services import retrieval

_llm = get_llm_client()

NO_ANSWER = "I couldn't find the answer to this in the indexed documents."


def _confidence(top_score):
    # bge-small scores are compressed: unrelated text sits near 0.5, good matches at 0.65 to 0.75
    return round(max(0.0, min(1.0, (top_score - 0.5) / 0.25)), 2)


def answer_question(question, top_k, document_id=None):
    hits = retrieval.search_chunks(question, top_k, document_id)
    relevant = [h for h in hits if h["score"] >= ANSWER_MIN_SCORE]

    if not relevant:
        return {
            "answer": NO_ANSWER,
            "citations": [],
            "confidence": 0.0,
            "missing_info": ["No passage in the indexed documents is relevant to this question."],
        }

    passages = [Passage(ref=i, text=h["content"]) for i, h in enumerate(relevant, start=1)]
    answer = _llm.answer(question, passages)
    # keep only the passages the answer actually cites; if it cites none, keep them all
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)} or {p.ref for p in passages}
    citations = [
        {
            "ref": i,
            "document_id": h["document_id"],
            "document": h["document"],
            "page": h["page"],
            "chunk_index": h["chunk_index"],
            "score": h["score"],
            "quote": " ".join(h["content"].split())[:200],
        }
        for i, h in enumerate(relevant, start=1)
        if i in cited
    ]
    return {
        "answer": answer,
        "citations": citations,
        "confidence": _confidence(relevant[0]["score"]),
        "missing_info": [],
    }