"""
Phase 4 tests: sos-mcp-services global tools, tlachiametrics MCP tools,
session-isolated report routes, and TlachIA-Agentic YAML/Compose portability.
"""
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = REPO_ROOT.parent
SOS_DIR = WORKSPACE_ROOT / "sos-mcp-services"
AGENTIC_DIR = WORKSPACE_ROOT / "TlachIA-Agentic"

if str(SOS_DIR) not in sys.path:
    sys.path.insert(0, str(SOS_DIR))


def test_global_tools_and_tlachiametrics_tools(tmp_path, monkeypatch):
    from services.openalex.tools import global_tools
    from services.tlachiametrics import tools as tm_tools

    captured = []

    def fake_execute(sql, **_kwargs):
        captured.append(sql)
        return {"status": "success", "data": [{"ok": 1}]}

    monkeypatch.setattr(global_tools, "execute_safe_query", fake_execute)
    monkeypatch.setattr(tm_tools, "execute_safe_query", fake_execute)

    res = global_tools.openalex_global_search_works(
        query="quantum",
        institution_ror="01tmp8f25",
        country_code="MX",
        limit=10,
    )
    assert res["status"] == "success"
    assert "https://ror.org/01tmp8f25" in captured[-1]
    assert "LIMIT 10" in captured[-1]

    agg = global_tools.openalex_global_aggregate(group_by="country_code")
    assert agg["status"] == "success"
    assert "rag.cube_countries_yearly" in captured[-1]

    bench = tm_tools.tlachia_benchmark_institutions(["01tmp8f25", "009eqmr18"])
    assert bench["status"] == "success"
    assert "rag.inst_annual_mv" in captured[-1]

    pkg_dir = tmp_path / "DemoPkg" / "csv_reports"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "Organizations_Full.csv").write_text("Name,Documents\nUNAM,100\n", encoding="utf-8")
    monkeypatch.setenv("EXPORTS_DIR", str(tmp_path))

    tbl = tm_tools.tlachia_get_summary_table("DemoPkg", entity="organizations")
    assert tbl["status"] == "success"
    assert tbl["rows"][0]["Name"] == "UNAM"


def test_security_cleanups_and_agentic_configs():
    cfg_text = (SOS_DIR / "shared" / "config.py").read_text(encoding="utf-8")
    assert "$$B3tt3r" not in cfg_text

    knomap_mcp = (SOS_DIR / "services" / "knomap" / "mcp_server.py").read_text(encoding="utf-8")
    assert "jlja" not in knomap_mcp
    assert "/home/labsom" not in knomap_mcp

    oa_mcp = (SOS_DIR / "services" / "openalex" / "mcp_server.py").read_text(encoding="utf-8")
    assert "/reports/{session_or_user_id}/{filename:path}" in oa_mcp

    librechat_yaml = (AGENTIC_DIR / "librechat.yaml").read_text(encoding="utf-8")
    assert "sos_tlachiametrics" in librechat_yaml
    assert "http://host.docker.internal:8018/sse" in librechat_yaml

    ch_compose = (AGENTIC_DIR / "clickhouse-mcp-compose.yml").read_text(encoding="utf-8")
    assert 'CLICKHOUSE_READONLY: "1"' in ch_compose
    assert "max_execution_time=30" in ch_compose
