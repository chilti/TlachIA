"""
TlachIA Unified Prototype - Institutional 7-Dimensions Router (/api/v1/institutions).

Zero raw ClickHouse SQL lives here; all queries are delegated to institution_service.
"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Query

from ..services.institution_service import institution_service
from .tenants import resolve_authorized_tenant

router = APIRouter(prefix="/api/v1/institutions", tags=["Institutions"])


@router.get("/{slug}/overview")
def get_institution_overview(
    slug: str,
    year_from: int = Query(2015, ge=1900, le=2100),
    year_to: int = Query(2025, ge=1900, le=2100),
) -> Dict[str, Any]:
    tenant = resolve_authorized_tenant(slug)
    return institution_service.get_overview(tenant, year_from=year_from, year_to=year_to)


@router.get("/{slug}/themes")
def get_institution_themes(
    slug: str,
    year_from: int = Query(2015, ge=1900, le=2100),
    year_to: int = Query(2025, ge=1900, le=2100),
) -> Dict[str, Any]:
    tenant = resolve_authorized_tenant(slug)
    return institution_service.get_themes(tenant, year_from=year_from, year_to=year_to)


@router.get("/{slug}/collaboration")
def get_institution_collaboration(
    slug: str,
    year_from: int = Query(2015, ge=1900, le=2100),
    year_to: int = Query(2025, ge=1900, le=2100),
) -> Dict[str, Any]:
    tenant = resolve_authorized_tenant(slug)
    return institution_service.get_collaboration(tenant, year_from=year_from, year_to=year_to)


@router.get("/{slug}/sdgs")
def get_institution_sdgs(
    slug: str,
    year_from: int = Query(2015, ge=1900, le=2100),
    year_to: int = Query(2025, ge=1900, le=2100),
) -> Dict[str, Any]:
    tenant = resolve_authorized_tenant(slug)
    return institution_service.get_sdgs(tenant, year_from=year_from, year_to=year_to)


@router.get("/{slug}/snii-preview")
def get_institution_snii_preview(slug: str) -> Dict[str, Any]:
    tenant = resolve_authorized_tenant(slug)
    return institution_service.get_snii_preview(tenant)


@router.get("/{slug}/works")
def get_institution_works(
    slug: str,
    year_from: int = Query(2015, ge=1900, le=2100),
    year_to: int = Query(2025, ge=1900, le=2100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    year: Optional[int] = Query(None, ge=1900, le=2100),
    sdg_id: Optional[str] = Query(None),
    oa_status: Optional[str] = Query(None),
    doc_type: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
) -> Dict[str, Any]:
    tenant = resolve_authorized_tenant(slug)
    return institution_service.get_works(
        tenant,
        year_from=year_from,
        year_to=year_to,
        page=page,
        page_size=page_size,
        year=year,
        sdg_id=sdg_id,
        oa_status=oa_status,
        doc_type=doc_type,
        q=q,
    )
