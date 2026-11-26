import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.chat import router as chat_router
from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.search import router as search_router
from app.clients.embedding import load_model, vector_size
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
app.include_router(search_router)
app.include_router(chat_router)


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