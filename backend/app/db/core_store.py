"""
TlachIA Unified Prototype - Consolidated SQLite Core Store (tlachia_core.db).

Unifies tenant_configs, snii_padron, registered_users, user_packages,
user_saved_corpus, computation_jobs, and topology_cache into a single database.
"""
import json
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from ..config import settings


def utcnow_iso() -> str:
    """Returns current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def normalize_text(value: Optional[str]) -> str:
    """Uppercases and strips diacritics for reliable Mexican institutional matching."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text or text.upper() in {"NAN", "NONE", "SIN INFORMACION", "SIN INFORMACIÓN", "NO APLICA", "-"}:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\s+", " ", text).strip().upper()
    return text


def normalize_snii_level(value: Optional[str]) -> str:
    """Normalizes SNII level strings to canonical codes: C, 1, 2, 3, E."""
    clean = normalize_text(value)
    if not clean:
        return ""
    mapping = {
        "CANDIDATO": "C",
        "CANDIDATURA": "C",
        "C": "C",
        "CANDIDATO(A) A INVESTIGADORA O INVESTIGADOR NACIONAL": "C",
        "1": "1",
        "I": "1",
        "NIVEL I": "1",
        "NIVEL 1": "1",
        "INVESTIGADOR(A) NACIONAL NIVEL I": "1",
        "INVESTIGADORA O INVESTIGADOR NACIONAL NIVEL I": "1",
        "2": "2",
        "II": "2",
        "NIVEL II": "2",
        "NIVEL 2": "2",
        "INVESTIGADOR(A) NACIONAL NIVEL II": "2",
        "INVESTIGADORA O INVESTIGADOR NACIONAL NIVEL II": "2",
        "3": "3",
        "III": "3",
        "NIVEL III": "3",
        "NIVEL 3": "3",
        "INVESTIGADOR(A) NACIONAL NIVEL III": "3",
        "INVESTIGADORA O INVESTIGADOR NACIONAL NIVEL III": "3",
        "E": "E",
        "EMERITO": "E",
        "EM": "E",
    }
    return mapping.get(clean, clean)


