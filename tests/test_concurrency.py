"""
Phase 5 tests: Concurrency & Resilience Suite (tests/test_concurrency.py).

Fires 4 simultaneous requests to /api/v1/topology/som and 4 simultaneous requests to
/api/v1/corpus/jobs, verifying that GovernedJobWorker queues jobs safely in tlachia_core.db
and strictly enforces semaphores (max 2 pushdown, max 1 GPU) without MEMORY_LIMIT_EXCEEDED
or CUDA OOM.
"""
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import knomap_engine
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402
from app.db.core_store import init_core_db  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import corpus as corpus_router  # noqa: E402
from app.services.job_worker import job_worker  # noqa: E402


def _poll_until_done(client: TestClient, url: str, timeout_s: float = 15.0) -> dict:
    deadline = time.time() + timeout_s
    last = {}
    while time.time() < deadline:
        resp = client.get(url)
        assert resp.status_code == 200
        last = resp.json()
        if last["status"] in ("completed", "failed"):
            return last
        time.sleep(0.03)
    raise TimeoutError(f"Job at {url} did not finish within {timeout_s}s: {last}")


def test_four_simultaneous_som_and_corpus_jobs_respect_semaphores(tmp_path, monkeypatch):
    """Dispatches 4 SOM + 4 pushdown jobs concurrently and enforces GPU<=1, pushdown<=2."""
    db_file = tmp_path / "concurrency_core.db"
    topo_dir = tmp_path / "topo_cache"
    exports_dir = tmp_path / "exports"
    monkeypatch.setattr(settings, "tlachia_core_db", str(db_file))
    monkeypatch.setattr(settings, "topology_cache_dir", str(topo_dir))
    monkeypatch.setattr(settings, "exports_dir", str(exports_dir))
    init_core_db(db_file)

    lock = threading.Lock()
    counters = {
        "gpu_active": 0,
        "gpu_peak": 0,
        "gpu_total": 0,
        "pushdown_active": 0,
        "pushdown_peak": 0,
        "pushdown_total": 0,
    }

    orig_train_batch = knomap_engine.SOMSolver.train_batch

    def tracked_train_batch(self, data, iterations=100, *args, **kwargs):
        with lock:
            counters["gpu_active"] += 1
            counters["gpu_total"] += 1
            counters["gpu_peak"] = max(counters["gpu_peak"], counters["gpu_active"])
        try:
            time.sleep(0.06)
            return orig_train_batch(self, data, iterations=iterations, *args, **kwargs)
        finally:
            with lock:
                counters["gpu_active"] -= 1

    monkeypatch.setattr(knomap_engine.SOMSolver, "train_batch", tracked_train_batch)

    class StubMetricsEngine:
        def process_and_export_package(
            self,
            package_name,
            output_dir,
            progress_callback=None,
            **kwargs,
        ):
            with lock:
                counters["pushdown_active"] += 1
                counters["pushdown_total"] += 1
                counters["pushdown_peak"] = max(counters["pushdown_peak"], counters["pushdown_active"])
            try:
                if progress_callback:
                    progress_callback(45, "Agregando cubo en ClickHouse...")
                time.sleep(0.08)
                out_dir = Path(output_dir)
                out_dir.mkdir(parents=True, exist_ok=True)
                zip_path = out_dir / f"{package_name}.zip"
                zip_path.write_bytes(b"PK-stub")
                return {"zip_path": str(zip_path)}
            finally:
                with lock:
                    counters["pushdown_active"] -= 1

    monkeypatch.setattr(corpus_router, "TlachIAMetricsEngine", StubMetricsEngine)

    client = TestClient(app)

    def submit_som(idx: int) -> dict:
        matrix = [
            [10.0 + idx, 2.0 + idx * 0.2, 5.0, 1.0],
            [20.0 + idx, 4.0 + idx * 0.2, 8.0, 2.0],
            [35.0 + idx, 6.0, 12.0, 3.0],
            [50.0 + idx, 8.0, 18.0, 4.0],
            [65.0 + idx, 10.0, 22.0, 5.0],
        ]
        r = client.post(
            "/api/v1/topology/som",
            json={
                "package_name": f"pkg_som_{idx}",
                "rows": 3,
                "cols": 3,
                "epochs": 8,
                "data_matrix": matrix,
                "labels": [f"Org_{idx}_{j}" for j in range(5)],
            },
        )
        assert r.status_code == 200
        return r.json()

    def submit_corpus(idx: int) -> dict:
        r = client.post(
            "/api/v1/corpus/jobs",
            json={
                "package_name": f"pkg_push_{idx}",
                "wos_query": f'TS=("climate{idx}") AND PY=(2021-2025)',
                "selected_entities": ["corpus", "organizations"],
                "periods": [[2021, 2025]],
            },
        )
        assert r.status_code == 200
        return r.json()

    with ThreadPoolExecutor(max_workers=8) as pool:
        som_futures = [pool.submit(submit_som, i) for i in range(4)]
        corpus_futures = [pool.submit(submit_corpus, i) for i in range(4)]
        som_submissions = [f.result() for f in som_futures]
        corpus_submissions = [f.result() for f in corpus_futures]

    for sub in som_submissions:
        assert sub["cached"] is False
        assert sub["status"] == "queued"
        final = _poll_until_done(client, f"/api/v1/topology/jobs/{sub['job_id']}")
        assert final["status"] == "completed", final.get("error_message")
        assert final["progress"] == 100
        assert Path(final["result_path"]).exists()

    for sub in corpus_submissions:
        assert sub["status"] == "queued"
        final = _poll_until_done(client, f"/api/v1/corpus/jobs/{sub['job_id']}")
        assert final["status"] == "completed", final.get("error_message")
        assert final["progress"] == 100
        assert Path(final["result_path"]).exists()

    assert counters["gpu_total"] == 4
    assert counters["pushdown_total"] == 4
    assert counters["gpu_peak"] <= settings.max_concurrent_gpu_jobs == 1
    assert counters["pushdown_peak"] <= settings.max_concurrent_pushdown_jobs == 2


def test_failed_job_releases_semaphore_and_records_error(tmp_path, monkeypatch):
    """Ensures a transient job exception marks 'failed' cleanly and never starves subsequent jobs."""
    db_file = tmp_path / "resilience_core.db"
    monkeypatch.setattr(settings, "tlachia_core_db", str(db_file))
    init_core_db(db_file)

    def failing_handler(_job_id, _progress_cb):
        raise RuntimeError("Simulated ClickHouse MEMORY_LIMIT_EXCEEDED guard")

    def healthy_handler(_job_id, progress_cb):
        progress_cb(100, "OK")
        return {"result_path": "ok.zip"}

    bad_id = job_worker.submit_job("som", {"case": "fail"}, failing_handler)
    good_id = job_worker.submit_job("som", {"case": "ok"}, healthy_handler)

    client = TestClient(app)
    bad = _poll_until_done(client, f"/api/v1/topology/jobs/{bad_id}")
    good = _poll_until_done(client, f"/api/v1/topology/jobs/{good_id}")

    assert bad["status"] == "failed"
    assert "MEMORY_LIMIT_EXCEEDED" in (bad["error_message"] or "")
    assert good["status"] == "completed"
    assert good["result_path"] == "ok.zip"
