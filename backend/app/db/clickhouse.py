"""
TlachIA Unified Prototype - Governed ClickHouse Gateway.

Provides lazy, thread-bounded access to ClickHouse without executing queries
at import time and enforces max_threads / max_memory_usage safeguards.
"""
import logging
from typing import Any, Dict, List, Optional

import clickhouse_connect
import pandas as pd

from ..config import settings

logger = logging.getLogger("tlachia.clickhouse")


def normalize_ror(ror_id: str) -> str:
    """Normalizes a ROR identifier into canonical https://ror.org/<code> URI."""
    raw = (ror_id or "").strip().rstrip("/")
    if not raw:
        return ""
    code = raw.split("/")[-1]
    return f"https://ror.org/{code}"


def normalize_openalex_id(oa_id: str) -> str:
    """Normalizes an OpenAlex entity ID into canonical https://openalex.org/<id> URI."""
    raw = (oa_id or "").strip().rstrip("/")
    if not raw:
        return ""
    suffix = raw.split("/")[-1]
    return f"https://openalex.org/{suffix}"


class ClickHouseGateway:
    """Lazy, governed ClickHouse HTTP client wrapper."""

    def __init__(self) -> None:
        self._client = None

    def get_client(self):
        if self._client is None:
            self._client = clickhouse_connect.get_client(
                host=settings.ch_host,
                port=settings.ch_port,
                username=settings.ch_user,
                password=settings.ch_password,
                database=settings.ch_database,
                connect_timeout=15,
                send_receive_timeout=settings.ch_query_timeout,
            )
        return self._client

    def reset_client(self) -> None:
        self._client = None

    def _governed_settings(self) -> Dict[str, Any]:
        return {
            "max_threads": settings.ch_max_threads,
            "max_memory_usage": 8589934592,
        }

    def query_dicts(
        self,
        sql: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Executes a read query and returns rows as dictionaries."""
        client = self.get_client()
        result = client.query(sql, parameters=parameters, settings=self._governed_settings())
        cols = result.column_names
        return [dict(zip(cols, row)) for row in result.result_rows]

    def query_df(
        self,
        sql: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> pd.DataFrame:
        """Executes a read query and returns a pandas DataFrame."""
        client = self.get_client()
        return client.query_df(sql, parameters=parameters, settings=self._governed_settings())

    def ping(self) -> bool:
        """Checks ClickHouse connectivity without raising."""
        try:
            res = self.get_client().command("SELECT 1")
            return int(res) == 1
        except Exception as exc:
            logger.warning("ClickHouse ping failed: %s", exc)
            return False


ch_gateway = ClickHouseGateway()
