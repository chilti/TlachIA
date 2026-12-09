"""
Phase 2 tests: Unified FastAPI endpoints for tenants, 7-dimension institution views,
PORTAL_MODE isolation, benchmark, WoS compilation, and real SOM training + cache hit.
"""
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
SQL_DIR = REPO_ROOT / "sql"
for p in (str(BACKEND_DIR), str(SQL_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.config import settings  # noqa: E402
from app.db.core_store import init_core_db, replace_snii_padron, upsert_tenant  # noqa: E402
from app.main import app  # noqa: E402
from app.services.institution_service import institution_service  # noqa: E402
from seed_tenants_and_snii import SEED_TENANTS  # noqa: E402


class FakeClickHouseGateway:
    """Deterministic ClickHouse gateway stub for offline endpoint verification."""

    def query_dicts(self, sql: str, parameters=None):
        if "GROUP BY doc_type" in sql:
            return [{"doc_type": "article", "doc_count": 100}, {"doc_type": "review", "doc_count": 10}]
        if "inst_annual_mv" in sql and "GROUP BY institution_ror, publication_year" in sql:
            return [
                {"institution_ror": ror, "year": 2024, "doc_count": 60, "fwci_sum": 72.0}
                for ror in (parameters or {}).get("rors", [])
            ]
        if "inst_annual_mv" in sql and "GROUP BY institution_ror" in sql:
            return [
                {
                    "institution_ror": ror,
                    "doc_count": 110,
                    "cits_sum": 1100,
                    "docs_cited_sum": 95,
                    "fwci_sum": 132.0,
                    "percentile_sum": 7700.0,
                    "top_10_sum": 22,
                    "top_1_sum": 4,
                    "oa_total_sum": 70,
                    "diamond_sum": 30,
                    "gold_sum": 20,
                    "hybrid_sum": 10,
                    "green_sum": 5,
                    "bronze_sum": 5,
                    "closed_sum": 40,
                    "doaj_sum": 45,
                    "cwts_core_sum": 80,
                    "intl_collab_sum": 44,
                    "domestic_collab_sum": 66,
                    "global_south_sum": 15,
                    "industry_sum": 3,
                    "apc_paid_usd_sum": 36000.0,
                    "apc_docs_count": 20,
                    "diamond_savings_usd_sum": 54000.0,
                    "retracted_sum": 0,
                    "paratext_sum": 1,
                }
                for ror in (parameters or {}).get("rors", [])
            ]
        if "inst_annual_mv" in sql:
            return [
                {
                    "year": 2024,
                    "doc_count": 110,
                    "cits_sum": 1100,
                    "docs_cited_sum": 95,
                    "fwci_sum": 132.0,
                    "percentile_sum": 7700.0,
                    "top_10_sum": 22,
                    "top_1_sum": 4,
                    "oa_total_sum": 70,
                    "diamond_sum": 30,
                    "gold_sum": 20,
                    "hybrid_sum": 10,
                    "green_sum": 5,
                    "bronze_sum": 5,
                    "closed_sum": 40,
                    "doaj_sum": 45,
                    "cwts_core_sum": 80,
                    "intl_collab_sum": 44,
                    "domestic_collab_sum": 66,
                    "global_south_sum": 15,
                    "industry_sum": 3,
                    "apc_paid_usd_sum": 36000.0,
                    "apc_docs_count": 20,
                    "diamond_savings_usd_sum": 54000.0,
                    "retracted_sum": 0,
                    "paratext_sum": 1,
                }
            ]
        if "inst_topics_mv" in sql:
            return [
                {
                    "domain": "Physical Sciences",
                    "field": "Physics and Astronomy",
                    "subfield": "Statistical and Nonlinear Physics",
                    "topic": "Complex Networks",
                    "doc_count": 80,
                    "cits_sum": 900,
                    "fwci_sum": 104.0,
                    "top_10_sum": 18,
                },
                {
                    "domain": "Life Sciences",
                    "field": "Agricultural and Biological Sciences",
                    "subfield": "Ecology",
                    "topic": "Biodiversity",
                    "doc_count": 30,
                    "cits_sum": 200,
                    "fwci_sum": 28.0,
                    "top_10_sum": 4,
                },
            ]
        if "inst_collab_mv" in sql:
            return [
                {"partner_type": "country", "partner_code": "US", "doc_count": 35, "cits_sum": 500, "fwci_sum": 49.0},
                {"partner_type": "institution", "partner_code": "https://ror.org/009eqmr18", "doc_count": 18, "cits_sum": 210, "fwci_sum": 23.4},
            ]
        if "inst_sdg_mv" in sql:
            return [{"sdg_id": "13", "doc_count": 25, "cits_sum": 320, "fwci_sum": 31.0, "top_10_sum": 6}]
        if "count() AS total" in sql:
            return [{"total": 1}]
        if "FROM rag.works_flat" in sql:
            return [
                {
                    "id": "https://openalex.org/W123456",
                    "doi": "https://doi.org/10.1000/test",
                    "title": "Complex Networks in Climate Science",
                    "publication_year": 2024,
                    "type": "article",
                    "cited_by_count": 42,
                    "fwci": 1.85,
                    "oa_status": "diamond",
                    "topic": "Complex Networks",
                    "field": "Physics and Astronomy",
                }
            ]
        return []


def _setup_isolated_env(tmp_path, monkeypatch):
    db_file = tmp_path / "phase2_core.db"
    topo_dir = tmp_path / "topo_cache"
    monkeypatch.setattr(settings, "tlachia_core_db", str(db_file))
    monkeypatch.setattr(settings, "topology_cache_dir", str(topo_dir))
    monkeypatch.setattr(settings, "portal_mode", "suite")
    monkeypatch.setattr(settings, "locked_tenant_slug", "")
    monkeypatch.setattr(institution_service, "ch", FakeClickHouseGateway())

    init_core_db(db_file)
    for t in SEED_TENANTS:
        upsert_tenant(t, db_path=db_file)

    replace_snii_padron(
        [
            {
                "year": 2026,
                "curp_hash": "h1",
                "full_name": "Doe, Jane",
                "institution": "UNIVERSIDAD NACIONAL AUTONOMA DE MEXICO (UNAM)",
                "dependency": "FACULTAD DE CIENCIAS",
                "subdependency": "FACULTAD DE CIENCIAS",
                "snii_level": "Nivel II",
                "knowledge_area": "I. Fisico-Matematicas",
                "orcid": "0000-0001-0000-0001",
                "openalex_id": "https://openalex.org/A1",
            }
        ],
        year=2026,
        db_path=db_file,
    )


def test_seven_dimensions_and_benchmark(tmp_path, monkeypatch):
    _setup_isolated_env(tmp_path, monkeypatch)
    client = TestClient(app)

    tenants_res = client.get("/api/v1/tenants")
    assert tenants_res.status_code == 200
    assert len(tenants_res.json()["tenants"]) == 5

    overview = client.get("/api/v1/institutions/unam/overview?year_from=2020&year_to=2025")
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["kpis"]["num_documents"] == 110
    assert ov["kpis"]["fwci_avg"] == 1.2
    assert "timeseries" in ov["charts"]
    assert "oa_donut" in ov["charts"]

    themes = client.get("/api/v1/institutions/unam/themes")
    assert themes.status_code == 200
    assert themes.json()["gini_index"] > 0

    collab = client.get("/api/v1/institutions/unam/collaboration")
    assert collab.status_code == 200
    assert collab.json()["countries"][0]["code"] == "US"

    sdgs = client.get("/api/v1/institutions/unam/sdgs")
    assert sdgs.status_code == 200
    assert sdgs.json()["sdgs"][0]["sdg_id"] == "13"

    snii_unam = client.get("/api/v1/institutions/unam/snii-preview")
    assert snii_unam.status_code == 200
    assert snii_unam.json()["enabled"] is True
    assert snii_unam.json()["total_researchers"] == 1

    snii_usp = client.get("/api/v1/institutions/usp/snii-preview")
    assert snii_usp.status_code == 200
    assert snii_usp.json()["enabled"] is False

    works = client.get("/api/v1/institutions/unam/works?sdg_id=13")
    assert works.status_code == 200
    assert works.json()["total"] == 1

    bench = client.post(
        "/api/v1/benchmark/compare",
        json={
            "rors": [
                "https://ror.org/01tmp8f25",
                "https://ror.org/009eqmr18",
                "https://ror.org/02kta5139",
            ],
            "year_from": 2020,
            "year_to": 2025,
        },
    )
    assert bench.status_code == 200
    assert len(bench.json()["comparison"]) == 3
    assert bench.json()["chart"] is not None


def test_institutional_portal_lock_mode(tmp_path, monkeypatch):
    _setup_isolated_env(tmp_path, monkeypatch)
    monkeypatch.setattr(settings, "portal_mode", "institutional")
    monkeypatch.setattr(settings, "locked_tenant_slug", "unam")
    client = TestClient(app)

    res = client.get("/api/v1/tenants")
    assert res.status_code == 200
    slugs = {t["slug"] for t in res.json()["tenants"]}
    assert slugs == {"unam", "unam-fciencias"}

    assert client.get("/api/v1/institutions/unam-fciencias/overview").status_code == 200
    assert client.get("/api/v1/institutions/uam/overview").status_code == 403


def test_compile_wos_and_som_topology_cache(tmp_path, monkeypatch):
    _setup_isolated_env(tmp_path, monkeypatch)
    client = TestClient(app)

    wos = client.post("/api/v1/corpus/compile-wos", json={"query": 'TS=("complex networks") AND PY=(2020-2025)'})
    assert wos.status_code == 200
    assert wos.json()["valid"] is True
    assert "complex networks" in wos.json()["sql_where"].lower()

    payload = {
        "source_type": "package",
        "entity": "organizations",
        "rows": 3,
        "cols": 3,
        "epochs": 10,
        "data_matrix": [
            [1.0, 2.0, 3.0],
            [1.2, 2.1, 2.9],
            [5.0, 4.0, 1.0],
            [5.2, 4.1, 1.1],
            [9.0, 1.0, 5.0],
        ],
        "labels": ["UNAM", "UAM", "CINVESTAV", "IPN", "USP"],
    }
    first = client.post("/api/v1/topology/som", json=payload)
    assert first.status_code == 200
    body = first.json()
    assert body["cached"] is False
    job_id = body["job_id"]
    cache_key = body["cache_key"]

    for _ in range(40):
        status = client.get(f"/api/v1/topology/jobs/{job_id}").json()
        if status["status"] in ("completed", "failed"):
            break
        time.sleep(0.1)
    assert status["status"] == "completed"

    second = client.post("/api/v1/topology/som", json=payload)
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert second.json()["cache_key"] == cache_key
    assert "data" in second.json()["result"]["chart"]
