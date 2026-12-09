"""
TlachIA Unified Prototype - ORCID OAuth 2.0 & User Session Router (/api/v1/auth).
"""
import json
import re
import urllib.parse
from typing import Any, Dict, Optional, Set

import httpx
from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel

from ..config import settings
from ..db.core_store import get_connection, init_core_db, utcnow_iso

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])

ORCID_AUTH_URL = "https://orcid.org/oauth/authorize"
ORCID_TOKEN_URL = "https://orcid.org/oauth/token"


def _parse_orcid_set(raw: str) -> Set[str]:
    return set(re.findall(r"\b\d{4}-\d{4}-\d{4}-[\dXx]{4}\b", raw or ""))


def is_admin_orcid(orcid: str) -> bool:
    return bool(orcid and orcid.strip() in _parse_orcid_set(settings.admin_orcids))


class OrcidTokenRequest(BaseModel):
    code: str
    redirect_uri: Optional[str] = None


@router.get("/orcid/url")
def get_orcid_auth_url(redirect_uri: Optional[str] = None) -> Dict[str, Any]:
    if not settings.orcid_client_id:
        raise HTTPException(status_code=503, detail="ORCID_CLIENT_ID is not configured.")
    target_redirect = redirect_uri or settings.orcid_redirect_uri
    params = urllib.parse.urlencode(
        {
            "client_id": settings.orcid_client_id,
            "response_type": "code",
            "scope": "/authenticate",
            "redirect_uri": target_redirect,
        }
    )
    return {"login_url": f"{ORCID_AUTH_URL}?{params}", "redirect_uri": target_redirect}


@router.post("/orcid/token")
async def exchange_orcid_token(req: OrcidTokenRequest) -> Dict[str, Any]:
    if not settings.orcid_client_id or not settings.orcid_client_secret:
        raise HTTPException(status_code=503, detail="ORCID OAuth credentials are not configured.")

    payload = {
        "client_id": settings.orcid_client_id,
        "client_secret": settings.orcid_client_secret,
        "grant_type": "authorization_code",
        "code": req.code,
        "redirect_uri": req.redirect_uri or settings.orcid_redirect_uri,
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(ORCID_TOKEN_URL, data=payload, headers={"Accept": "application/json"})
    if resp.status_code != 200:
        raise HTTPException(status_code=400, detail="ORCID token exchange failed.")

    data = resp.json()
    orcid = data.get("orcid", "").strip()
    name = data.get("name", orcid)
    if not orcid:
        raise HTTPException(status_code=400, detail="ORCID identifier missing in token response.")

    role = "admin" if is_admin_orcid(orcid) else "user"
    now = utcnow_iso()
    init_core_db()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO registered_users (orcid, name, role, first_login, last_login, login_count, raw_metadata)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            ON CONFLICT(orcid) DO UPDATE SET
                name = excluded.name,
                role = excluded.role,
                last_login = excluded.last_login,
                login_count = registered_users.login_count + 1
            """,
            (orcid, name, role, now, now, json.dumps(data, ensure_ascii=False)),
        )

    return {
        "orcid": orcid,
        "name": name,
        "role": role,
        "is_admin": role == "admin",
        "access_token": data.get("access_token"),
    }


@router.get("/me")
def get_current_user(
    x_user_orcid: Optional[str] = Header(default=None, alias="X-User-ORCID"),
    orcid: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    target = (x_user_orcid or orcid or "").strip()
    if not target:
        return {"authenticated": False, "orcid": None, "role": "guest"}
    init_core_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM registered_users WHERE orcid = ?", (target,)).fetchone()
    if not row:
        return {
            "authenticated": False,
            "orcid": target,
            "role": "admin" if is_admin_orcid(target) else "guest",
        }
    return {
        "authenticated": True,
        "orcid": row["orcid"],
        "name": row["name"],
        "role": row["role"],
        "is_admin": row["role"] == "admin" or is_admin_orcid(row["orcid"]),
    }
