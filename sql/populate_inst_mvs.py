"""
TlachIA Unified Prototype - Phase 1 ClickHouse Zero-Impact Populator.

Populates rag.inst_annual_mv, rag.inst_topics_mv, rag.inst_sdg_mv, and
rag.inst_collab_mv year-by-year from rag.works_flat using governed ClickHouse
limits (max_threads=4, max_memory_usage=8GB) and cooldown pauses.
"""
import argparse
import logging
import sys
import time
from pathlib import Path

import clickhouse_connect

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("tlachia.populate_inst_mvs")

DDL_PATH = REPO_ROOT / "sql" / "materialized_views.sql"

# Canonical Global South ISO codes matching tlachia-metrics/populate_static_cubes.py
GLOBAL_SOUTH_SQL = "', '".join([
    "MX", "BR", "AR", "CL", "CO", "PE", "UY", "VE", "EC", "BO", "PY", "CU",
    "DO", "CR", "PA", "GT", "HN", "SV", "NI", "JM", "TT",
    "ZA", "EG", "NG", "KE", "GH", "ET", "TZ", "UG", "DZ", "MA", "TN", "SN",
    "CM", "CI", "ZW",
    "IN", "ID", "PK", "BD", "PH", "VN", "TH", "MY", "IR", "IQ", "JO", "LB",
    "LK", "NP", "KZ", "UZ",
])

CH_SETTINGS_CLAUSE = (
    "SETTINGS max_threads = {max_threads}, "
    "max_memory_usage = 8589934592, "
    "max_bytes_before_external_group_by = 4294967296"
)


def get_clickhouse_client():
    """Creates a governed ClickHouse client from TlachIA/.env settings."""
    return clickhouse_connect.get_client(
        host=settings.ch_host,
        port=settings.ch_port,
        username=settings.ch_user,
        password=settings.ch_password,
        database=settings.ch_database,
        connect_timeout=30,
        send_receive_timeout=settings.ch_query_timeout,
    )


def parse_ddl_statements(sql_text: str) -> list[str]:
    """Splits a SQL file into non-empty statements after stripping comment lines."""
    cleaned_lines = [line for line in sql_text.splitlines() if not line.lstrip().startswith("--")]
    cleaned_sql = "\n".join(cleaned_lines)
    return [stmt.strip() for stmt in cleaned_sql.split(";") if stmt.strip()]


def apply_ddl(client, dry_run: bool = False) -> None:
    """Applies sql/materialized_views.sql statements idempotently."""
    sql_text = DDL_PATH.read_text(encoding="utf-8")
    statements = parse_ddl_statements(sql_text)
    for stmt in statements:
        if dry_run:
            logger.info("[DRY-RUN] DDL:\n%s", stmt)
        else:
            client.command(stmt)
    logger.info("ClickHouse institutional tables verified (%d statements).", len(statements))


