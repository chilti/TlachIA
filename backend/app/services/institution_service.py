"""
TlachIA Unified Prototype - Institutional Panorama Data Service.

Encapsulates all analytical queries for the 7 Strategic Dimensions and
multi-institution benchmarking so HTTP routers contain zero raw ClickHouse SQL.
"""
from collections import defaultdict
from typing import Any, Dict, List, Optional

from ..config import settings
from ..db.clickhouse import ClickHouseGateway, ch_gateway, normalize_ror
from ..db.core_store import get_snii_summary
from . import viz_adapter

SDG_NAMES = {
    "1": "SDG 01: No Poverty",
    "2": "SDG 02: Zero Hunger",
    "3": "SDG 03: Good Health and Well-being",
    "4": "SDG 04: Quality Education",
    "5": "SDG 05: Gender Equality",
    "6": "SDG 06: Clean Water and Sanitation",
    "7": "SDG 07: Affordable and Clean Energy",
    "8": "SDG 08: Decent Work and Economic Growth",
    "9": "SDG 09: Industry, Innovation and Infrastructure",
    "10": "SDG 10: Reduced Inequalities",
    "11": "SDG 11: Sustainable Cities and Communities",
    "12": "SDG 12: Responsible Consumption and Production",
    "13": "SDG 13: Climate Action",
    "14": "SDG 14: Life Below Water",
    "15": "SDG 15: Life on Land",
    "16": "SDG 16: Peace, Justice and Strong Institutions",
    "17": "SDG 17: Partnerships for the Goals",
}


def compute_gini(counts: List[int]) -> float:
    """Computes thematic Gini concentration index in [0, 1] (0 = even, 1 = concentrated)."""
    vals = sorted(float(c) for c in counts if c > 0)
    n = len(vals)
    if n <= 1:
        return 0.0
    total = sum(vals)
    if total <= 0:
        return 0.0
    weighted_sum = sum((i + 1) * v for i, v in enumerate(vals))
    gini = (2.0 * weighted_sum) / (n * total) - (n + 1.0) / n
    return round(max(0.0, min(1.0, gini)), 4)


