"""
Phase 1 tests: core_store SQLite schema, tenant seeding, SNII summary calculations,
and ClickHouse SQL script builders (offline-safe).
"""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
SQL_DIR = REPO_ROOT / "sql"
for p in (str(BACKEND_DIR), str(SQL_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.db.core_store import (  # noqa: E402
    get_snii_summary,
    get_tenant,
    init_core_db,
    list_tenants,
    normalize_snii_level,
    normalize_text,
    replace_snii_padron,
    upsert_tenant,
)
import populate_inst_mvs  # noqa: E402
from seed_tenants_and_snii import SEED_TENANTS  # noqa: E402


def test_core_db_tenants_and_snii(tmp_path):
    db_file = tmp_path / "test_core.db"
    init_core_db(db_file)

    for tenant in SEED_TENANTS:
        upsert_tenant(tenant, db_path=db_file)

    tenants = list_tenants(active_only=False, db_path=db_file)
    assert len(tenants) == 5
    unam = get_tenant("unam", db_path=db_file)
    assert unam is not None
    assert unam["ror_id"] == "https://ror.org/01tmp8f25"
    assert unam["openalex_id"] == "https://openalex.org/I8961855"

    sample_snii = [
        {
            "year": 2026,
            "curp_hash": "hash1",
            "full_name": "Jiménez Andrade, José Luis",
            "institution": "Universidad Nacional Autónoma de México (UNAM)",
            "dependency": "Facultad de Ciencias",
            "subdependency": "Facultad de Ciencias",
            "snii_level": "Nivel II",
            "knowledge_area": "I. Físico-Matemáticas y Ciencias de la Tierra",
            "orcid": "0000-0003-3453-7159",
            "openalex_id": "https://openalex.org/A5000000001",
        },
        {
            "year": 2026,
            "curp_hash": "hash2",
            "full_name": "Pérez López, Ana",
            "institution": "UNIVERSIDAD NACIONAL AUTONOMA DE MEXICO (UNAM)",
            "dependency": "Instituto de Física",
            "subdependency": "Instituto de Física",
            "snii_level": "Candidato",
            "knowledge_area": "I. Físico-Matemáticas y Ciencias de la Tierra",
            "orcid": "",
            "openalex_id": "",
        },
    ]
    inserted = replace_snii_padron(sample_snii, year=2026, db_path=db_file)
    assert inserted == 2

    summary = get_snii_summary(unam["snii_match"], db_path=db_file)
    assert summary["total_researchers"] == 2
    assert summary["levels"] == {"2": 1, "C": 1}
    assert summary["orcid_coverage_pct"] == 50.0
    assert summary["openalex_coverage_pct"] == 50.0


def test_normalization_helpers():
    assert normalize_text("Facultad de Ciencias — México") == "FACULTAD DE CIENCIAS — MEXICO"
    assert normalize_snii_level("Investigador(a) Nacional Nivel III") == "3"
    assert normalize_snii_level("Emérito") == "E"
    assert normalize_snii_level("Candidatura") == "C"


def test_clickhouse_sql_builders():
    ddl_path = SQL_DIR / "materialized_views.sql"
    ddl = ddl_path.read_text(encoding="utf-8")
    statements = populate_inst_mvs.parse_ddl_statements(ddl)
    assert len(statements) == 4
    for tbl in ("inst_annual_mv", "inst_topics_mv", "inst_sdg_mv", "inst_collab_mv"):
        assert tbl in ddl
        sql = populate_inst_mvs.TABLE_BUILDERS[tbl.replace("inst_", "").replace("_mv", "")][1](2025, 4)
        assert "ARRAY JOIN arrayDistinct(institution_rors)" in sql
        assert "max_threads = 4" in sql