def build_annual_sql(year: int, max_threads: int) -> str:
    return f"""
    INSERT INTO {settings.ch_database}.inst_annual_mv
    SELECT
        inst_ror AS institution_ror,
        publication_year,
        if(type != '', type, 'unknown') AS doc_type,
        count() AS doc_count,
        sum(cited_by_count) AS cits_sum,
        countIf(cited_by_count > 0) AS docs_cited_sum,
        round(sum(fwci), 4) AS fwci_sum,
        round(sum(percentile), 2) AS percentile_sum,
        countIf(is_top_10 = 1 OR percentile >= 90.0) AS top_10_sum,
        countIf(is_top_1 = 1 OR percentile >= 99.0) AS top_1_sum,
        countIf(is_oa = 1 OR lower(oa_status) IN ('gold', 'diamond', 'green', 'hybrid', 'bronze')) AS oa_total_sum,
        countIf(lower(oa_status) = 'diamond') AS diamond_sum,
        countIf(lower(oa_status) = 'gold') AS gold_sum,
        countIf(lower(oa_status) = 'hybrid') AS hybrid_sum,
        countIf(lower(oa_status) = 'green') AS green_sum,
        countIf(lower(oa_status) = 'bronze') AS bronze_sum,
        countIf(lower(oa_status) = 'closed') AS closed_sum,
        countIf(is_doaj_indexed = 1) AS doaj_sum,
        countIf(is_core_journal = 1) AS cwts_core_sum,
        countIf(length(country_codes) > 1) AS intl_collab_sum,
        countIf(length(country_codes) = 1) AS domestic_collab_sum,
        countIf(length(country_codes) > 1 AND arrayAll(c -> has(['{GLOBAL_SOUTH_SQL}'], c), country_codes)) AS global_south_sum,
        countIf(has(institution_types, 'company')) AS industry_sum,
        round(sum(apc_paid_usd), 2) AS apc_paid_usd_sum,
        countIf(apc_paid_usd > 0) AS apc_docs_count,
        round(countIf(lower(oa_status) = 'diamond') * 1800.0, 2) AS diamond_savings_usd_sum,
        countIf(is_retracted = 1) AS retracted_sum,
        countIf(is_paratext = 1) AS paratext_sum
    FROM {settings.ch_database}.works_flat
    ARRAY JOIN arrayDistinct(institution_rors) AS inst_ror
    WHERE publication_year = {year} AND inst_ror != ''
    GROUP BY inst_ror, publication_year, doc_type
    {CH_SETTINGS_CLAUSE.format(max_threads=max_threads)}
    """


def build_topics_sql(year: int, max_threads: int) -> str:
    return f"""
    INSERT INTO {settings.ch_database}.inst_topics_mv
    SELECT
        inst_ror AS institution_ror,
        publication_year,
        if(domain != '', domain, 'Unclassified') AS domain,
        if(field != '', field, 'Unclassified') AS field,
        if(subfield != '', subfield, 'Unclassified') AS subfield,
        if(topic != '', topic, 'Unclassified') AS topic,
        count() AS doc_count,
        sum(cited_by_count) AS cits_sum,
        round(sum(fwci), 4) AS fwci_sum,
        countIf(is_top_10 = 1 OR percentile >= 90.0) AS top_10_sum
    FROM {settings.ch_database}.works_flat
    ARRAY JOIN arrayDistinct(institution_rors) AS inst_ror
    WHERE publication_year = {year} AND inst_ror != ''
    GROUP BY inst_ror, publication_year, domain, field, subfield, topic
    {CH_SETTINGS_CLAUSE.format(max_threads=max_threads)}
    """


def build_sdg_sql(year: int, max_threads: int) -> str:
    return f"""
    INSERT INTO {settings.ch_database}.inst_sdg_mv
    SELECT
        inst_ror AS institution_ror,
        publication_year,
        splitByChar('/', sdg_raw)[-1] AS sdg_id,
        count() AS doc_count,
        sum(cited_by_count) AS cits_sum,
        round(sum(fwci), 4) AS fwci_sum,
        countIf(is_top_10 = 1 OR percentile >= 90.0) AS top_10_sum
    FROM {settings.ch_database}.works_flat
    ARRAY JOIN arrayDistinct(institution_rors) AS inst_ror
    ARRAY JOIN arrayDistinct(sdg_ids) AS sdg_raw
    WHERE publication_year = {year} AND inst_ror != '' AND sdg_raw != ''
    GROUP BY inst_ror, publication_year, sdg_id
    {CH_SETTINGS_CLAUSE.format(max_threads=max_threads)}
    """


