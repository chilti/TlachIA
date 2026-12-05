"""
Phase 0 smoke test: verifies editable installs of openalex_indicators_engine,
knomap_engine, and TlachIA backend health check without requiring live ClickHouse.
"""
import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def test_editable_engines_import():
    from openalex_indicators_engine import TlachIAMetricsEngine
    from openalex_indicators_engine.core.wos_parser import compile_wos_query
    import knomap_engine

    assert TlachIAMetricsEngine is not None
    assert callable(compile_wos_query)
    assert hasattr(knomap_engine, "SOMSolver")
    assert hasattr(knomap_engine, "detect_hardware")


def test_backend_health():
    from app.main import health_check

    payload = asyncio.run(health_check())
    assert payload["status"] == "ok"
    assert payload["engines"]["openalex_indicators_engine"] == "available"
    assert payload["engines"]["knomap_engine"] == "available"
    return payload


if __name__ == "__main__":
    test_editable_engines_import()
    res = test_backend_health()
    print("Phase 0 smoke test PASSED:", res)
