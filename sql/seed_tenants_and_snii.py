"""
TlachIA Unified Prototype - Seed initial institutional tenants and optional SNII roster.

Verified ROR and OpenAlex IDs for seed tenants:
- unam:      https://ror.org/01tmp8f25 | https://openalex.org/I8961855
- cinvestav: https://ror.org/009eqmr18 | https://openalex.org/I68368234
- uam:       https://ror.org/02kta5139 | https://openalex.org/I200362191
- usp:       https://ror.org/036rp1748 | https://openalex.org/I17974374
"""
import argparse
import hashlib
import sys
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.core_store import (  # noqa: E402
    init_core_db,
    list_tenants,
    normalize_text,
    replace_snii_padron,
    upsert_tenant,
)

SEED_TENANTS: List[Dict] = [
    {
        "slug": "unam",
        "name": "Universidad Nacional Autónoma de México",
        "short_name": "UNAM",
        "entity_scope": "university",
        "ror_id": "https://ror.org/01tmp8f25",
        "openalex_id": "https://openalex.org/I8961855",
        "snii_match": {
            "institution": "UNIVERSIDAD NACIONAL AUTONOMA DE MEXICO (UNAM)",
            "dependency": None,
            "subdependency": None,
        },
        "branding": {
            "primary_color": "#002B7A",
            "accent_color": "#D59F0F",
            "logo_url": "/assets/tenants/unam.svg",
        },
        "features": {
            "show_snii_subdependencies_preview": True,
            "show_semantic_map": True,
            "show_ai_summary": True,
            "enable_corpus_builder": True,
            "enable_topology": True,
            "enable_copilot": True,
            "enable_benchmarking": True,
        },
    },
    {
        "slug": "unam-fciencias",
        "name": "Facultad de Ciencias — UNAM",
        "short_name": "Fac. Ciencias",
        "entity_scope": "faculty",
        "ror_id": "https://ror.org/01tmp8f25",
        "openalex_id": "https://openalex.org/I8961855",
        "snii_match": {
            "institution": "UNIVERSIDAD NACIONAL AUTONOMA DE MEXICO (UNAM)",
            "dependency": None,
            "subdependency": "FACULTAD DE CIENCIAS",
        },
        "branding": {
            "primary_color": "#002B7A",
            "accent_color": "#D59F0F",
            "logo_url": "/assets/tenants/unam-fciencias.svg",
        },
        "features": {
            "show_snii_subdependencies_preview": True,
            "show_semantic_map": True,
            "show_ai_summary": True,
            "enable_corpus_builder": True,
            "enable_topology": True,
            "enable_copilot": True,
            "enable_benchmarking": True,
        },
    },
    {
        "slug": "cinvestav",
        "name": "Centro de Investigación y de Estudios Avanzados del IPN",
        "short_name": "CINVESTAV",
        "entity_scope": "institute",
        "ror_id": "https://ror.org/009eqmr18",
        "openalex_id": "https://openalex.org/I68368234",
        "snii_match": {
            "institution": "CENTRO DE INVESTIGACION Y DE ESTUDIOS AVANZADOS DEL INSTITUTO POLITECNICO NACIONAL (CINVESTAV)",
            "dependency": None,
            "subdependency": None,
        },
        "branding": {
            "primary_color": "#006847",
            "accent_color": "#F2A900",
            "logo_url": "/assets/tenants/cinvestav.svg",
        },
        "features": {
            "show_snii_subdependencies_preview": True,
            "show_semantic_map": True,
            "show_ai_summary": True,
            "enable_corpus_builder": True,
            "enable_topology": True,
            "enable_copilot": True,
            "enable_benchmarking": True,
        },
    },
    {
        "slug": "uam",
        "name": "Universidad Autónoma Metropolitana",
        "short_name": "UAM",
        "entity_scope": "university",
        "ror_id": "https://ror.org/02kta5139",
        "openalex_id": "https://openalex.org/I200362191",
        "snii_match": {
            "institution": "UNIVERSIDAD AUTONOMA METROPOLITANA (UAM)",
            "dependency": None,
            "subdependency": None,
        },
        "branding": {
            "primary_color": "#111827",
            "accent_color": "#10B981",
            "logo_url": "/assets/tenants/uam.svg",
        },
        "features": {
            "show_snii_subdependencies_preview": True,
            "show_semantic_map": True,
            "show_ai_summary": True,
            "enable_corpus_builder": True,
            "enable_topology": True,
            "enable_copilot": True,
            "enable_benchmarking": True,
        },
    },
    {
        "slug": "usp",
        "name": "Universidade de São Paulo",
        "short_name": "USP",
        "entity_scope": "university",
        "ror_id": "https://ror.org/036rp1748",
        "openalex_id": "https://openalex.org/I17974374",
        "snii_match": {},
        "branding": {
            "primary_color": "#0F4C81",
            "accent_color": "#F59E0B",
            "logo_url": "/assets/tenants/usp.svg",
        },
        "features": {
            "show_snii_subdependencies_preview": False,
            "show_semantic_map": True,
            "show_ai_summary": True,
            "enable_corpus_builder": True,
            "enable_topology": True,
            "enable_copilot": True,
            "enable_benchmarking": True,
        },
    },
]