def _derive_kpis_from_sums(row: Dict[str, Any]) -> Dict[str, Any]:
    """Derives standardized KPI ratios from SummingMergeTree accumulators."""
    n = int(row.get("doc_count") or 0)
    if n == 0:
        return {
            "num_documents": 0,
            "times_cited": 0,
            "cites_per_doc": 0.0,
            "pct_docs_cited": 0.0,
            "fwci_avg": 0.0,
            "avg_percentile": 0.0,
            "docs_top_10": 0,
            "pct_top_10": 0.0,
            "docs_top_1": 0,
            "pct_top_1": 0.0,
            "pct_oa_total": 0.0,
            "pct_oa_diamond": 0.0,
            "pct_oa_gold": 0.0,
            "pct_oa_hybrid": 0.0,
            "pct_oa_green": 0.0,
            "pct_oa_bronze": 0.0,
            "pct_oa_closed": 0.0,
            "pct_doaj": 0.0,
            "pct_cwts_core": 0.0,
            "pct_international": 0.0,
            "pct_domestic": 0.0,
            "pct_global_south": 0.0,
            "pct_industry": 0.0,
            "estimated_apc_paid_usd": 0.0,
            "avg_apc_per_doc_usd": 0.0,
            "pct_docs_with_apc": 0.0,
            "estimated_diamond_savings_usd": 0.0,
            "pct_retracted": 0.0,
            "pct_paratext": 0.0,
        }

    cits = int(row.get("cits_sum") or 0)
    fwci_sum = float(row.get("fwci_sum") or 0.0)
    perc_sum = float(row.get("percentile_sum") or 0.0)
    avg_perc = perc_sum / n
    if 0 < avg_perc <= 1.0:
        avg_perc *= 100.0

    top10 = int(row.get("top_10_sum") or 0)
    top1 = int(row.get("top_1_sum") or 0)
    apc_sum = float(row.get("apc_paid_usd_sum") or 0.0)
    apc_docs = int(row.get("apc_docs_count") or 0)

    return {
        "num_documents": n,
        "times_cited": cits,
        "cites_per_doc": round(cits / n, 2),
        "pct_docs_cited": round((int(row.get("docs_cited_sum") or 0) / n) * 100.0, 2),
        "fwci_avg": round(fwci_sum / n, 3),
        "avg_percentile": round(avg_perc, 2),
        "docs_top_10": top10,
        "pct_top_10": round((top10 / n) * 100.0, 2),
        "docs_top_1": top1,
        "pct_top_1": round((top1 / n) * 100.0, 2),
        "pct_oa_total": round((int(row.get("oa_total_sum") or 0) / n) * 100.0, 2),
        "pct_oa_diamond": round((int(row.get("diamond_sum") or 0) / n) * 100.0, 2),
        "pct_oa_gold": round((int(row.get("gold_sum") or 0) / n) * 100.0, 2),
        "pct_oa_hybrid": round((int(row.get("hybrid_sum") or 0) / n) * 100.0, 2),
        "pct_oa_green": round((int(row.get("green_sum") or 0) / n) * 100.0, 2),
        "pct_oa_bronze": round((int(row.get("bronze_sum") or 0) / n) * 100.0, 2),
        "pct_oa_closed": round((int(row.get("closed_sum") or 0) / n) * 100.0, 2),
        "pct_doaj": round((int(row.get("doaj_sum") or 0) / n) * 100.0, 2),
        "pct_cwts_core": round((int(row.get("cwts_core_sum") or 0) / n) * 100.0, 2),
        "pct_international": round((int(row.get("intl_collab_sum") or 0) / n) * 100.0, 2),
        "pct_domestic": round((int(row.get("domestic_collab_sum") or 0) / n) * 100.0, 2),
        "pct_global_south": round((int(row.get("global_south_sum") or 0) / n) * 100.0, 2),
        "pct_industry": round((int(row.get("industry_sum") or 0) / n) * 100.0, 2),
        "estimated_apc_paid_usd": round(apc_sum, 2),
        "avg_apc_per_doc_usd": round(apc_sum / n, 2),
        "pct_docs_with_apc": round((apc_docs / n) * 100.0, 2),
        "estimated_diamond_savings_usd": round(float(row.get("diamond_savings_usd_sum") or 0.0), 2),
        "pct_retracted": round((int(row.get("retracted_sum") or 0) / n) * 100.0, 3),
        "pct_paratext": round((int(row.get("paratext_sum") or 0) / n) * 100.0, 3),
    }


