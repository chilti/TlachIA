"""
Phase 5 tests: Mathematical Parity Suite (tests/test_parity.py).

Verifies that KPIs returned by GET /api/v1/institutions/{slug}/overview and
POST /api/v1/benchmark/compare match those computed by openalex_indicators_engine
(calculate_summary_indicators and CorpusAggregator, used by TlachIAMetricsEngine)
over the exact same set of publications for at least 2 institutions (unam, uam).
"""
import argparse
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from fastapi.testclient import TestClient
from openalex_indicators_engine.aggregators.corpus_aggregator import CorpusAggregator
from openalex_indicators_engine.core.metrics_base import (
    GLOBAL_SOUTH_COUNTRIES,
    calculate_summary_indicators,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
SQL_DIR = REPO_ROOT / "sql"
for p in (str(BACKEND_DIR), str(SQL_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.config import settings  # noqa: E402
from app.db.clickhouse import normalize_ror  # noqa: E402
from app.db.core_store import init_core_db, upsert_tenant  # noqa: E402
from app.main import app  # noqa: E402
from app.services.institution_service import institution_service  # noqa: E402
from seed_tenants_and_snii import SEED_TENANTS  # noqa: E402


def _unam_sample_works() -> List[Dict[str, Any]]:
    return [
        {
            "id": "https://openalex.org/W1001",
            "publication_year": 2021,
            "type": "article",
            "cited_by_count": 45,
            "fwci": 2.40,
            "percentile": 99.4,
            "is_top_10": 1,
            "is_top_1": 1,
            "is_oa": 1,
            "oa_status": "diamond",
            "is_doaj_indexed": 1,
            "is_core_journal": 1,
            "all_country_codes": ["MX", "BR"],
            "institution_types": ["education"],
            "apc_paid_usd": 0.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W1002",
            "publication_year": 2022,
            "type": "article",
            "cited_by_count": 18,
            "fwci": 1.35,
            "percentile": 92.0,
            "is_top_10": 1,
            "is_top_1": 0,
            "is_oa": 1,
            "oa_status": "gold",
            "is_doaj_indexed": 1,
            "is_core_journal": 1,
            "all_country_codes": ["MX", "US"],
            "institution_types": ["education", "company"],
            "apc_paid_usd": 2200.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W1003",
            "publication_year": 2023,
            "type": "review",
            "cited_by_count": 10,
            "fwci": 1.10,
            "percentile": 78.5,
            "is_top_10": 0,
            "is_top_1": 0,
            "is_oa": 1,
            "oa_status": "hybrid",
            "is_doaj_indexed": 0,
            "is_core_journal": 1,
            "all_country_codes": ["MX"],
            "institution_types": ["education"],
            "apc_paid_usd": 3100.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W1004",
            "publication_year": 2023,
            "type": "article",
            "cited_by_count": 4,
            "fwci": 0.85,
            "percentile": 55.0,
            "is_top_10": 0,
            "is_top_1": 0,
            "is_oa": 1,
            "oa_status": "green",
            "is_doaj_indexed": 0,
            "is_core_journal": 0,
            "all_country_codes": ["MX", "CL", "CO"],
            "institution_types": ["education", "facility"],
            "apc_paid_usd": 0.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W1005",
            "publication_year": 2024,
            "type": "article",
            "cited_by_count": 2,
            "fwci": 0.60,
            "percentile": 41.0,
            "is_top_10": 0,
            "is_top_1": 0,
            "is_oa": 1,
            "oa_status": "bronze",
            "is_doaj_indexed": 0,
            "is_core_journal": 1,
            "all_country_codes": ["MX"],
            "institution_types": ["education"],
            "apc_paid_usd": 0.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W1006",
            "publication_year": 2025,
            "type": "article",
            "cited_by_count": 0,
            "fwci": 0.0,
            "percentile": 12.0,
            "is_top_10": 0,
            "is_top_1": 0,
            "is_oa": 0,
            "oa_status": "closed",
            "is_doaj_indexed": 0,
            "is_core_journal": 0,
            "all_country_codes": ["MX"],
            "institution_types": ["education"],
            "apc_paid_usd": 0.0,
            "is_retracted": 1,
            "is_paratext": 0,
        },
    ]


def _uam_sample_works() -> List[Dict[str, Any]]:
    return [
        {
            "id": "https://openalex.org/W2001",
            "publication_year": 2021,
            "type": "article",
            "cited_by_count": 25,
            "fwci": 1.90,
            "percentile": 95.0,
            "is_top_10": 1,
            "is_top_1": 0,
            "is_oa": 1,
            "oa_status": "diamond",
            "is_doaj_indexed": 1,
            "is_core_journal": 1,
            "all_country_codes": ["MX"],
            "institution_types": ["education"],
            "apc_paid_usd": 0.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W2002",
            "publication_year": 2022,
            "type": "article",
            "cited_by_count": 12,
            "fwci": 1.25,
            "percentile": 84.0,
            "is_top_10": 0,
            "is_top_1": 0,
            "is_oa": 1,
            "oa_status": "diamond",
            "is_doaj_indexed": 1,
            "is_core_journal": 0,
            "all_country_codes": ["MX", "AR"],
            "institution_types": ["education"],
            "apc_paid_usd": 0.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W2003",
            "publication_year": 2024,
            "type": "article",
            "cited_by_count": 7,
            "fwci": 1.05,
            "percentile": 68.0,
            "is_top_10": 0,
            "is_top_1": 0,
            "is_oa": 1,
            "oa_status": "gold",
            "is_doaj_indexed": 1,
            "is_core_journal": 1,
            "all_country_codes": ["MX", "ES"],
            "institution_types": ["education", "company"],
            "apc_paid_usd": 1650.0,
            "is_retracted": 0,
            "is_paratext": 0,
        },
        {
            "id": "https://openalex.org/W2004",
            "publication_year": 2025,
            "type": "article",
            "cited_by_count": 0,
            "fwci": 0.0,
            "percentile": 20.0,
            "is_top_10": 0,
            "is_top_1": 0,
            "is_oa": 0,
            "oa_status": "closed",
            "is_doaj_indexed": 0,
            "is_core_journal": 0,
            "all_country_codes": ["MX"],
            "institution_types": ["education"],
            "apc_paid_usd": 0.0,
            "is_retracted": 0,
            "is_paratext": 1,
        },
    ]


def _works_to_inst_annual_rows(ror: str, works: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aggregates raw works using the exact logic in sql/populate_inst_mvs.py."""
    buckets: Dict[tuple, Dict[str, Any]] = {}
    for w in works:
        yr = int(w["publication_year"])
        dtype = w.get("type") or "unknown"
        key = (ror, yr, dtype)
        if key not in buckets:
            buckets[key] = {
                "institution_ror": ror,
                "year": yr,
                "doc_type": dtype,
                "doc_count": 0,
                "cits_sum": 0,
                "docs_cited_sum": 0,
                "fwci_sum": 0.0,
                "percentile_sum": 0.0,
                "top_10_sum": 0,
                "top_1_sum": 0,
                "oa_total_sum": 0,
                "diamond_sum": 0,
                "gold_sum": 0,
                "hybrid_sum": 0,
                "green_sum": 0,
                "bronze_sum": 0,
                "closed_sum": 0,
                "doaj_sum": 0,
                "cwts_core_sum": 0,
                "intl_collab_sum": 0,
                "domestic_collab_sum": 0,
                "global_south_sum": 0,
                "industry_sum": 0,
                "apc_paid_usd_sum": 0.0,
                "apc_docs_count": 0,
                "diamond_savings_usd_sum": 0.0,
                "retracted_sum": 0,
                "paratext_sum": 0,
            }
        b = buckets[key]
        cits = int(w.get("cited_by_count") or 0)
        fwci = float(w.get("fwci") or 0.0)
        perc = float(w.get("percentile") or 0.0)
        oa_status = str(w.get("oa_status") or "").lower()
        codes = [c for c in (w.get("all_country_codes") or []) if c]
        inst_types = [str(t).lower() for t in (w.get("institution_types") or [])]
        apc_paid = float(w.get("apc_paid_usd") or 0.0)

        b["doc_count"] += 1
        b["cits_sum"] += cits
        b["docs_cited_sum"] += 1 if cits > 0 else 0
        b["fwci_sum"] += fwci
        b["percentile_sum"] += perc
        b["top_10_sum"] += 1 if (w.get("is_top_10") == 1 or perc >= 90.0) else 0
        b["top_1_sum"] += 1 if (w.get("is_top_1") == 1 or perc >= 99.0) else 0
        is_oa = w.get("is_oa") == 1 or oa_status in ("gold", "diamond", "green", "hybrid", "bronze")
        b["oa_total_sum"] += 1 if is_oa else 0
        if oa_status in ("diamond", "gold", "hybrid", "green", "bronze", "closed"):
            b[f"{oa_status}_sum"] += 1
        b["doaj_sum"] += 1 if w.get("is_doaj_indexed") == 1 else 0
        b["cwts_core_sum"] += 1 if w.get("is_core_journal") == 1 else 0
        if len(codes) > 1:
            b["intl_collab_sum"] += 1
            if all(c in GLOBAL_SOUTH_COUNTRIES for c in codes):
                b["global_south_sum"] += 1
        else:
            b["domestic_collab_sum"] += 1
        if any("company" in t for t in inst_types):
            b["industry_sum"] += 1
        b["apc_paid_usd_sum"] += apc_paid
        b["apc_docs_count"] += 1 if apc_paid > 0 else 0
        if oa_status == "diamond":
            b["diamond_savings_usd_sum"] += 1800.0
        b["retracted_sum"] += 1 if w.get("is_retracted") == 1 else 0
        b["paratext_sum"] += 1 if w.get("is_paratext") == 1 else 0

    return list(buckets.values())


class ParityClickHouseGateway:
    """In-memory ClickHouse gateway backed by exact pre-aggregated MV rows from sample corpora."""

    def __init__(self, ror_to_works: Dict[str, List[Dict[str, Any]]]) -> None:
        self.annual_rows: List[Dict[str, Any]] = []
        for ror, works in ror_to_works.items():
            self.annual_rows.extend(_works_to_inst_annual_rows(normalize_ror(ror), works))

    def query_dicts(self, sql: str, parameters=None) -> List[Dict[str, Any]]:
        params = parameters or {}
        y_from = int(params.get("y_from", 1900))
        y_to = int(params.get("y_to", 2100))

        if "GROUP BY doc_type" in sql:
            ror = params["ror"]
            counts: Dict[str, int] = defaultdict(int)
            for row in self.annual_rows:
                if row["institution_ror"] == ror and y_from <= row["year"] <= y_to:
                    counts[row["doc_type"]] += row["doc_count"]
            return [{"doc_type": k, "doc_count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]

        if "GROUP BY institution_ror, publication_year" in sql:
            rors = set(params.get("rors", []))
            by_ry: Dict[tuple, Dict[str, Any]] = {}
            for row in self.annual_rows:
                if row["institution_ror"] in rors and y_from <= row["year"] <= y_to:
                    key = (row["institution_ror"], row["year"])
                    if key not in by_ry:
                        by_ry[key] = {"institution_ror": key[0], "year": key[1], "doc_count": 0, "fwci_sum": 0.0}
                    by_ry[key]["doc_count"] += row["doc_count"]
                    by_ry[key]["fwci_sum"] += row["fwci_sum"]
            return sorted(by_ry.values(), key=lambda r: (r["institution_ror"], r["year"]))

        if "GROUP BY institution_ror" in sql:
            rors = set(params.get("rors", []))
            by_ror: Dict[str, Dict[str, Any]] = {}
            for row in self.annual_rows:
                ror = row["institution_ror"]
                if ror in rors and y_from <= row["year"] <= y_to:
                    if ror not in by_ror:
                        by_ror[ror] = {k: 0 if isinstance(v, int) else 0.0 for k, v in row.items() if k not in ("institution_ror", "year", "doc_type")}
                        by_ror[ror]["institution_ror"] = ror
                    for k, v in row.items():
                        if k not in ("institution_ror", "year", "doc_type"):
                            by_ror[ror][k] += v
            return list(by_ror.values())

        if "inst_annual_mv" in sql:
            ror = params["ror"]
            by_year: Dict[int, Dict[str, Any]] = {}
            for row in self.annual_rows:
                if row["institution_ror"] == ror and y_from <= row["year"] <= y_to:
                    yr = row["year"]
                    if yr not in by_year:
                        by_year[yr] = {k: 0 if isinstance(v, int) else 0.0 for k, v in row.items() if k not in ("institution_ror", "year", "doc_type")}
                        by_year[yr]["year"] = yr
                    for k, v in row.items():
                        if k not in ("institution_ror", "year", "doc_type"):
                            by_year[yr][k] += v
            return [by_year[y] for y in sorted(by_year)]

        return []


def test_overview_and_engine_mathematical_parity(tmp_path, monkeypatch):
    """
    Contrasts GET /api/v1/institutions/{slug}/overview against openalex_indicators_engine
    (calculate_summary_indicators & CorpusAggregator) for both 'unam' and 'uam'.
    """
    db_file = tmp_path / "parity_core.db"
    monkeypatch.setattr(settings, "tlachia_core_db", str(db_file))
    monkeypatch.setattr(settings, "portal_mode", "suite")
    monkeypatch.setattr(settings, "locked_tenant_slug", "")
    init_core_db(db_file)
    for t in SEED_TENANTS:
        upsert_tenant(t, db_path=db_file)

    corpora_by_slug = {
        "unam": ("https://ror.org/01tmp8f25", _unam_sample_works()),
        "uam": ("https://ror.org/02kta5139", _uam_sample_works()),
    }
    gateway = ParityClickHouseGateway({ror: works for ror, works in corpora_by_slug.values()})
    monkeypatch.setattr(institution_service, "ch", gateway)

    client = TestClient(app)
    int_keys = ["num_documents", "times_cited", "docs_top_10", "docs_top_1"]
    float_keys = [
        ("cites_per_doc", 0.06),
        ("pct_docs_cited", 0.06),
        ("fwci_avg", 0.015),
        ("avg_percentile", 0.1),
        ("pct_top_10", 0.06),
        ("pct_top_1", 0.06),
        ("pct_oa_total", 0.06),
        ("pct_oa_diamond", 0.06),
        ("pct_oa_gold", 0.06),
        ("pct_oa_hybrid", 0.06),
        ("pct_oa_green", 0.06),
        ("pct_oa_bronze", 0.06),
        ("pct_oa_closed", 0.06),
        ("pct_doaj", 0.06),
        ("pct_cwts_core", 0.06),
        ("pct_international", 0.06),
        ("pct_domestic", 0.06),
        ("pct_global_south", 0.06),
        ("pct_industry", 0.06),
        ("estimated_apc_paid_usd", 0.05),
        ("avg_apc_per_doc_usd", 0.05),
        ("estimated_diamond_savings_usd", 0.05),
        ("pct_retracted", 0.06),
        ("pct_paratext", 0.06),
    ]

    api_kpis_by_slug = {}
    for slug, (_ror, works) in corpora_by_slug.items():
        resp = client.get(f"/api/v1/institutions/{slug}/overview", params={"year_from": 2021, "year_to": 2025})
        assert resp.status_code == 200
        overview = resp.json()
        api_kpis = overview["kpis"]
        api_kpis_by_slug[slug] = api_kpis

        df = pd.DataFrame(works)
        engine_kpis = calculate_summary_indicators(df, entity_name=slug)
        agg_df = CorpusAggregator(corpus_label=slug).aggregate_full(df)
        assert len(agg_df) == 1

        for key in int_keys:
            assert int(api_kpis[key]) == int(engine_kpis[key]), f"{slug} mismatch on {key}"

        for key, tol in float_keys:
            assert math.isclose(
                float(api_kpis[key]), float(engine_kpis[key]), abs_tol=tol
            ), f"{slug} mismatch on {key}: api={api_kpis[key]} vs engine={engine_kpis[key]}"

        # Verify CorpusAggregator formatted row matches key metrics as well
        assert int(agg_df["Documents"].iloc[0]) == api_kpis["num_documents"]
        assert int(agg_df["Times Cited"].iloc[0]) == api_kpis["times_cited"]
        assert math.isclose(
            float(agg_df["Field-Weighted Citation Impact (FWCI)"].iloc[0]),
            float(api_kpis["fwci_avg"]),
            abs_tol=0.015,
        )

        # Annual series consistency
        assert sum(item["num_documents"] for item in overview["annual_series"]) == api_kpis["num_documents"]
        assert sum(item["times_cited"] for item in overview["annual_series"]) == api_kpis["times_cited"]

    # Benchmark endpoint must return exact same KPIs for UNAM and UAM
    bench = client.post(
        "/api/v1/benchmark/compare",
        json={
            "rors": ["https://ror.org/01tmp8f25", "https://ror.org/02kta5139"],
            "year_from": 2021,
            "year_to": 2025,
        },
    )
    assert bench.status_code == 200
    bench_items = {row["institution_ror"]: row for row in bench.json()["comparison"]}
    for slug, (ror, _works) in corpora_by_slug.items():
        for key in int_keys:
            assert bench_items[ror][key] == api_kpis_by_slug[slug][key]
        assert math.isclose(bench_items[ror]["fwci_avg"], api_kpis_by_slug[slug]["fwci_avg"], abs_tol=0.001)


def run_live_clickhouse_parity(year_from: int = 2021, year_to: int = 2025) -> None:
    """Optional live ClickHouse parity check against rag.inst_annual_mv and TlachIAMetricsEngine."""
    from openalex_indicators_engine import TlachIAMetricsEngine

    engine = TlachIAMetricsEngine()
    client = TestClient(app)
    for slug in ("unam", "uam"):
        ov = client.get(f"/api/v1/institutions/{slug}/overview", params={"year_from": year_from, "year_to": year_to})
        ov.raise_for_status()
        api_kpis = ov.json()["kpis"]
        ror = normalize_ror(ov.json()["ror_id"])
        temp_filter, total = engine.pushdown_engine.setup_corpus_from_filters(
            f"has(institution_rors, '{ror}') AND publication_year BETWEEN {year_from} AND {year_to}"
        )
        df_push = engine.pushdown_engine.aggregate_corpus_baseline(temp_filter)
        assert int(df_push["Documents"].iloc[0]) == api_kpis["num_documents"] == total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Live ClickHouse parity verifier for Phase 5")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.live:
        run_live_clickhouse_parity()
        print("Live ClickHouse parity passed for unam and uam.")
