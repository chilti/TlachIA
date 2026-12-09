"""
TlachIA Unified Prototype - FastAPI Entrypoint.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from .config import settings
from .db.core_store import init_core_db
from .routers import auth, benchmark, corpus, institutions, tenants, topology


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_core_db()
    yield


app = FastAPI(
    title="TlachIA Unified API",
    version="0.2.0",
    description="Backend unificado: Plantilla Institucional (7 Dimensiones Estratégicas) + TlachIA Metrics + KnoMap SOM/UMAP",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.include_router(auth.router)
app.include_router(tenants.router)
app.include_router(institutions.router)
app.include_router(benchmark.router)
app.include_router(corpus.router)
app.include_router(topology.router)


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
        "portal_mode": settings.portal_mode,
        "locked_tenant_slug": settings.locked_tenant_slug or None,
        "clickhouse_host": settings.ch_host,
        "clickhouse_database": settings.ch_database,
        "engines": _check_engines(),
    }
