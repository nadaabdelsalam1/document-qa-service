"""Integration tests: run against the stack started with `docker compose up --build -d`."""
import pathlib

import requests

BASE = "http://localhost:8000"
DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
PDF = "attention.pdf"


def upload(name=PDF):
    with open(DATA / name, "rb") as f:
        # a 15-page paper takes a few seconds to embed on first upload
        return requests.post(
            f"{BASE}/v1/documents",
            files={"file": (name, f, "application/pdf")},
            timeout=180,
        )


def test_health():
    r = requests.get(f"{BASE}/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_ready_reports_dependencies():
    r = requests.get(f"{BASE}/ready")
    assert r.status_code == 200
    assert r.json()["checks"] == {"qdrant": "ok", "postgres": "ok"}


def test_ingest_then_get_document():
    r = upload()
    assert r.status_code in (200, 201)
    doc = r.json()["document"]
    assert doc["status"] == "ready"
    assert doc["page_count"] > 1 and doc["chunk_count"] > 1

    got = requests.get(f"{BASE}/v1/documents/{doc['id']}")
    assert got.status_code == 200
    assert got.json()["id"] == doc["id"]


def test_reupload_returns_same_document():
    first = upload().json()["document"]["id"]
    second = upload()
    assert second.status_code == 200
    assert second.json()["created"] is False
    assert second.json()["document"]["id"] == first


def test_rejects_non_pdf():
    r = requests.post(f"{BASE}/v1/documents", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400
    assert "error" in r.json()


def test_unknown_document_is_404():
    assert requests.get(f"{BASE}/v1/documents/does-not-exist").status_code == 404


def test_search_returns_chunks_with_metadata():
    doc_id = upload().json()["document"]["id"]
    r = requests.post(
        f"{BASE}/v1/search",
        json={"query": "How does the model encode the position of words?", "top_k": 3, "document_id": doc_id},
    )
    assert r.status_code == 200
    results = r.json()["results"]
    assert 0 < len(results) <= 3
    for key in ("document_id", "document", "page", "chunk_index", "score", "content"):
        assert key in results[0]
    assert all(hit["document"] == PDF for hit in results)


def test_search_empty_query_is_400():
    r = requests.post(f"{BASE}/v1/search", json={"query": "   "})
    assert r.status_code == 400


def test_chat_returns_answer_with_citations():
    doc_id = upload().json()["document"]["id"]
    r = requests.post(
        f"{BASE}/v1/chat",
        json={"question": "How long did the base model take to train?", "document_id": doc_id},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] and body["citations"]
    assert all(c["document"] == PDF for c in body["citations"])
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["missing_info"] == []
    assert body["session_id"]


def test_chat_unknown_session_is_404():
    r = requests.post(f"{BASE}/v1/chat", json={"question": "x", "session_id": "nope"})
    assert r.status_code == 404