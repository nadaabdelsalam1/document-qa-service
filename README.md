# Document Q&A Service

A small FastAPI service that ingests PDFs, indexes them in a vector store, and answers questions with
citations. Stack: FastAPI, Postgres (document and chat-session metadata), Qdrant (vector search),
fastembed (`BAAI/bge-small-en-v1.5`), Docker Compose. The language model sits behind an interface; the
default client is a mock that quotes the best matching passage, so everything runs offline.

## Run
Requires Docker with Compose. Port 8000 must be free.

```bash
docker compose up --build
```

The first build downloads the embedding model, so it takes a few minutes. After startup, wait about
15 seconds for the model to load. API docs: http://localhost:8000/docs

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
curl -X POST http://localhost:8000/v1/documents -F "file=@data/attention.pdf"
curl -X POST http://localhost:8000/v1/search -H "Content-Type: application/json" \
  -d '{"query": "How does the model encode word position?", "top_k": 3}'
curl -X POST http://localhost:8000/v1/chat -H "Content-Type: application/json" \
  -d '{"question": "How long did the base model take to train?"}'
```

Stop and remove everything, including the stored data:

```bash
docker compose down -v
```

## API
| Endpoint | Behaviour |
|---|---|
| `GET /health` | The process is alive. No dependency checks, on purpose. |
| `GET /ready` | Checks Postgres and Qdrant. Returns 503 with the status of each when one is down. |
| `POST /v1/documents` | Upload one PDF (form field `file`). 201 when new, 200 if identical content was already ingested. |
| `GET /v1/documents/{id}` | Document metadata: status, page count, chunk count. |
| `POST /v1/search` | `query`, optional `top_k` (1-20) and `document_id`. Returns chunks with metadata and cosine score. |
| `POST /v1/chat` | `question`, optional `document_id`, `top_k` and `session_id`. Returns `answer`, `citations`, `confidence`, `missing_info` and `session_id`. |

All errors have the form `{"error": "..."}`. Validation errors return 400, unknown documents and sessions
return 404, and an upload over the size limit returns 413.

## Structure
```
app/
  api/            routes
  core/           configuration, database setup
  schemas/        request and response models
  services/       extraction, chunking, ingestion, retrieval, chat
  repositories/   Postgres models and queries, Qdrant access
  clients/        embedding model, LLM interface (with a mock)
  tests/          integration tests
eval/             evaluation questions, runner, results, report
data/             sample PDFs
```

## Tests
The tests run against the running stack:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install pytest requests
pytest app/tests -v
```

They cover health and readiness, ingestion (including re-upload and invalid files), document lookup,
search with metadata, chat with citations, and error cases (10 tests).

## Evaluation
`eval/questions.json` holds 13 questions (9 answerable, 4 unanswerable). `bash eval/run_all.sh` runs
them at three chunk sizes and saves results in `eval/results/`. The comparison and findings are in
[`eval/REPORT.md`](eval/REPORT.md). In short: retrieval finds the right document at every chunk size,
and the score-based refusal can't separate near-miss questions from answerable ones.

## Design notes and boundaries
- **Ingestion** hashes the file. Identical content returns the existing document instead of being
  processed again. A failed ingest leaves the document marked `failed`, and uploading it again retries.
- **Chunking** is a recursive splitter (paragraph, line, sentence, word) with overlap. Defaults:
  500 characters with 50 overlap.
- **Citations** include document, page, chunk index, score and a quote. Only passages the answer actually
  cites are returned.
- **Confidence** comes from the top retrieval score (0.5 maps to 0, 0.75 to 1), which makes it a heuristic.
  If no passage scores at least 0.55, the service declines to answer and fills `missing_info`.
- **Sessions** store each question and answer. History isn't used when answering yet.
- **Concurrency:** the CPU-heavy work runs in worker threads so other requests stay responsive, and a lock
  keeps embedding to one call at a time.
- **Out of scope:** authentication, OCR (scanned PDFs are rejected), database migrations (tables are created
  at startup), and a real LLM provider.

## Configuration
Environment variables with defaults (see `.env.example`): database credentials, `CHUNK_SIZE_CHARS`,
`CHUNK_OVERLAP_CHARS`, `ANSWER_MIN_SCORE`, `LLM_PROVIDER`.

## Troubleshooting
- **Port 8000 already in use:** stop whatever uses it (for example another stack: `docker compose down`).
- **Empty or refused `curl` right after startup:** the app needs about 15 seconds to load the model.
- **`/ready` returns 503:** the response says which dependency is down. Check `docker compose ps`.
- **The app container exits:** run `docker compose logs app`. The last line names the cause.
- **Start from scratch:** `docker compose down -v` deletes the database and vector data.

## Sources
`data/attention.pdf` is "Attention Is All You Need" (Vaswani et al., 2017, arXiv:1706.03762), used as the
main evaluation document.