from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app import health
from app.delivery import router as delivery_router
from app.storage import ensure_bucket
from app.videos import router as videos_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    ensure_bucket()
    yield


app = FastAPI(title="Moments", lifespan=lifespan)
app.include_router(videos_router)
app.include_router(delivery_router)


@app.get("/api/health")
def get_health() -> JSONResponse:
    checks = health.run_checks()
    degraded = any(result["status"] == "error" for result in checks.values())
    status_code = 503 if degraded else 200
    body = {"status": "degraded" if degraded else "ok", "checks": checks}
    return JSONResponse(status_code=status_code, content=body)