def build_collab_sql(year: int, max_threads: int) -> str:
    return f"""
    INSERT INTO {settings.ch_database}.inst_collab_mv
    SELECT
        inst_ror AS institution_ror,
        publication_year,
        'country' AS partner_type,
        partner_country AS partner_code,
        count() AS doc_count,
        sum(cited_by_count) AS cits_sum,
        round(sum(fwci), 4) AS fwci_sum
    FROM {settings.ch_database}.works_flat
    ARRAY JOIN arrayDistinct(institution_rors) AS inst_ror
    ARRAY JOIN arrayDistinct(if(notEmpty(all_country_codes), all_country_codes, country_codes)) AS partner_country
    WHERE publication_year = {year} AND inst_ror != '' AND partner_country != ''
    GROUP BY inst_ror, publication_year, partner_country
    UNION ALL
    SELECT
        inst_ror AS institution_ror,
        publication_year,
        'institution' AS partner_type,
        partner_ror AS partner_code,
        count() AS doc_count,
        sum(cited_by_count) AS cits_sum,
        round(sum(fwci), 4) AS fwci_sum
    FROM {settings.ch_database}.works_flat
    ARRAY JOIN arrayDistinct(institution_rors) AS inst_ror
    ARRAY JOIN arrayDistinct(institution_rors) AS partner_ror
    WHERE publication_year = {year} AND inst_ror != '' AND partner_ror != '' AND partner_ror != inst_ror
    GROUP BY inst_ror, publication_year, partner_ror
    {CH_SETTINGS_CLAUSE.format(max_threads=max_threads)}
    """


TABLE_BUILDERS = {
    "annual": ("inst_annual_mv", build_annual_sql),
    "topics": ("inst_topics_mv", build_topics_sql),
    "sdg": ("inst_sdg_mv", build_sdg_sql),
    "collab": ("inst_collab_mv", build_collab_sql),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Controlled year-by-year population of TlachIA ClickHouse views")
    parser.add_argument("--year", type=int, help="Single year to populate (e.g. 2024)")
    parser.add_argument("--start-year", type=int, default=1976)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument("--tables", type=str, default="annual,topics,sdg,collab")
    parser.add_argument("--cooldown-seconds", type=float, default=2.0)
    parser.add_argument("--init-ddl", action="store_true", help="Run sql/materialized_views.sql before populating")
    parser.add_argument("--force", action="store_true", help="Re-insert even if rows exist for that year")
    parser.add_argument("--truncate", action="store_true", help="Truncate selected tables before populating")
    parser.add_argument("--dry-run", action="store_true", help="Print SQL without connecting to ClickHouse")
    args = parser.parse_args()

    selected = [t.strip() for t in args.tables.split(",") if t.strip() in TABLE_BUILDERS]
    if not selected:
        raise SystemExit("No valid tables selected. Choose from: annual,topics,sdg,collab")

    years = [args.year] if args.year else list(range(args.end_year, args.start_year - 1, -1))
    client = None if args.dry_run else get_clickhouse_client()

    if args.init_ddl:
        apply_ddl(client, dry_run=args.dry_run)

    if args.truncate and not args.dry_run:
        for key in selected:
            tbl, _ = TABLE_BUILDERS[key]
            client.command(f"TRUNCATE TABLE {settings.ch_database}.{tbl}")
            logger.info("Truncated %s.%s", settings.ch_database, tbl)

    for yr in years:
        for key in selected:
            tbl, builder = TABLE_BUILDERS[key]
            full_tbl = f"{settings.ch_database}.{tbl}"
            if not args.force and not args.dry_run:
                existing = client.command(f"SELECT count() FROM {full_tbl} WHERE publication_year = {yr}")
                if int(existing) > 0:
                    logger.info("[SKIP] %s (%d) already has %s rows.", full_tbl, yr, existing)
                    continue

            sql = builder(yr, settings.ch_max_threads)
            if args.dry_run:
                logger.info("[DRY-RUN] %s (%d):\n%s", full_tbl, yr, sql)
                continue

            t0 = time.time()
            client.command(sql)
            elapsed = time.time() - t0
            logger.info("Populated %s for %d in %.2fs", full_tbl, yr, elapsed)

        if not args.dry_run and args.cooldown_seconds > 0 and yr != years[-1]:
            time.sleep(args.cooldown_seconds)


if __name__ == "__main__":
    main()
