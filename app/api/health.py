from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.repositories import vector_store
from app.schemas.health import HealthResponse, ReadyResponse
from app.core import database

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health():
    # liveness only: no dependency checks on purpose
    return {"status": "ok"}


@router.get(
    "/ready",
    response_model=ReadyResponse,
    responses={503: {"model": ReadyResponse}},
)
def ready():
    checks = {
        "qdrant": "ok" if vector_store.is_ready() else "unreachable",
        "postgres": "ok" if database.is_ready() else "unreachable",
    }

    if all(value == "ok" for value in checks.values()):
        return {"status": "ready", "checks": checks}

    # 503 with the report in the body, so it's clear which dependency is down
    return JSONResponse(
        status_code=503,
        content={"status": "not ready", "checks": checks},
    )