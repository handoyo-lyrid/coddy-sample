"""The FastAPI application: what happens at startup, the routers, and the health endpoint."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app import health
from app.clips import router as clips_router
from app.delivery import router as delivery_router
from app.moment_routes import router as moment_router
from app.search import router as search_router
from app.storage import ensure_bucket
from app.videos import router as videos_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Runs once before the first request is served: make sure the storage bucket exists.

    If that fails the application does not start, so a wrong storage setup shows up at once and
    not on the first upload.
    """
    ensure_bucket()
    yield


app = FastAPI(title="Moments", lifespan=lifespan)
app.include_router(videos_router)
app.include_router(delivery_router)
app.include_router(clips_router)
app.include_router(moment_router)
app.include_router(search_router)


@app.get("/api/health")
def get_health() -> JSONResponse:
    """Report whether the database and the object storage can be reached.

    Answers 200 with "status": "ok" when every check passes and 503 with "status": "degraded"
    when one fails; "checks" holds the result of each check.
    """
    checks = health.run_checks()
    degraded = any(result["status"] == "error" for result in checks.values())
    status_code = 503 if degraded else 200
    body = {"status": "degraded" if degraded else "ok", "checks": checks}
    return JSONResponse(status_code=status_code, content=body)
