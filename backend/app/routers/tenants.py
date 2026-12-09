"""
TlachIA Unified Prototype - Tenants Router (/api/v1/tenants).

Enforces PORTAL_MODE ("suite" vs "institutional") and LOCKED_TENANT_SLUG filtering.
"""
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException

from ..config import settings
from ..db.core_store import get_tenant, list_tenants

router = APIRouter(prefix="/api/v1/tenants", tags=["Tenants"])


def _filter_tenants_for_mode(tenants: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if settings.portal_mode.lower() != "institutional" or not settings.locked_tenant_slug:
        return tenants
    locked = get_tenant(settings.locked_tenant_slug)
    if not locked:
        return []
    locked_ror = locked["ror_id"]
    return [
        t for t in tenants
        if t["slug"] == locked["slug"] or t["ror_id"] == locked_ror
    ]


def resolve_authorized_tenant(slug: str) -> Dict[str, Any]:
    """Resolves a tenant slug and validates institutional portal lock boundaries."""
    tenant = get_tenant(slug)
    if not tenant or not tenant.get("is_active", True):
        raise HTTPException(status_code=404, detail=f"Tenant '{slug}' not found.")

    if settings.portal_mode.lower() == "institutional" and settings.locked_tenant_slug:
        locked = get_tenant(settings.locked_tenant_slug)
        if not locked:
            raise HTTPException(status_code=500, detail="Locked tenant configuration missing.")
        if tenant["slug"] != locked["slug"] and tenant["ror_id"] != locked["ror_id"]:
            raise HTTPException(
                status_code=403,
                detail=f"Tenant '{slug}' is outside the locked institutional portal scope.",
            )
    return tenant


@router.get("")
def get_tenants() -> Dict[str, Any]:
    """Returns active tenants permitted under the configured PORTAL_MODE."""
    tenants = _filter_tenants_for_mode(list_tenants(active_only=True))
    return {
        "portal_mode": settings.portal_mode,
        "locked_tenant_slug": settings.locked_tenant_slug or None,
        "tenants": tenants,
    }


@router.get("/{slug}")
def get_tenant_detail(slug: str) -> Dict[str, Any]:
    """Returns full configuration for a single permitted tenant."""
    return resolve_authorized_tenant(slug)
