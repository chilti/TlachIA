"""
TlachIA Unified Prototype - Corpus Builder & Pushdown Metrics Router (/api/v1/corpus).

Reuses openalex_indicators_engine (wos_parser, TlachIAMetricsEngine) and persists
saved corpuses and package jobs in tlachia_core.db.
"""
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException
from openalex_indicators_engine import TlachIAMetricsEngine
from openalex_indicators_engine.core.wos_parser import compile_wos_query
from pydantic import BaseModel, Field

from ..config import settings
from ..db.clickhouse import ch_gateway
from ..db.core_store import get_connection, init_core_db, utcnow_iso
from ..services.job_worker import job_worker

router = APIRouter(prefix="/api/v1/corpus", tags=["Corpus"])


class WosCompileRequest(BaseModel):
    query: str = Field(..., min_length=1)
    use_cte: bool = True


class CorpusPreviewRequest(BaseModel):
    filters_sql: Optional[str] = None
    wos_query: Optional[str] = None
    limit: int = Field(default=25, ge=1, le=200)


class SaveCorpusRequest(BaseModel):
    owner_orcid: str
    owner_name: str = ""
    corpus_name: str
    description: str = ""
    source_mode: str = "filters"
    filters: Dict[str, Any] = Field(default_factory=dict)
    ids_list: List[str] = Field(default_factory=list)
    total_works_estimated: int = 0
    parent_corpus_id: Optional[str] = None
    lineage_type: str = "standalone"


class CorpusJobRequest(BaseModel):
    package_name: str = Field(..., min_length=1)
    filters_sql: Optional[str] = None
    wos_query: Optional[str] = None
    work_ids: Optional[List[str]] = None
    parent_corpus_id: Optional[str] = None
    selected_entities: Optional[List[str]] = None
    periods: Optional[List[Tuple[int, int]]] = None
    owner_orcid: Optional[str] = None
    limit: Optional[int] = None


def _resolve_sql_from_request(filters_sql: Optional[str], wos_query: Optional[str]) -> Optional[str]:
    if wos_query and wos_query.strip():
        try:
            compiled = compile_wos_query(wos_query.strip())
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"wos_errors": [str(exc)]}) from exc
        return compiled.sql_where
    return filters_sql.strip() if filters_sql and filters_sql.strip() else None


@router.post("/compile-wos")
def compile_wos_endpoint(req: WosCompileRequest) -> Dict[str, Any]:
    """Compiles a Web of Science boolean query into governed ClickHouse SQL."""
    try:
        result = compile_wos_query(req.query, use_cte=req.use_cte)
    except Exception as exc:
        return {
            "valid": False,
            "sql_where": "",
            "sql_full": "",
            "errors": [str(exc)],
            "warnings": [],
        }
    return {
        "valid": True,
        "sql_where": result.sql_where,
        "sql_full": result.sql_full,
        "uses_cte": result.uses_cte,
        "fields_detected": result.fields_detected,
        "errors": [],
        "warnings": result.warnings,
    }


@router.post("/preview")
def preview_corpus(req: CorpusPreviewRequest) -> Dict[str, Any]:
    """Counts and previews matching works in ClickHouse without fetching full JSON blobs."""
    where_sql = _resolve_sql_from_request(req.filters_sql, req.wos_query) or "1=1"
    db = settings.ch_database
    count_rows = ch_gateway.query_dicts(f"SELECT count() AS total FROM {db}.works_flat WHERE {where_sql}")
    total = int(count_rows[0]["total"]) if count_rows else 0
    sample = ch_gateway.query_dicts(
        f"""
        SELECT id, doi, title, publication_year, cited_by_count, oa_status
        FROM {db}.works_flat
        WHERE {where_sql}
        ORDER BY cited_by_count DESC
        LIMIT {int(req.limit)}
        """
    )
    return {"total": total, "where_sql": where_sql, "items": sample}


