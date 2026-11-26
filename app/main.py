import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.clients.embedding import embed_query, load_model, vector_size
from app.core.config import DEFAULT_TOP_K
from app.core.database import Base, engine
from app.repositories import models  # noqa: F401  (importing registers the tables)
from app.repositories import vector_store as store

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


# runs once at startup: load the model, connect the stores, make sure the tables exist
@asynccontextmanager
async def lifespan(app):
    logger.info("Loading embedding model...")
    load_model()
    store.connect_and_prepare(vector_size())
    Base.metadata.create_all(engine)
    logger.info("Startup complete")
    yield


app = FastAPI(title="Document Q&A Service", lifespan=lifespan)
app.include_router(health_router)
app.include_router(documents_router)


# Starlette's class, so framework 404s and 405s also come back as {"error": ...}
@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    problems = "; ".join(
        f"{'.'.join(str(part) for part in e['loc'])}: {e['msg']}" for e in exc.errors()
    )
    return JSONResponse(status_code=400, content={"error": f"Invalid request ({problems})."})


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    # full traceback goes to the logs, the client only gets a generic message
    logger.exception("Unexpected error: %s", exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error."})


# temporary: replaced by POST /v1/search in the next part
class SearchRequest(BaseModel):
    query: str


@app.post("/search/")
async def search(body: SearchRequest):
    query = body.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    results = await run_in_threadpool(lambda: store.search(embed_query(query), DEFAULT_TOP_K))
    return {"results": results}