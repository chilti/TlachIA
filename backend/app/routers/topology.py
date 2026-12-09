"""
TlachIA Unified Prototype - SOM & UMAP Topology Router (/api/v1/topology).

Wraps knomap_engine (SOMSolver, detect_hardware, run_umap, recommend_training_epochs),
enforces GPU semaphore governance via job_worker, and caches results in topology_cache.
"""
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import knomap_engine
import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..config import settings
from ..db.core_store import get_connection, init_core_db, utcnow_iso
from ..services import viz_adapter
from ..services.job_worker import job_worker

router = APIRouter(prefix="/api/v1/topology", tags=["Topology"])


class SomRequest(BaseModel):
    source_type: str = "package"
    package_name: Optional[str] = None
    entity: str = "organizations"
    period: str = "full"
    rows: Optional[int] = Field(default=None, ge=2, le=100)
    cols: Optional[int] = Field(default=None, ge=2, le=100)
    big_som: bool = True
    metric: str = "euclidean"
    epochs: Optional[int] = Field(default=None, ge=5, le=2000)
    data_matrix: Optional[List[List[float]]] = None
    labels: Optional[List[str]] = None
    owner_orcid: Optional[str] = None


class UmapRequest(BaseModel):
    source_type: str = "package"
    mode: str = "indicators"
    package_name: Optional[str] = None
    n_components: int = Field(default=2, ge=2, le=3)
    n_neighbors: int = Field(default=15, ge=2, le=100)
    min_dist: float = Field(default=0.1, ge=0.0, le=0.99)
    metric: str = "euclidean"
    data_matrix: Optional[List[List[float]]] = None
    labels: Optional[List[str]] = None
    owner_orcid: Optional[str] = None


