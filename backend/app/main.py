"""
TlachIA Unified Prototype - FastAPI Entrypoint (Phase 0 Skeleton).
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings

app = FastAPI(
    title="TlachIA Unified API",
    version="0.1.0",
    description="Backend unificado: Plantilla Institucional (7 Dimensiones Estratégicas) + TlachIA Metrics + KnoMap SOM/UMAP",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _check_engines() -> dict:
    status = {}
    try:
        from openalex_indicators_engine import TlachIAMetricsEngine  # noqa: F401
        status["openalex_indicators_engine"] = "available"
    except Exception as exc:
        status["openalex_indicators_engine"] = f"unavailable: {exc}"

    try:
        import knomap_engine  # noqa: F401
        status["knomap_engine"] = "available"
    except Exception as exc:
        status["knomap_engine"] = f"unavailable: {exc}"

    return status


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "env": settings.tlachia_env,
        "clickhouse_host": settings.ch_host,
        "clickhouse_database": settings.ch_database,
        "engines": _check_engines(),
    }
