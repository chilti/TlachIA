"""
Phase 5 Playwright End-to-End Tests (tests/e2e/test_portal_e2e.py).

Covers the 4 E2E flows from PLAN_IMPLEMENTACION_DETALLADO.md Section 8:
1. Load 'unam' -> verify Dimensions 1-6 render -> click ODS 13 -> verify Dim 7 filters.
2. Switch to 'usp' -> verify Dimension 6 (SNII) is automatically hidden.
3. Open SOM/UMAP topology explorer on demand from Dimension 3 -> run real SOM -> verify Plotly.
4. Verify Dim 7 contextual Copilot handoff URL + TlachIA-Agentic MCP / Langfuse config
   (and optionally exercise live LibreChat + Langfuse when RUN_LIVE_AGENTIC_E2E=1).
"""
import os
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
import yaml
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
WORKSPACE_ROOT = REPO_ROOT.parent
BACKEND_DIR = REPO_ROOT / "backend"
SQL_DIR = REPO_ROOT / "sql"
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"
for p in (str(BACKEND_DIR), str(SQL_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.config import settings  # noqa: E402
from app.db.core_store import init_core_db, replace_snii_padron, upsert_tenant  # noqa: E402
from app.main import health_check  # noqa: E402
from app.routers import auth, benchmark, corpus, institutions, tenants, topology  # noqa: E402
from app.services.institution_service import institution_service  # noqa: E402
from seed_tenants_and_snii import SEED_TENANTS  # noqa: E402


class E2EClickHouseGateway:
    """Deterministic ClickHouse gateway for live React+FastAPI Playwright E2E tests."""

    def query_dicts(self, sql: str, parameters=None):
        params = parameters or {}
        if "GROUP BY doc_type" in sql:
            return [{"doc_type": "article", "doc_count": 120}, {"doc_type": "review", "doc_count": 15}]
        if "inst_annual_mv" in sql:
            return [
                {
                    "year": 2024,
                    "doc_count": 135,
                    "cits_sum": 1485,
                    "docs_cited_sum": 115,
                    "fwci_sum": 162.0,
                    "percentile_sum": 9450.0,
                    "top_10_sum": 27,
                    "top_1_sum": 5,
                    "oa_total_sum": 92,
                    "diamond_sum": 40,
                    "gold_sum": 22,
                    "hybrid_sum": 10,
                    "green_sum": 12,
                    "bronze_sum": 8,
                    "closed_sum": 43,
                    "doaj_sum": 54,
                    "cwts_core_sum": 95,
                    "intl_collab_sum": 52,
                    "domestic_collab_sum": 83,
                    "global_south_sum": 19,
                    "industry_sum": 4,
                    "apc_paid_usd_sum": 41000.0,
                    "apc_docs_count": 24,
                    "diamond_savings_usd_sum": 72000.0,
                    "retracted_sum": 0,
                    "paratext_sum": 1,
                }
            ]
        if "inst_topics_mv" in sql:
            return [
                {
                    "domain": "Physical Sciences",
                    "field": "Earth and Planetary Sciences",
                    "subfield": "Atmospheric Science",
                    "topic": "Urban Climate Resilience",
                    "doc_count": 55,
                    "cits_sum": 620,
                    "fwci_sum": 71.5,
                    "top_10_sum": 12,
                },
                {
                    "domain": "Life Sciences",
                    "field": "Agricultural and Biological Sciences",
                    "subfield": "Ecology",
                    "topic": "Biodiversity Conservation",
                    "doc_count": 40,
                    "cits_sum": 410,
                    "fwci_sum": 48.0,
                    "top_10_sum": 8,
                },
                {
                    "domain": "Health Sciences",
                    "field": "Medicine",
                    "subfield": "Public Health",
                    "topic": "Vector-Borne Epidemiology",
                    "doc_count": 40,
                    "cits_sum": 455,
                    "fwci_sum": 42.5,
                    "top_10_sum": 7,
                },
            ]
        if "inst_collab_mv" in sql:
            return [
                {"partner_type": "country", "partner_code": "US", "doc_count": 32, "cits_sum": 480, "fwci_sum": 44.8},
                {"partner_type": "country", "partner_code": "ES", "doc_count": 18, "cits_sum": 210, "fwci_sum": 21.6},
                {"partner_type": "institution", "partner_code": "https://ror.org/009eqmr18", "doc_count": 21, "cits_sum": 240, "fwci_sum": 25.2},
            ]
        if "inst_sdg_mv" in sql:
            return [
                {"sdg_id": "3", "doc_count": 34, "cits_sum": 390, "fwci_sum": 40.8, "top_10_sum": 7},
                {"sdg_id": "13", "doc_count": 29, "cits_sum": 410, "fwci_sum": 43.5, "top_10_sum": 9},
            ]
        if "count() AS total" in sql:
            return [{"total": 1}]
        if "FROM rag.works_flat" in sql:
            if params.get("sdg_id") == "13":
                return [
                    {
                        "id": "https://openalex.org/W9913",
                        "doi": "https://doi.org/10.1000/sdg13",
                        "title": "Climate Action in Megacities: UNAM Evidence",
                        "publication_year": 2024,
                        "type": "article",
                        "cited_by_count": 64,
                        "fwci": 2.45,
                        "oa_status": "diamond",
                        "topic": "Urban Climate Resilience",
                        "field": "Earth and Planetary Sciences",
                    }
                ]
            return [
                {
                    "id": "https://openalex.org/W9900",
                    "doi": "https://doi.org/10.1000/all",
                    "title": "General Institutional Research Output",
                    "publication_year": 2024,
                    "type": "article",
                    "cited_by_count": 22,
                    "fwci": 1.15,
                    "oa_status": "gold",
                    "topic": "Biodiversity Conservation",
                    "field": "Agricultural and Biological Sciences",
                }
            ]
        return []


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _launch_browser(pw):
    edge_path = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if edge_path.exists():
        return pw.chromium.launch(executable_path=str(edge_path), headless=True)
    return pw.chromium.launch(headless=True)


@pytest.fixture(scope="module")
def e2e_base_url(tmp_path_factory):
    assert FRONTEND_DIST.exists(), f"Missing built frontend dist at {FRONTEND_DIST}; run npm run build first."

    tmp_dir = tmp_path_factory.mktemp("tlachia_e2e")
    db_file = tmp_dir / "e2e_core.db"
    topo_dir = tmp_dir / "topo_cache"

    orig_vals = {
        "tlachia_core_db": settings.tlachia_core_db,
        "topology_cache_dir": settings.topology_cache_dir,
        "portal_mode": settings.portal_mode,
        "locked_tenant_slug": settings.locked_tenant_slug,
        "ch": institution_service.ch,
    }

    settings.tlachia_core_db = str(db_file)
    settings.topology_cache_dir = str(topo_dir)
    settings.portal_mode = "suite"
    settings.locked_tenant_slug = ""
    institution_service.ch = E2EClickHouseGateway()

    init_core_db(db_file)
    for t in SEED_TENANTS:
        upsert_tenant(t, db_path=db_file)
    replace_snii_padron(
        [
            {
                "year": 2025,
                "curp_hash": "e2e_snii_1",
                "full_name": "Investigador Prueba UNAM",
                "institution": "UNIVERSIDAD NACIONAL AUTONOMA DE MEXICO (UNAM)",
                "dependency": "SUBSISTEMA DE LA INVESTIGACION CIENTIFICA",
                "subdependency": "FACULTAD DE CIENCIAS",
                "snii_level": "3",
                "knowledge_area": "AREA I",
                "orcid": "0000-0001-2345-6789",
                "openalex_id": "https://openalex.org/A5000000001",
            }
        ],
        year=2025,
        db_path=db_file,
    )

    wrapper = FastAPI()
    for router_mod in (auth, tenants, institutions, benchmark, corpus, topology):
        wrapper.include_router(router_mod.router)
    wrapper.add_api_route("/api/v1/health", health_check, methods=["GET"])
    wrapper.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")

    port = _free_port()
    config = uvicorn.Config(wrapper, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 15.0
    ready = False
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/api/v1/health", timeout=1.0)
            if r.status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.1)
    if not ready:
        server.should_exit = True
        raise RuntimeError("E2E uvicorn server failed to become ready in time.")

    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        settings.tlachia_core_db = orig_vals["tlachia_core_db"]
        settings.topology_cache_dir = orig_vals["topology_cache_dir"]
        settings.portal_mode = orig_vals["portal_mode"]
        settings.locked_tenant_slug = orig_vals["locked_tenant_slug"]
        institution_service.ch = orig_vals["ch"]


def test_e2e_portal_flows(e2e_base_url):
    """Executes Phase 5 Playwright Flows 1-4 against real React build and FastAPI backend."""
    with sync_playwright() as pw:
        browser = _launch_browser(pw)
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page_errors = []
        failed_requests = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "response",
            lambda res: failed_requests.append(f"{res.status} {res.url}")
            if res.status >= 400 and "/api/" in res.url
            else None,
        )
        page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
        page.route("https://fonts.gstatic.com/**", lambda route: route.abort())
        try:
            # --- Flow 1: Load UNAM -> verify Dim 1-6 -> click ODS 13 -> filter Dim 7 ---
            page.goto(e2e_base_url, wait_until="domcontentloaded")
            try:
                page.locator("h1", has_text="Universidad Nacional Autónoma de México").wait_for(timeout=10000)
            except Exception as exc:
                raise AssertionError(
                    f"Page failed to render UNAM H1. page_errors={page_errors}, "
                    f"failed_requests={failed_requests}, body={page.locator('body').inner_text()[:800]}"
                ) from exc

            for dim_idx in range(1, 7):
                dim = page.locator(f"#dim-{dim_idx}")
                dim.wait_for(state="visible", timeout=10000)
                dim.scroll_into_view_if_needed()
                assert dim.is_visible(), f"Expected #dim-{dim_idx} to be visible for UNAM"

            page.locator("#dim-1").scroll_into_view_if_needed()
            page.locator("#dim-1 .kpi-value", has_text="135").wait_for(state="visible", timeout=10000)

            page.locator("#dim-6").scroll_into_view_if_needed()
            page.locator("#dim-6", has_text="Investigadores SNII").wait_for(state="visible", timeout=10000)

            page.locator("#dim-5").scroll_into_view_if_needed()
            ods13_tile = page.locator("#dim-5 button.sdg-tile", has_text="ODS 13")
            ods13_tile.wait_for(state="visible", timeout=10000)
            ods13_tile.click()

            page.locator("#dim-7 button", has_text="ODS 13 ×").wait_for(state="visible", timeout=10000)
            page.locator("#dim-7", has_text="Climate Action in Megacities: UNAM Evidence").wait_for(timeout=10000)

            # --- Flow 4 (Portal-to-Copilot handoff check while UNAM is active) ---
            copilot_link = page.locator("#dim-7 a", has_text="Profundizar en Copiloto TlachIA")
            copilot_href = copilot_link.get_attribute("href") or ""
            assert copilot_href.startswith("http://localhost:3080/?tenant=unam"), f"Unexpected Copilot URL: {copilot_href}"

            # --- Flow 2: Switch to USP -> verify Dim 6 (SNII) hides automatically ---
            page.locator("#tenant-select").select_option("usp")
            page.locator("h1", has_text="Universidade de São Paulo").wait_for(timeout=10000)
            page.locator("#dim-6").wait_for(state="detached", timeout=10000)
            assert page.locator("#dim-6").count() == 0

            # --- Flow 3: Open SOM/UMAP on demand from Dim 3 & render live Plotly chart ---
            page.locator("#dim-3 button", has_text="Explorar Topología SOM / UMAP").click()
            modal = page.locator(".modal-panel")
            modal.wait_for(state="visible", timeout=10000)
            assert "Explorador Topológico SOM / UMAP (USP)" in modal.inner_text()

            modal.locator("button", has_text="Ejecutar análisis").click()
            modal.locator(".js-plotly-plot").wait_for(state="visible", timeout=15000)
            assert modal.locator(".js-plotly-plot").count() >= 1

            modal.locator("button", has_text="Cerrar").click()
            modal.wait_for(state="detached", timeout=5000)
        finally:
            browser.close()

    # Validate TlachIA-Agentic Flow 4 contract (LibreChat MCP + Langfuse vars; live run optional)
    librechat_cfg = yaml.safe_load((WORKSPACE_ROOT / "TlachIA-Agentic" / "librechat.yaml").read_text(encoding="utf-8"))
    assert "sos_tlachiametrics" in librechat_cfg["mcpServers"]
    env_example = (WORKSPACE_ROOT / "TlachIA-Agentic" / ".env.example").read_text(encoding="utf-8")
    assert "LANGFUSE_BASE_URL=" in env_example
    assert "LANGFUSE_PUBLIC_KEY=" in env_example

    if os.getenv("RUN_LIVE_AGENTIC_E2E") == "1":
        librechat_url = os.getenv("LIBRECHAT_URL", "http://localhost:3080")
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            p = browser.new_page()
            p.goto(librechat_url, wait_until="domcontentloaded")
            assert p.title() != ""
            browser.close()
