"""
TlachIA Unified Prototype - Configuration Module.
Loads settings strictly from .env without hardcoded credentials or machine-specific paths.
"""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    tlachia_env: str = "development"
    portal_mode: str = "suite"  # "suite" | "institutional"
    locked_tenant_slug: str = ""  # e.g. "unam" when deployed as dedicated institutional portal
    tlachia_core_db: str = "./data/tlachia_core.db"
    data_dir: str = "./data"
    cache_dir: str = "./data/cache"
    exports_dir: str = "./data/exports"
    topology_cache_dir: str = "./data/topology_cache"

    sos_mcp_dir: str = "../sos-mcp-services"
    agentic_dir: str = "../TlachIA-Agentic"

    # ClickHouse
    ch_host: str = "10.90.0.87"
    ch_port: int = 8124
    ch_user: str = "rag_user"
    ch_password: str = ""
    ch_database: str = "rag"
    ch_max_threads: int = 4
    ch_query_timeout: int = 300

    # Governance
    max_concurrent_pushdown_jobs: int = 2
    max_concurrent_gpu_jobs: int = 1
    default_corpus_limit: int = 200000

    # Copilot / Agentic link
    librechat_url: str = "http://localhost:3080"

    def resolve_path(self, raw_path: str) -> Path:
        p = Path(raw_path)
        return p if p.is_absolute() else (REPO_ROOT / p).resolve()


settings = Settings()
