from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app import health

app = FastAPI(title="Moments")


@app.get("/api/health")
def get_health() -> JSONResponse:
    checks = health.run_checks()
    degraded = any(result["status"] == "error" for result in checks.values())
    status_code = 503 if degraded else 200
    body = {"status": "degraded" if degraded else "ok", "checks": checks}
    return JSONResponse(status_code=status_code, content=body)