class InstitutionService:
    """Data-access abstraction for the 7 Strategic Dimensions and benchmarking."""

    def __init__(self, gateway: Optional[ClickHouseGateway] = None) -> None:
        self.ch = gateway or ch_gateway

    def get_overview(
        self,
        tenant: Dict[str, Any],
        year_from: int,
        year_to: int,
    ) -> Dict[str, Any]:
        ror = normalize_ror(tenant["ror_id"])
        db = settings.ch_database
        params = {"ror": ror, "y_from": int(year_from), "y_to": int(year_to)}

        annual_sql = f"""
        SELECT
            publication_year AS year,
            sum(doc_count) AS doc_count,
            sum(cits_sum) AS cits_sum,
            sum(docs_cited_sum) AS docs_cited_sum,
            sum(fwci_sum) AS fwci_sum,
            sum(percentile_sum) AS percentile_sum,
            sum(top_10_sum) AS top_10_sum,
            sum(top_1_sum) AS top_1_sum,
            sum(oa_total_sum) AS oa_total_sum,
            sum(diamond_sum) AS diamond_sum,
            sum(gold_sum) AS gold_sum,
            sum(hybrid_sum) AS hybrid_sum,
            sum(green_sum) AS green_sum,
            sum(bronze_sum) AS bronze_sum,
            sum(closed_sum) AS closed_sum,
            sum(doaj_sum) AS doaj_sum,
            sum(cwts_core_sum) AS cwts_core_sum,
            sum(intl_collab_sum) AS intl_collab_sum,
            sum(domestic_collab_sum) AS domestic_collab_sum,
            sum(global_south_sum) AS global_south_sum,
            sum(industry_sum) AS industry_sum,
            sum(apc_paid_usd_sum) AS apc_paid_usd_sum,
            sum(apc_docs_count) AS apc_docs_count,
            sum(diamond_savings_usd_sum) AS diamond_savings_usd_sum,
            sum(retracted_sum) AS retracted_sum,
            sum(paratext_sum) AS paratext_sum
        FROM {db}.inst_annual_mv
        WHERE institution_ror = %(ror)s
          AND publication_year BETWEEN %(y_from)s AND %(y_to)s
        GROUP BY publication_year
        ORDER BY publication_year ASC
        """
        annual_rows = self.ch.query_dicts(annual_sql, params)

        doc_types_sql = f"""
        SELECT doc_type, sum(doc_count) AS doc_count
        FROM {db}.inst_annual_mv
        WHERE institution_ror = %(ror)s
          AND publication_year BETWEEN %(y_from)s AND %(y_to)s
        GROUP BY doc_type
        ORDER BY doc_count DESC
        """
        doc_type_rows = self.ch.query_dicts(doc_types_sql, params)

        totals_acc: Dict[str, float] = defaultdict(float)
        annual_series = []
        for r in annual_rows:
            for k, v in r.items():
                if k != "year" and v is not None:
                    totals_acc[k] += float(v)
            yr_kpis = _derive_kpis_from_sums(r)
            annual_series.append(
                {
                    "year": int(r["year"]),
                    "num_documents": yr_kpis["num_documents"],
                    "times_cited": yr_kpis["times_cited"],
                    "fwci_avg": yr_kpis["fwci_avg"],
                    "pct_oa_total": yr_kpis["pct_oa_total"],
                    "diamond": int(r.get("diamond_sum") or 0),
                    "gold": int(r.get("gold_sum") or 0),
                    "hybrid": int(r.get("hybrid_sum") or 0),
                    "green": int(r.get("green_sum") or 0),
                    "bronze": int(r.get("bronze_sum") or 0),
                    "closed": int(r.get("closed_sum") or 0),
                }
            )

        kpis = _derive_kpis_from_sums(totals_acc)
        oa_distribution = {
            "diamond": int(totals_acc.get("diamond_sum", 0)),
            "gold": int(totals_acc.get("gold_sum", 0)),
            "hybrid": int(totals_acc.get("hybrid_sum", 0)),
            "green": int(totals_acc.get("green_sum", 0)),
            "bronze": int(totals_acc.get("bronze_sum", 0)),
            "closed": int(totals_acc.get("closed_sum", 0)),
        }

        return {
            "tenant": tenant["slug"],
            "ror_id": ror,
            "period": {"year_from": year_from, "year_to": year_to},
            "kpis": kpis,
            "annual_series": annual_series,
            "oa_distribution": oa_distribution,
            "doc_types": [
                {"doc_type": r["doc_type"], "doc_count": int(r["doc_count"])}
                for r in doc_type_rows
            ],
            "charts": {
                "timeseries": viz_adapter.build_timeseries_figure(
                    annual_series,
                    title=f"{tenant['short_name']} — Producción Anual vs. FWCI",
                ),
                "oa_donut": viz_adapter.build_oa_donut_figure(
                    oa_distribution,
                    title=f"{tenant['short_name']} — Vías de Acceso Abierto",
                ),
            },
        }

    def get_themes(
        self,
        tenant: Dict[str, Any],
        year_from: int,
        year_to: int,
    ) -> Dict[str, Any]:
        ror = normalize_ror(tenant["ror_id"])
        db = settings.ch_database
        params = {"ror": ror, "y_from": int(year_from), "y_to": int(year_to)}

        sql = f"""
        SELECT
            domain, field, subfield, topic,
            sum(doc_count) AS doc_count,
            sum(cits_sum) AS cits_sum,
            sum(fwci_sum) AS fwci_sum,
            sum(top_10_sum) AS top_10_sum
        FROM {db}.inst_topics_mv
        WHERE institution_ror = %(ror)s
          AND publication_year BETWEEN %(y_from)s AND %(y_to)s
        GROUP BY domain, field, subfield, topic
        ORDER BY doc_count DESC
        LIMIT 250
        """
        rows = self.ch.query_dicts(sql, params)

        field_counts: Dict[str, int] = defaultdict(int)
        domain_counts: Dict[str, int] = defaultdict(int)
        for r in rows:
            cnt = int(r["doc_count"] or 0)
            field_counts[r["field"]] += cnt
            domain_counts[r["domain"]] += cnt

        return {
            "tenant": tenant["slug"],
            "period": {"year_from": year_from, "year_to": year_to},
            "gini_index": compute_gini(list(field_counts.values())),
            "active_domains": len(domain_counts),
            "unique_topics": len(rows),
            "top_domain": max(domain_counts, key=domain_counts.get) if domain_counts else None,
            "taxonomy": [
                {
                    "domain": r["domain"],
                    "field": r["field"],
                    "subfield": r["subfield"],
                    "topic": r["topic"],
                    "doc_count": int(r["doc_count"]),
                    "cits_sum": int(r["cits_sum"]),
                    "fwci_avg": round(float(r["fwci_sum"]) / max(1, int(r["doc_count"])), 3),
                    "top_10_sum": int(r["top_10_sum"]),
                }
                for r in rows
            ],
        }

    def get_collaboration(
        self,
        tenant: Dict[str, Any],
        year_from: int,
        year_to: int,
    ) -> Dict[str, Any]:
        ror = normalize_ror(tenant["ror_id"])
        db = settings.ch_database
        params = {"ror": ror, "y_from": int(year_from), "y_to": int(year_to)}

        sql = f"""
        SELECT
            partner_type,
            partner_code,
            sum(doc_count) AS doc_count,
            sum(cits_sum) AS cits_sum,
            sum(fwci_sum) AS fwci_sum
        FROM {db}.inst_collab_mv
        WHERE institution_ror = %(ror)s
          AND publication_year BETWEEN %(y_from)s AND %(y_to)s
        GROUP BY partner_type, partner_code
        ORDER BY doc_count DESC
        LIMIT 100
        """
        rows = self.ch.query_dicts(sql, params)
        countries = []
        institutions = []
        for r in rows:
            entry = {
                "code": r["partner_code"],
                "doc_count": int(r["doc_count"]),
                "cits_sum": int(r["cits_sum"]),
                "fwci_avg": round(float(r["fwci_sum"]) / max(1, int(r["doc_count"])), 3),
            }
            if r["partner_type"] == "country":
                countries.append(entry)
            else:
                institutions.append(entry)

        return {
            "tenant": tenant["slug"],
            "period": {"year_from": year_from, "year_to": year_to},
            "countries": countries,
            "institutions": institutions[:30],
        }

    def get_sdgs(
        self,
        tenant: Dict[str, Any],
        year_from: int,
        year_to: int,
    ) -> Dict[str, Any]:
        ror = normalize_ror(tenant["ror_id"])
        db = settings.ch_database
        params = {"ror": ror, "y_from": int(year_from), "y_to": int(year_to)}

        sql = f"""
        SELECT
            sdg_id,
            sum(doc_count) AS doc_count,
            sum(cits_sum) AS cits_sum,
            sum(fwci_sum) AS fwci_sum,
            sum(top_10_sum) AS top_10_sum
        FROM {db}.inst_sdg_mv
        WHERE institution_ror = %(ror)s
          AND publication_year BETWEEN %(y_from)s AND %(y_to)s
        GROUP BY sdg_id
        ORDER BY toInt32OrZero(sdg_id) ASC
        """
        rows = self.ch.query_dicts(sql, params)
        return {
            "tenant": tenant["slug"],
            "period": {"year_from": year_from, "year_to": year_to},
            "sdgs": [
                {
                    "sdg_id": str(r["sdg_id"]),
                    "name": SDG_NAMES.get(str(r["sdg_id"]), f"SDG {r['sdg_id']}"),
                    "doc_count": int(r["doc_count"]),
                    "cits_sum": int(r["cits_sum"]),
                    "fwci_avg": round(float(r["fwci_sum"]) / max(1, int(r["doc_count"])), 3),
                    "pct_top_10": round((int(r["top_10_sum"]) / max(1, int(r["doc_count"]))) * 100.0, 2),
                }
                for r in rows
            ],
        }

    def get_snii_preview(self, tenant: Dict[str, Any]) -> Dict[str, Any]:
        if not tenant.get("features", {}).get("show_snii_subdependencies_preview", False):
            return {"enabled": False, "tenant": tenant["slug"]}

        summary = get_snii_summary(tenant.get("snii_match", {}))
        return {
            "enabled": True,
            "tenant": tenant["slug"],
            "snii_match": tenant.get("snii_match", {}),
            "methodology_note": (
                "Distribución real del padrón oficial SNII mientras la desagregación "
                "directa por firma institucional de subdependencias permanece en implementación."
            ),
            **summary,
        }

    def get_works(
        self,
        tenant: Dict[str, Any],
        year_from: int,
        year_to: int,
        page: int = 1,
        page_size: int = 20,
        year: Optional[int] = None,
        sdg_id: Optional[str] = None,
        oa_status: Optional[str] = None,
        doc_type: Optional[str] = None,
        q: Optional[str] = None,
    ) -> Dict[str, Any]:
        ror = normalize_ror(tenant["ror_id"])
        db = settings.ch_database
        safe_size = max(1, min(100, int(page_size)))
        safe_page = max(1, int(page))
        offset = (safe_page - 1) * safe_size

        clauses = ["has(institution_rors, %(ror)s)"]
        params: Dict[str, Any] = {"ror": ror, "limit": safe_size, "offset": offset}

        if year is not None:
            clauses.append("publication_year = %(exact_year)s")
            params["exact_year"] = int(year)
        else:
            clauses.append("publication_year BETWEEN %(y_from)s AND %(y_to)s")
            params["y_from"] = int(year_from)
            params["y_to"] = int(year_to)

        if sdg_id:
            clauses.append("arrayExists(s -> splitByChar('/', s)[-1] = %(sdg_id)s, sdg_ids)")
            params["sdg_id"] = str(sdg_id).strip()
        if oa_status:
            clauses.append("lower(oa_status) = %(oa_status)s")
            params["oa_status"] = oa_status.strip().lower()
        if doc_type:
            clauses.append("type = %(doc_type)s")
            params["doc_type"] = doc_type.strip()
        if q:
            clauses.append("(ilike(title, %(q_like)s) OR ilike(doi, %(q_like)s))")
            params["q_like"] = f"%{q.strip()}%"

        where_sql = " AND ".join(clauses)
        count_rows = self.ch.query_dicts(f"SELECT count() AS total FROM {db}.works_flat WHERE {where_sql}", params)
        total = int(count_rows[0]["total"]) if count_rows else 0

        works_sql = f"""
        SELECT
            id, doi, title, publication_year, type, cited_by_count,
            round(fwci, 3) AS fwci, oa_status, topic, field
        FROM {db}.works_flat
        WHERE {where_sql}
        ORDER BY cited_by_count DESC, publication_year DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """
        items = self.ch.query_dicts(works_sql, params)
        return {
            "tenant": tenant["slug"],
            "page": safe_page,
            "page_size": safe_size,
            "total": total,
            "items": items,
        }

    def compare_institutions(
        self,
        rors: List[str],
        year_from: int,
        year_to: int,
        short_names: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        norm_rors = [normalize_ror(r) for r in rors if r and r.strip()]
        if not norm_rors:
            return {"comparison": [], "annual_series": [], "chart": None}

        db = settings.ch_database
        params = {"rors": norm_rors, "y_from": int(year_from), "y_to": int(year_to)}

        summary_sql = f"""
        SELECT
            institution_ror,
            sum(doc_count) AS doc_count,
            sum(cits_sum) AS cits_sum,
            sum(docs_cited_sum) AS docs_cited_sum,
            sum(fwci_sum) AS fwci_sum,
            sum(percentile_sum) AS percentile_sum,
            sum(top_10_sum) AS top_10_sum,
            sum(top_1_sum) AS top_1_sum,
            sum(oa_total_sum) AS oa_total_sum,
            sum(diamond_sum) AS diamond_sum,
            sum(gold_sum) AS gold_sum,
            sum(hybrid_sum) AS hybrid_sum,
            sum(green_sum) AS green_sum,
            sum(bronze_sum) AS bronze_sum,
            sum(closed_sum) AS closed_sum,
            sum(doaj_sum) AS doaj_sum,
            sum(cwts_core_sum) AS cwts_core_sum,
            sum(intl_collab_sum) AS intl_collab_sum,
            sum(domestic_collab_sum) AS domestic_collab_sum,
            sum(global_south_sum) AS global_south_sum,
            sum(industry_sum) AS industry_sum,
            sum(apc_paid_usd_sum) AS apc_paid_usd_sum,
            sum(apc_docs_count) AS apc_docs_count,
            sum(diamond_savings_usd_sum) AS diamond_savings_usd_sum,
            sum(retracted_sum) AS retracted_sum,
            sum(paratext_sum) AS paratext_sum
        FROM {db}.inst_annual_mv
        WHERE institution_ror IN %(rors)s
          AND publication_year BETWEEN %(y_from)s AND %(y_to)s
        GROUP BY institution_ror
        ORDER BY doc_count DESC
        """
        summary_rows = self.ch.query_dicts(summary_sql, params)

        annual_sql = f"""
        SELECT
            institution_ror,
            publication_year AS year,
            sum(doc_count) AS doc_count,
            sum(fwci_sum) AS fwci_sum
        FROM {db}.inst_annual_mv
        WHERE institution_ror IN %(rors)s
          AND publication_year BETWEEN %(y_from)s AND %(y_to)s
        GROUP BY institution_ror, publication_year
        ORDER BY publication_year ASC
        """
        annual_rows = self.ch.query_dicts(annual_sql, params)

        names_map = short_names or {}
        comparison = []
        for r in summary_rows:
            kpis = _derive_kpis_from_sums(r)
            ror = r["institution_ror"]
            comparison.append(
                {
                    "institution_ror": ror,
                    "short_name": names_map.get(ror, ror.split("/")[-1]),
                    **kpis,
                }
            )

        return {
            "period": {"year_from": year_from, "year_to": year_to},
            "comparison": comparison,
            "annual_series": [
                {
                    "institution_ror": r["institution_ror"],
                    "year": int(r["year"]),
                    "num_documents": int(r["doc_count"]),
                    "fwci_avg": round(float(r["fwci_sum"]) / max(1, int(r["doc_count"])), 3),
                }
                for r in annual_rows
            ],
            "chart": viz_adapter.build_benchmark_figure(comparison),
        }


institution_service = InstitutionService()
