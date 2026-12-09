-- ==============================================================================
-- TlachIA Unified Prototype - Phase 1 ClickHouse Analytical Tables (DDL)
-- Consolidated institutional SummingMergeTree views over rag.works_flat.
-- ==============================================================================

-- 1. Annual institutional metrics (Dimensions 1 & 2 + Benchmarking)
CREATE TABLE IF NOT EXISTS rag.inst_annual_mv
(
    institution_ror LowCardinality(String),
    publication_year UInt16,
    doc_type LowCardinality(String),
    doc_count UInt32,
    cits_sum UInt64,
    docs_cited_sum UInt32,
    fwci_sum Float64,
    percentile_sum Float64,
    top_10_sum UInt32,
    top_1_sum UInt32,
    oa_total_sum UInt32,
    diamond_sum UInt32,
    gold_sum UInt32,
    hybrid_sum UInt32,
    green_sum UInt32,
    bronze_sum UInt32,
    closed_sum UInt32,
    doaj_sum UInt32,
    cwts_core_sum UInt32,
    intl_collab_sum UInt32,
    domestic_collab_sum UInt32,
    global_south_sum UInt32,
    industry_sum UInt32,
    apc_paid_usd_sum Float64,
    apc_docs_count UInt32,
    diamond_savings_usd_sum Float64,
    retracted_sum UInt32,
    paratext_sum UInt32
)
ENGINE = SummingMergeTree()
ORDER BY (institution_ror, publication_year, doc_type)
SETTINGS index_granularity = 8192;

-- 2. Hierarchical knowledge profile (Dimension 3: Sunburst + Gini + Evolution)
CREATE TABLE IF NOT EXISTS rag.inst_topics_mv
(
    institution_ror LowCardinality(String),
    publication_year UInt16,
    domain LowCardinality(String),
    field LowCardinality(String),
    subfield LowCardinality(String),
    topic String,
    doc_count UInt32,
    cits_sum UInt64,
    fwci_sum Float64,
    top_10_sum UInt32
)
ENGINE = SummingMergeTree()
ORDER BY (institution_ror, publication_year, domain, field, subfield, topic)
SETTINGS index_granularity = 8192;

-- 3. Sustainable Development Goals 1-17 (Dimension 5)
CREATE TABLE IF NOT EXISTS rag.inst_sdg_mv
(
    institution_ror LowCardinality(String),
    publication_year UInt16,
    sdg_id LowCardinality(String),
    doc_count UInt32,
    cits_sum UInt64,
    fwci_sum Float64,
    top_10_sum UInt32
)
ENGINE = SummingMergeTree()
ORDER BY (institution_ror, publication_year, sdg_id)
SETTINGS index_granularity = 8192;

-- 4. National & international collaboration partners (Dimension 4)
CREATE TABLE IF NOT EXISTS rag.inst_collab_mv
(
    institution_ror LowCardinality(String),
    publication_year UInt16,
    partner_type LowCardinality(String),
    partner_code String,
    doc_count UInt32,
    cits_sum UInt64,
    fwci_sum Float64
)
ENGINE = SummingMergeTree()
ORDER BY (institution_ror, publication_year, partner_type, partner_code)
SETTINGS index_granularity = 8192;
