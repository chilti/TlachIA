"""
TlachIA Unified Prototype - Multi-Institution Benchmarking Router (/api/v1/benchmark).
"""
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..config import settings
from ..db.clickhouse import normalize_ror
from ..db.core_store import get_tenant, list_tenants
from ..services.institution_service import institution_service

router = APIRouter(prefix="/api/v1/benchmark", tags=["Benchmark"])


class BenchmarkCompareRequest(BaseModel):
    rors: List[str] = Field(..., min_length=1, max_length=12)
    year_from: int = Field(2020, ge=1900, le=2100)
    year_to: int = Field(2025, ge=1900, le=2100)


@router.post("/compare")
def compare_institutions(req: BenchmarkCompareRequest) -> Dict[str, Any]:
    """Compares KPIs and annual trajectories across multiple ROR institutions."""
    if settings.portal_mode.lower() == "institutional" and settings.locked_tenant_slug:
        locked = get_tenant(settings.locked_tenant_slug)
        if locked and not locked.get("features", {}).get("enable_benchmarking", True):
            raise HTTPException(
                status_code=403,
                detail="Benchmarking is disabled for this institutional portal.",
            )

    short_names = {
        normalize_ror(t["ror_id"]): t["short_name"]
        for t in list_tenants(active_only=False)
    }
    return institution_service.compare_institutions(
        rors=req.rors,
        year_from=req.year_from,
        year_to=req.year_to,
        short_names=short_names,
    )
