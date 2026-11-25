from pydantic import BaseModel

class HealthResponse(BaseModel):
    status: str                      # always "ok"

class ReadyResponse(BaseModel):
    status: str                      # "ready" or "not ready"
    checks: dict[str, str]           # e.g. {"qdrant": "ok"}