def _compute_cache_key(method: str, payload: Dict[str, Any]) -> str:
    canonical = json.dumps({"method": method, **payload}, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


def _get_cached_result(cache_key: str) -> Optional[Dict[str, Any]]:
    init_core_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM topology_cache WHERE cache_key = ?", (cache_key,)).fetchone()
    if not row:
        return None
    artifact_file = Path(row["artifact_dir"]) / "result.json"
    if not artifact_file.exists():
        return None
    return json.loads(artifact_file.read_text(encoding="utf-8"))


def _save_cached_result(cache_key: str, method: str, source_ref: str, result_payload: Dict[str, Any]) -> Path:
    cache_root = settings.resolve_path(settings.topology_cache_dir)
    artifact_dir = cache_root / cache_key
    artifact_dir.mkdir(parents=True, exist_ok=True)
    result_file = artifact_dir / "result.json"
    result_file.write_text(json.dumps(result_payload, ensure_ascii=False), encoding="utf-8")

    init_core_db()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO topology_cache (cache_key, method, source_ref, artifact_dir, metrics_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                artifact_dir = excluded.artifact_dir,
                metrics_json = excluded.metrics_json
            """,
            (
                cache_key,
                method,
                source_ref,
                str(artifact_dir),
                json.dumps(result_payload.get("summary", {}), ensure_ascii=False),
                utcnow_iso(),
            ),
        )
    return result_file


def _resolve_matrix_and_labels(
    data_matrix: Optional[List[List[float]]],
    labels: Optional[List[str]],
    package_name: Optional[str],
    entity: str = "organizations",
) -> tuple[np.ndarray, List[str]]:
    if data_matrix is not None and len(data_matrix) >= 3:
        arr = np.asarray(data_matrix, dtype=np.float64)
        lbls = labels if labels and len(labels) == len(arr) else [f"Item_{i}" for i in range(len(arr))]
        return arr, lbls

    if package_name:
        import pandas as pd

        exports_dir = settings.resolve_path(settings.exports_dir)
        csv_dir = exports_dir / package_name / "csv_reports"
        candidates = list(csv_dir.glob(f"*{entity}*.csv")) if csv_dir.exists() else []
        if candidates:
            df = pd.read_csv(candidates[0])
            num_df = df.select_dtypes(include=["number"]).fillna(0.0)
            if len(num_df) >= 3 and num_df.shape[1] >= 2:
                name_col = "Name" if "Name" in df.columns else df.columns[0]
                return num_df.to_numpy(dtype=np.float64), df[name_col].astype(str).tolist()

    raise HTTPException(
        status_code=400,
        detail="Provide a valid data_matrix (>=3 rows) or an exported package_name with numeric entity CSV.",
    )


@router.get("/hardware")
def get_topology_hardware() -> Dict[str, Any]:
    """Reports detected compute acceleration level (CUDA vs CPU fallback)."""
    return knomap_engine.detect_hardware()


@router.post("/som")
def run_som_topology(req: SomRequest) -> Dict[str, Any]:
    """Queues or serves cached SOM training using knomap_engine.SOMSolver."""
    arr, lbls = _resolve_matrix_and_labels(req.data_matrix, req.labels, req.package_name, req.entity)
    cache_key = _compute_cache_key("som", req.model_dump())

    cached = _get_cached_result(cache_key)
    if cached is not None:
        return {"cached": True, "cache_key": cache_key, "status": "completed", "result": cached}

    def _run_som(_job_id: str, progress_cb) -> Dict[str, Any]:
        progress_cb(15, "Detectando hardware y normalizando matriz...")
        hw = knomap_engine.detect_hardware()
        mean = np.mean(arr, axis=0)
        std = np.where(np.std(arr, axis=0) == 0, 1.0, np.std(arr, axis=0))
        norm_data = (arr - mean) / std

        n_samples, n_dims = norm_data.shape
        side = max(3, int(math.ceil(math.sqrt(5.0 * math.sqrt(n_samples)))))
        rows = req.rows or side
        cols = req.cols or side
        epochs = req.epochs or knomap_engine.recommend_training_epochs(n_samples, rows * cols, method="batch")

        progress_cb(40, f"Entrenando SOM {rows}x{cols} ({epochs} épocas)...")
        solver = knomap_engine.SOMSolver(rows=rows, cols=cols, input_dim=n_dims, metric=req.metric)
        solver.initialize_weights(norm_data, init_type="pca" if n_dims >= 2 else "random")
        q_errors = solver.train_batch(norm_data, iterations=epochs)

        progress_cb(80, "Extrayendo U-Matrix y generando figura Plotly...")
        n_clusters = max(2, min(6, n_samples - 1))
        extracted = solver.extract_results(
            norm_data,
            labels=lbls,
            clustering_algorithm="kmeans",
            n_clusters=n_clusters,
        )
        plotly_fig = viz_adapter.build_som_umatrix_figure(
            hex_grid=extracted["hex_grid"],
            umatrix=extracted["umatrix"],
            clustering=extracted["clustering"],
            frequencies=extracted["frequencies"],
        )

        payload = {
            "cache_key": cache_key,
            "method": "som",
            "hardware": hw,
            "summary": {
                "rows": rows,
                "cols": cols,
                "epochs": epochs,
                "n_samples": n_samples,
                "final_quantization_error": float(q_errors[-1]) if q_errors else 0.0,
            },
            "som": extracted,
            "chart": plotly_fig,
        }
        result_file = _save_cached_result(cache_key, "som", req.package_name or "inline_matrix", payload)
        return {"result_path": str(result_file)}

    job_id = job_worker.submit_job(
        job_type="som",
        params={"cache_key": cache_key, "entity": req.entity, "package_name": req.package_name},
        handler=_run_som,
        owner_orcid=req.owner_orcid,
    )
    return {"cached": False, "cache_key": cache_key, "job_id": job_id, "status": "queued"}


@router.post("/umap")
def run_umap_topology(req: UmapRequest) -> Dict[str, Any]:
    """Queues or serves cached UMAP projection using knomap_engine.run_umap."""
    arr, lbls = _resolve_matrix_and_labels(req.data_matrix, req.labels, req.package_name)
    cache_key = _compute_cache_key("umap", req.model_dump())

    cached = _get_cached_result(cache_key)
    if cached is not None:
        return {"cached": True, "cache_key": cache_key, "status": "completed", "result": cached}

    def _run_umap_job(_job_id: str, progress_cb) -> Dict[str, Any]:
        progress_cb(20, "Ejecutando proyección UMAP...")
        hw = knomap_engine.detect_hardware()
        n_neighbors = min(req.n_neighbors, max(2, len(arr) - 1))
        coords, mode_desc = knomap_engine.run_umap(
            arr,
            fallback_level=hw.get("level", 3),
            n_components=req.n_components,
            n_neighbors=n_neighbors,
            min_dist=req.min_dist,
            metric=req.metric,
        )
        points = []
        for idx, pt in enumerate(coords):
            item = {"x": float(pt[0]), "y": float(pt[1]), "label": lbls[idx], "cluster": 0}
            if req.n_components == 3 and len(pt) >= 3:
                item["z"] = float(pt[2])
            points.append(item)

        payload = {
            "cache_key": cache_key,
            "method": "umap",
            "hardware": hw,
            "summary": {"n_samples": len(points), "mode": mode_desc, "n_components": req.n_components},
            "points": points,
            "chart": viz_adapter.build_umap_scatter_figure(points),
        }
        result_file = _save_cached_result(cache_key, "umap", req.package_name or "inline_matrix", payload)
        return {"result_path": str(result_file)}

    job_id = job_worker.submit_job(
        job_type="umap",
        params={"cache_key": cache_key, "mode": req.mode, "package_name": req.package_name},
        handler=_run_umap_job,
        owner_orcid=req.owner_orcid,
    )
    return {"cached": False, "cache_key": cache_key, "job_id": job_id, "status": "queued"}


@router.get("/jobs/{job_id}")
def get_topology_job(job_id: str) -> Dict[str, Any]:
    job = job_worker.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Topology job '{job_id}' not found.")
    return job


@router.get("/result/{cache_key}")
def get_topology_result(cache_key: str) -> Dict[str, Any]:
    result = _get_cached_result(cache_key)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Topology cache '{cache_key}' not found.")
    return result