CORE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tenant_configs (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    short_name TEXT NOT NULL,
    entity_scope TEXT NOT NULL DEFAULT 'university',
    ror_id TEXT NOT NULL,
    openalex_id TEXT NOT NULL,
    snii_match_json TEXT NOT NULL DEFAULT '{}',
    branding_json TEXT NOT NULL DEFAULT '{}',
    features_json TEXT NOT NULL DEFAULT '{}',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS snii_padron (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    curp_hash TEXT,
    full_name TEXT NOT NULL,
    institution TEXT NOT NULL,
    dependency TEXT,
    subdependency TEXT,
    snii_level TEXT NOT NULL,
    knowledge_area TEXT,
    orcid TEXT,
    openalex_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_snii_padron_inst
    ON snii_padron (institution, dependency, subdependency);
CREATE INDEX IF NOT EXISTS idx_snii_padron_orcid
    ON snii_padron (orcid);

CREATE TABLE IF NOT EXISTS registered_users (
    orcid TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    institution TEXT,
    country TEXT,
    role TEXT DEFAULT 'user',
    first_login DATETIME,
    last_login DATETIME,
    login_count INTEGER DEFAULT 1,
    raw_metadata TEXT
);

CREATE TABLE IF NOT EXISTS user_packages (
    package_name TEXT PRIMARY KEY,
    owner_orcid TEXT NOT NULL,
    owner_name TEXT,
    created_at DATETIME,
    total_works INTEGER,
    zip_size_bytes INTEGER,
    source_mode TEXT DEFAULT 'filters'
);

CREATE TABLE IF NOT EXISTS user_saved_corpus (
    corpus_id TEXT PRIMARY KEY,
    owner_orcid TEXT NOT NULL,
    owner_name TEXT,
    corpus_name TEXT NOT NULL,
    description TEXT,
    source_mode TEXT NOT NULL DEFAULT 'filters',
    filters_json TEXT,
    ids_list_json TEXT,
    total_works_estimated INTEGER DEFAULT 0,
    created_at DATETIME,
    updated_at DATETIME,
    last_used_at DATETIME,
    is_favorite INTEGER DEFAULT 0,
    parent_corpus_id TEXT,
    lineage_type TEXT DEFAULT 'standalone'
);

CREATE TABLE IF NOT EXISTS computation_jobs (
    job_id TEXT PRIMARY KEY,
    job_type TEXT NOT NULL,
    owner_orcid TEXT,
    tenant_slug TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    progress INTEGER NOT NULL DEFAULT 0,
    stage TEXT,
    params_json TEXT,
    result_path TEXT,
    error_message TEXT,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS topology_cache (
    cache_key TEXT PRIMARY KEY,
    method TEXT NOT NULL,
    source_ref TEXT,
    artifact_dir TEXT NOT NULL,
    metrics_json TEXT,
    created_at DATETIME NOT NULL
);
"""


def get_core_db_path() -> Path:
    """Resolves the configured path to tlachia_core.db and ensures its parent exists."""
    db_path = settings.resolve_path(settings.tlachia_core_db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


@contextmanager
def get_connection(db_path: Optional[Path] = None):
    """Opens a SQLite connection with WAL mode and Row factory."""
    path = db_path or get_core_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_core_db(db_path: Optional[Path] = None) -> Path:
    """Initializes all tables and indexes in tlachia_core.db."""
    path = db_path or get_core_db_path()
    with get_connection(path) as conn:
        conn.executescript(CORE_SCHEMA_SQL)
    return path


def _row_to_tenant_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "slug": row["slug"],
        "name": row["name"],
        "short_name": row["short_name"],
        "entity_scope": row["entity_scope"],
        "ror_id": row["ror_id"],
        "openalex_id": row["openalex_id"],
        "snii_match": json.loads(row["snii_match_json"] or "{}"),
        "branding": json.loads(row["branding_json"] or "{}"),
        "features": json.loads(row["features_json"] or "{}"),
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }


def upsert_tenant(tenant: Dict[str, Any], db_path: Optional[Path] = None) -> None:
    """Inserts or updates an institutional tenant configuration."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO tenant_configs (
                slug, name, short_name, entity_scope, ror_id, openalex_id,
                snii_match_json, branding_json, features_json, is_active, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                name = excluded.name,
                short_name = excluded.short_name,
                entity_scope = excluded.entity_scope,
                ror_id = excluded.ror_id,
                openalex_id = excluded.openalex_id,
                snii_match_json = excluded.snii_match_json,
                branding_json = excluded.branding_json,
                features_json = excluded.features_json,
                is_active = excluded.is_active
            """,
            (
                tenant["slug"],
                tenant["name"],
                tenant["short_name"],
                tenant.get("entity_scope", "university"),
                tenant["ror_id"],
                tenant["openalex_id"],
                json.dumps(tenant.get("snii_match", {}), ensure_ascii=False),
                json.dumps(tenant.get("branding", {}), ensure_ascii=False),
                json.dumps(tenant.get("features", {}), ensure_ascii=False),
                1 if tenant.get("is_active", True) else 0,
                tenant.get("created_at") or utcnow_iso(),
            ),
        )


def list_tenants(active_only: bool = True, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Lists configured tenants ordered by name."""
    with get_connection(db_path) as conn:
        sql = "SELECT * FROM tenant_configs"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY name ASC"
        rows = conn.execute(sql).fetchall()
    return [_row_to_tenant_dict(r) for r in rows]


def get_tenant(slug: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Fetches a single tenant configuration by slug."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM tenant_configs WHERE slug = ?", (slug,)).fetchone()
    return _row_to_tenant_dict(row) if row else None


def replace_snii_padron(
    records: Iterable[Dict[str, Any]],
    year: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> int:
    """Replaces SNII rows (optionally scoped to a year) and bulk-inserts normalized records."""
    rows_to_insert = [
        (
            int(rec["year"]),
            rec.get("curp_hash"),
            normalize_text(rec.get("full_name")),
            normalize_text(rec.get("institution")),
            normalize_text(rec.get("dependency")) or None,
            normalize_text(rec.get("subdependency")) or None,
            normalize_snii_level(rec.get("snii_level")),
            normalize_text(rec.get("knowledge_area")) or None,
            (rec.get("orcid") or "").strip() or None,
            (rec.get("openalex_id") or "").strip() or None,
        )
        for rec in records
    ]
    with get_connection(db_path) as conn:
        if year is not None:
            conn.execute("DELETE FROM snii_padron WHERE year = ?", (int(year),))
        else:
            conn.execute("DELETE FROM snii_padron")
        conn.executemany(
            """
            INSERT INTO snii_padron (
                year, curp_hash, full_name, institution, dependency,
                subdependency, snii_level, knowledge_area, orcid, openalex_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows_to_insert,
        )
    return len(rows_to_insert)


def get_snii_summary(
    snii_match: Dict[str, Any],
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Computes real SNII level, area, subdependency, and ID coverage breakdown."""
    clauses = []
    params: List[Any] = []
    for col in ("institution", "dependency", "subdependency"):
        val = normalize_text(snii_match.get(col))
        if val:
            clauses.append(f"{col} = ?")
            params.append(val)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        totals = conn.execute(
            f"""
            SELECT
                count(*) AS total,
                sum(CASE WHEN orcid IS NOT NULL AND orcid != '' THEN 1 ELSE 0 END) AS with_orcid,
                sum(CASE WHEN openalex_id IS NOT NULL AND openalex_id != '' THEN 1 ELSE 0 END) AS with_openalex
            FROM snii_padron {where_sql}
            """,
            params,
        ).fetchone()
        levels = conn.execute(
            f"SELECT snii_level, count(*) AS cnt FROM snii_padron {where_sql} GROUP BY snii_level",
            params,
        ).fetchall()
        areas = conn.execute(
            f"""
            SELECT coalesce(knowledge_area, 'SIN AREA') AS area, count(*) AS cnt
            FROM snii_padron {where_sql}
            GROUP BY area ORDER BY cnt DESC
            """,
            params,
        ).fetchall()
        subdeps = conn.execute(
            f"""
            SELECT
                coalesce(subdependency, dependency, 'SIN ADSCRIPCION') AS entity_name,
                count(*) AS cnt,
                sum(CASE WHEN orcid IS NOT NULL AND orcid != '' THEN 1 ELSE 0 END) AS with_orcid,
                sum(CASE WHEN openalex_id IS NOT NULL AND openalex_id != '' THEN 1 ELSE 0 END) AS with_openalex
            FROM snii_padron {where_sql}
            GROUP BY entity_name ORDER BY cnt DESC LIMIT 30
            """,
            params,
        ).fetchall()

    total = int(totals["total"] or 0)
    with_orcid = int(totals["with_orcid"] or 0)
    with_oa = int(totals["with_openalex"] or 0)
    return {
        "total_researchers": total,
        "orcid_coverage_pct": round((with_orcid / total) * 100.0, 2) if total else 0.0,
        "openalex_coverage_pct": round((with_oa / total) * 100.0, 2) if total else 0.0,
        "levels": {row["snii_level"]: int(row["cnt"]) for row in levels},
        "knowledge_areas": [{"area": row["area"], "count": int(row["cnt"])} for row in areas],
        "subdependencies": [
            {
                "name": row["entity_name"],
                "count": int(row["cnt"]),
                "orcid_coverage_pct": round((int(row["with_orcid"]) / int(row["cnt"])) * 100.0, 2) if row["cnt"] else 0.0,
                "openalex_coverage_pct": round((int(row["with_openalex"]) / int(row["cnt"])) * 100.0, 2) if row["cnt"] else 0.0,
            }
            for row in subdeps
        ],
    }
