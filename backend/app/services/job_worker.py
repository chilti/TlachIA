"""
TlachIA Unified Prototype - Governed Asynchronous Job Worker.

Replaces JSON-file job queues with SQLite persistence (computation_jobs) and
enforces separate concurrency semaphores for ClickHouse pushdown and GPU/SOM jobs.
"""
import json
import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional

from ..config import settings
from ..db.core_store import get_connection, init_core_db, utcnow_iso

logger = logging.getLogger("tlachia.job_worker")


class GovernedJobWorker:
    """Thread-pool worker backed by tlachia_core.db with pushdown and GPU semaphores."""

    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max(2, settings.max_concurrent_pushdown_jobs + settings.max_concurrent_gpu_jobs + 1),
            thread_name_prefix="tlachia-job",
        )
        self.pushdown_semaphore = threading.Semaphore(max(1, settings.max_concurrent_pushdown_jobs))
        self.gpu_semaphore = threading.Semaphore(max(1, settings.max_concurrent_gpu_jobs))

    def _semaphore_for(self, job_type: str) -> threading.Semaphore:
        if job_type in ("som", "umap", "gpu"):
            return self.gpu_semaphore
        return self.pushdown_semaphore

    def submit_job(
        self,
        job_type: str,
        params: Dict[str, Any],
        handler: Callable[[str, Callable[[int, str], None]], Dict[str, Any]],
        owner_orcid: Optional[str] = None,
        tenant_slug: Optional[str] = None,
    ) -> str:
        """Persists a queued job row and dispatches execution to the thread pool."""
        init_core_db()
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        now = utcnow_iso()
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO computation_jobs (
                    job_id, job_type, owner_orcid, tenant_slug, status, progress,
                    stage, params_json, result_path, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'queued', 0, 'En cola', ?, NULL, NULL, ?, ?)
                """,
                (
                    job_id,
                    job_type,
                    owner_orcid,
                    tenant_slug,
                    json.dumps(params, ensure_ascii=False, default=str),
                    now,
                    now,
                ),
            )

        self._executor.submit(self._run_job, job_id, job_type, handler)
        return job_id

    def _update_job(
        self,
        job_id: str,
        status: Optional[str] = None,
        progress: Optional[int] = None,
        stage: Optional[str] = None,
        result_path: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> None:
        fields = ["updated_at = ?"]
        values: List[Any] = [utcnow_iso()]
        if status is not None:
            fields.append("status = ?")
            values.append(status)
        if progress is not None:
            fields.append("progress = ?")
            values.append(int(progress))
        if stage is not None:
            fields.append("stage = ?")
            values.append(stage)
        if result_path is not None:
            fields.append("result_path = ?")
            values.append(result_path)
        if error_message is not None:
            fields.append("error_message = ?")
            values.append(error_message)
        values.append(job_id)

        with get_connection() as conn:
            conn.execute(
                f"UPDATE computation_jobs SET {', '.join(fields)} WHERE job_id = ?",
                values,
            )

    def _run_job(
        self,
        job_id: str,
        job_type: str,
        handler: Callable[[str, Callable[[int, str], None]], Dict[str, Any]],
    ) -> None:
        sem = self._semaphore_for(job_type)
        with sem:
            self._update_job(job_id, status="running", progress=5, stage="Ejecutando...")

            def progress_cb(pct: int, msg: str) -> None:
                self._update_job(job_id, progress=pct, stage=msg)

            try:
                result = handler(job_id, progress_cb) or {}
                self._update_job(
                    job_id,
                    status="completed",
                    progress=100,
                    stage="Completado",
                    result_path=str(result.get("result_path") or ""),
                )
            except Exception as exc:
                logger.exception("Job %s (%s) failed", job_id, job_type)
                self._update_job(
                    job_id,
                    status="failed",
                    stage="Error",
                    error_message=str(exc),
                )

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Reads current job status from tlachia_core.db."""
        init_core_db()
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM computation_jobs WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            return None
        return {
            "job_id": row["job_id"],
            "job_type": row["job_type"],
            "owner_orcid": row["owner_orcid"],
            "tenant_slug": row["tenant_slug"],
            "status": row["status"],
            "progress": row["progress"],
            "stage": row["stage"],
            "params": json.loads(row["params_json"] or "{}"),
            "result_path": row["result_path"],
            "error_message": row["error_message"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_jobs(self, limit: int = 50) -> List[Dict[str, Any]]:
        init_core_db()
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT job_id FROM computation_jobs ORDER BY created_at DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [j for r in rows if (j := self.get_job(r["job_id"])) is not None]


job_worker = GovernedJobWorker()