@router.post("/save")
def save_corpus(req: SaveCorpusRequest) -> Dict[str, Any]:
    """Saves a corpus definition into tlachia_core.db."""
    init_core_db()
    corpus_id = f"corp_{uuid.uuid4().hex[:12]}"
    now = utcnow_iso()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_saved_corpus (
                corpus_id, owner_orcid, owner_name, corpus_name, description,
                source_mode, filters_json, ids_list_json, total_works_estimated,
                created_at, updated_at, last_used_at, is_favorite, parent_corpus_id, lineage_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                corpus_id,
                req.owner_orcid,
                req.owner_name,
                req.corpus_name,
                req.description,
                req.source_mode,
                json.dumps(req.filters, ensure_ascii=False),
                json.dumps(req.ids_list, ensure_ascii=False),
                int(req.total_works_estimated),
                now,
                now,
                now,
                req.parent_corpus_id,
                req.lineage_type,
            ),
        )
    return {"corpus_id": corpus_id, "status": "saved"}


@router.get("/saved")
def list_saved_corpuses(owner_orcid: Optional[str] = None) -> Dict[str, Any]:
    init_core_db()
    with get_connection() as conn:
        if owner_orcid:
            rows = conn.execute(
                "SELECT * FROM user_saved_corpus WHERE owner_orcid = ? ORDER BY updated_at DESC",
                (owner_orcid,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM user_saved_corpus ORDER BY updated_at DESC").fetchall()
    return {
        "items": [
            {
                "corpus_id": r["corpus_id"],
                "owner_orcid": r["owner_orcid"],
                "corpus_name": r["corpus_name"],
                "source_mode": r["source_mode"],
                "total_works_estimated": r["total_works_estimated"],
                "parent_corpus_id": r["parent_corpus_id"],
                "lineage_type": r["lineage_type"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]
    }


@router.post("/jobs")
def create_corpus_job(req: CorpusJobRequest) -> Dict[str, Any]:
    """Dispatches a pushdown metrics calculation job via GovernedJobWorker."""
    where_sql = _resolve_sql_from_request(req.filters_sql, req.wos_query)
    work_ids = req.work_ids

    if not work_ids and req.parent_corpus_id:
        init_core_db()
        with get_connection() as conn:
            row = conn.execute(
                "SELECT ids_list_json FROM user_saved_corpus WHERE corpus_id = ?",
                (req.parent_corpus_id,),
            ).fetchone()
        if row and row["ids_list_json"]:
            work_ids = json.loads(row["ids_list_json"])

    if not where_sql and not work_ids:
        raise HTTPException(status_code=400, detail="Provide filters_sql, wos_query, work_ids, or parent_corpus_id.")

    exports_dir = settings.resolve_path(settings.exports_dir)
    exports_dir.mkdir(parents=True, exist_ok=True)
    safe_pkg = req.package_name.strip().replace(" ", "_")

    def _run_pushdown(_job_id: str, progress_cb) -> Dict[str, Any]:
        engine = TlachIAMetricsEngine()
        res = engine.process_and_export_package(
            package_name=safe_pkg,
            output_dir=exports_dir / safe_pkg,
            periods=req.periods,
            filters_sql=where_sql,
            work_ids=work_ids,
            limit=req.limit or settings.default_corpus_limit,
            selected_entities=req.selected_entities,
            progress_callback=progress_cb,
        )
        return {"result_path": str(res.get("zip_path") or (exports_dir / safe_pkg))}

    job_id = job_worker.submit_job(
        job_type="pushdown",
        params={"package_name": safe_pkg, "where_sql": where_sql},
        handler=_run_pushdown,
        owner_orcid=req.owner_orcid,
    )
    return {"job_id": job_id, "status": "queued", "package_name": safe_pkg}


@router.get("/jobs/{job_id}")
def get_corpus_job(job_id: str) -> Dict[str, Any]:
    job = job_worker.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job