COLUMN_ALIASES = {
    "full_name": ["NOMBRE", "NOMBRE DEL INVESTIGADOR", "FULL_NAME", "INVESTIGADOR", "ACADEMICO"],
    "institution": ["INSTITUCION DE ACREDITACION", "INSTITUCION", "INSTITUTION"],
    "dependency": ["DEPENDENCIA DE ACREDITACION", "DEPENDENCIA", "DEPENDENCY"],
    "subdependency": ["SUBDEPENDENCIA DE ACREDITACION", "SUBDEPENDENCIA", "SUBDEPENDENCY"],
    "snii_level": ["NIVEL", "NIVEL SNII", "SNII_LEVEL", "CATEGORIA"],
    "knowledge_area": ["AREA DE CONOCIMIENTO", "AREA DEL CONOCIMIENTO", "AREA", "KNOWLEDGE_AREA"],
    "orcid": ["ORCID", "ORCID_ID"],
    "openalex_id": ["OPENALEX_ID", "OPENALEX", "OA_ID"],
    "curp": ["CURP", "CVU", "CURP_HASH"],
    "year": ["YEAR", "ANIO", "AÑO"],
}


def _find_col(normalized_cols: Dict[str, str], aliases: List[str]) -> Optional[str]:
    for alias in aliases:
        if alias in normalized_cols:
            return normalized_cols[alias]
    return None


def load_snii_file(file_path: Path, default_year: int) -> int:
    """Loads an SNII Excel, Parquet, or CSV roster into snii_padron."""
    suffix = file_path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
    elif suffix == ".parquet":
        df = pd.read_parquet(file_path)
    elif suffix == ".csv":
        df = pd.read_csv(file_path)
    else:
        raise ValueError(f"Unsupported SNII file format: {suffix}")

    col_map = {normalize_text(c): c for c in df.columns}
    name_col = _find_col(col_map, COLUMN_ALIASES["full_name"])
    inst_col = _find_col(col_map, COLUMN_ALIASES["institution"])
    level_col = _find_col(col_map, COLUMN_ALIASES["snii_level"])
    if not name_col or not inst_col or not level_col:
        raise ValueError(
            f"Missing required SNII columns in {file_path.name}. Found: {list(df.columns)}"
        )

    dep_col = _find_col(col_map, COLUMN_ALIASES["dependency"])
    sub_col = _find_col(col_map, COLUMN_ALIASES["subdependency"])
    area_col = _find_col(col_map, COLUMN_ALIASES["knowledge_area"])
    orcid_col = _find_col(col_map, COLUMN_ALIASES["orcid"])
    oa_col = _find_col(col_map, COLUMN_ALIASES["openalex_id"])
    curp_col = _find_col(col_map, COLUMN_ALIASES["curp"])
    year_col = _find_col(col_map, COLUMN_ALIASES["year"])

    records = []
    for _, row in df.iterrows():
        raw_curp = str(row[curp_col]).strip() if curp_col and pd.notna(row[curp_col]) else ""
        curp_hash = hashlib.sha256(raw_curp.encode("utf-8")).hexdigest()[:16] if raw_curp else None
        records.append(
            {
                "year": int(row[year_col]) if year_col and pd.notna(row[year_col]) else default_year,
                "curp_hash": curp_hash,
                "full_name": row[name_col],
                "institution": row[inst_col],
                "dependency": row[dep_col] if dep_col and pd.notna(row[dep_col]) else None,
                "subdependency": row[sub_col] if sub_col and pd.notna(row[sub_col]) else None,
                "snii_level": row[level_col],
                "knowledge_area": row[area_col] if area_col and pd.notna(row[area_col]) else None,
                "orcid": str(row[orcid_col]).strip() if orcid_col and pd.notna(row[orcid_col]) else None,
                "openalex_id": str(row[oa_col]).strip() if oa_col and pd.notna(row[oa_col]) else None,
            }
        )

    return replace_snii_padron(records, year=default_year if not year_col else None)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed tenant_configs and optional SNII roster into tlachia_core.db")
    parser.add_argument("--snii-file", type=str, help="Path to official SNII .xlsx/.parquet/.csv file")
    parser.add_argument("--snii-year", type=int, default=2026)
    args = parser.parse_args()

    db_path = init_core_db()
    for tenant in SEED_TENANTS:
        upsert_tenant(tenant, db_path=db_path)

    seeded = list_tenants(active_only=False, db_path=db_path)
    print(f"Seeded {len(seeded)} tenants in {db_path}: {[t['slug'] for t in seeded]}")

    if args.snii_file:
        snii_path = Path(args.snii_file).expanduser().resolve()
        inserted = load_snii_file(snii_path, default_year=args.snii_year)
        print(f"Loaded {inserted} SNII records from {snii_path.name}")
    else:
        print("No --snii-file provided; skipped snii_padron import.")


if __name__ == "__main__":
    main()
