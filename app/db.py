"""Read-only access to the DuckDB warehouse."""

import gzip
import os
import shutil
from pathlib import Path

import duckdb
import pandas as pd
import requests

from app.sql_guard import DEFAULT_MAX_ROWS, guard

WAREHOUSE_PATH = Path(__file__).resolve().parent.parent / "data" / "warehouse.duckdb"

# Where the hosted demo gets its data: the newest GitHub Release asset built by
# `python -m ingest.build_demo`. Override with WAREHOUSE_URL (env var or Streamlit secret).
DEFAULT_WAREHOUSE_URL = (
    "https://github.com/shaharbecker1208/ask-israeli-data/releases/latest/download/"
    "warehouse.duckdb.gz"
)


def download_warehouse(path: Path = WAREHOUSE_PATH) -> None:
    """Download and unzip the published warehouse to `path`."""
    url = os.getenv("WAREHOUSE_URL", DEFAULT_WAREHOUSE_URL)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        response.raw.decode_content = True
        # Unzip while streaming, so the compressed file never sits on disk.
        with gzip.GzipFile(fileobj=response.raw) as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst, length=4 * 1024 * 1024)
    tmp.replace(path)  # only a complete download gets the real name


def connect(path: Path = WAREHOUSE_PATH) -> duckdb.DuckDBPyConnection:
    """Open the warehouse read-only, with file and network access switched off.

    enable_external_access=false blocks functions like read_csv('C:/...') or
    reading URLs, so even a SELECT cannot reach outside the warehouse.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python -m ingest.run` first to build the warehouse."
        )
    return duckdb.connect(
        str(path),
        read_only=True,
        # memory_limit keeps DuckDB well inside the ~2.7 GB a free hosted app gets.
        config={"enable_external_access": False, "memory_limit": "1GB"},
    )


def run_query(
    con: duckdb.DuckDBPyConnection, sql: str, max_rows: int = DEFAULT_MAX_ROWS
) -> tuple[str, pd.DataFrame]:
    """Guard `sql`, run it, and return (the SQL actually executed, the result)."""
    safe_sql = guard(sql, max_rows=max_rows)
    # A cursor per query: Streamlit serves sessions from several threads, and a
    # DuckDB connection must not be used from more than one thread at a time.
    with con.cursor() as cur:
        return safe_sql, cur.execute(safe_sql).df()


def list_tables(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """User-facing tables (internal ones start with an underscore)."""
    with con.cursor() as cur:
        return cur.execute(
            """
            SELECT schema_name AS table_schema, table_name,
                   estimated_size AS approx_rows, column_count
            FROM duckdb_tables()
            WHERE NOT starts_with(table_name, '_')
            ORDER BY table_schema, table_name
            """
        ).df()


def table_columns(con: duckdb.DuckDBPyConnection, schema: str, table: str) -> pd.DataFrame:
    with con.cursor() as cur:
        return cur.execute(
            """
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = ? AND table_name = ?
            ORDER BY ordinal_position
            """,
            [schema, table],
        ).df()
