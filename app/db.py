"""Read-only access to the DuckDB warehouse."""

import gzip
import hashlib
import os
import shutil
import threading
from pathlib import Path

import duckdb
import pandas as pd
import requests

from app.sql_guard import DEFAULT_MAX_ROWS, UnsafeSQLError, guard

# Longest a single query may run. Without it one SELECT (say, a sum over a trillion-row
# range()) would keep the shared server busy for everyone.
QUERY_TIMEOUT_SECONDS = 15


class QueryTimeoutError(UnsafeSQLError):
    """The query ran longer than QUERY_TIMEOUT_SECONDS and was stopped."""

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
# Built locally by `python -m ingest.run` + dbt.
WAREHOUSE_PATH = DATA_DIR / "warehouse.duckdb"
# Downloaded copy for the hosted demo. Kept apart so a local warehouse is never overwritten.
DEMO_WAREHOUSE_PATH = DATA_DIR / "demo_warehouse.duckdb"

# The demo data release this code expects (built by `python -m ingest.build_demo`).
# Pinned rather than "latest" so code and data change together: bump the tag when
# the marts' schema changes and publish a matching release.
DEMO_DATA_TAG = "data-2026-12-21"
# SHA-256 of that release's warehouse.duckdb.gz (GitHub shows it as the asset's digest).
# The download is checked against it, so a swapped or corrupted file is never opened.
DEMO_DATA_SHA256 = "cc5d811359731c06066d5f3d1d0a644e6749dfee9f21bf407f3795225c9ceeab"
DEFAULT_WAREHOUSE_URL = (
    "https://github.com/shaharbecker1208/ask-israeli-data/releases/download/"
    f"{DEMO_DATA_TAG}/warehouse.duckdb.gz"
)


class _HashingReader:
    """Wraps a stream and hashes every byte read through it."""

    def __init__(self, raw):
        self._raw = raw
        self.sha256 = hashlib.sha256()

    def read(self, size: int = -1) -> bytes:
        data = self._raw.read(size)
        self.sha256.update(data)
        return data


def download_warehouse(path: Path = DEMO_WAREHOUSE_PATH) -> None:
    """Download, verify and unzip the published warehouse to `path`."""
    url = os.getenv("WAREHOUSE_URL", DEFAULT_WAREHOUSE_URL)
    # A custom URL brings its own checksum (or none); the default release is pinned.
    expected = os.getenv("WAREHOUSE_SHA256") or (DEMO_DATA_SHA256 if url == DEFAULT_WAREHOUSE_URL else None)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        response.raw.decode_content = True
        # Unzip while streaming, so the compressed file never sits on disk.
        hashed = _HashingReader(response.raw)
        with gzip.GzipFile(fileobj=hashed) as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst, length=4 * 1024 * 1024)
        hashed.read()  # the gzip reader can stop before the stream's last bytes
    if expected and hashed.sha256.hexdigest() != expected.lower():
        tmp.unlink(missing_ok=True)
        raise OSError(f"The downloaded warehouse does not match its checksum ({url}).")
    tmp.replace(path)  # only a complete, verified download gets the real name
    path.with_suffix(".version").write_text(DEMO_DATA_TAG, encoding="utf-8")


def _has_marts(path: Path) -> bool:
    """True if the file is a warehouse with the dbt marts built."""
    try:
        con = connect(path)
    except (OSError, duckdb.Error):
        return False
    try:
        return con.execute(
            "SELECT count(*) FROM duckdb_tables() WHERE schema_name = 'marts' AND table_name = 'vehicles'"
        ).fetchone()[0] == 1
    finally:
        con.close()


def resolve_warehouse() -> Path:
    """The warehouse file to use: the local build if it has the marts, else the demo copy.

    The demo copy is downloaded when missing or when it comes from a different
    release than DEMO_DATA_TAG (e.g. after a redeploy with newer code).
    """
    if WAREHOUSE_PATH.exists() and _has_marts(WAREHOUSE_PATH):
        return WAREHOUSE_PATH
    marker = DEMO_WAREHOUSE_PATH.with_suffix(".version")
    current = marker.read_text(encoding="utf-8").strip() if marker.exists() else None
    if not DEMO_WAREHOUSE_PATH.exists() or current != DEMO_DATA_TAG:
        download_warehouse(DEMO_WAREHOUSE_PATH)
    return DEMO_WAREHOUSE_PATH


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
        config={
            "enable_external_access": False,
            # Keeps DuckDB well inside the ~2.7 GB a free hosted app gets.
            "memory_limit": "1GB",
            # No extension may be installed or loaded behind our back.
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
            # Freeze all of the above: no query can switch them back on.
            "lock_configuration": True,
        },
    )


def run_query(
    con: duckdb.DuckDBPyConnection, sql: str, max_rows: int = DEFAULT_MAX_ROWS
) -> tuple[str, pd.DataFrame]:
    """Guard `sql`, run it, and return (the SQL actually executed, the result)."""
    safe_sql = guard(sql, max_rows=max_rows)
    # A cursor per query: Streamlit serves sessions from several threads, and a
    # DuckDB connection must not be used from more than one thread at a time.
    with con.cursor() as cur:
        timer = threading.Timer(QUERY_TIMEOUT_SECONDS, cur.interrupt)
        timer.start()
        try:
            return safe_sql, cur.execute(safe_sql).df()
        except duckdb.InterruptException as exc:
            raise QueryTimeoutError(
                f"The query ran longer than {QUERY_TIMEOUT_SECONDS} seconds and was stopped."
            ) from exc
        except duckdb.PermissionException as exc:
            # DuckDB's message names server paths; the user only needs the rule.
            raise UnsafeSQLError("Access to files, the network and settings is disabled.") from exc
        finally:
            timer.cancel()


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
