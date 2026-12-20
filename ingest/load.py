"""Load downloaded CSVs into DuckDB as raw tables."""

from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ingest.ckan import Resource
from ingest.config import RAW_SCHEMA, WAREHOUSE_PATH


def connect(path: Path = WAREHOUSE_PATH) -> duckdb.DuckDBPyConnection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA}")
    # One row per load, so we know where each raw table came from and when.
    con.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {RAW_SCHEMA}._ingest_log (
            table_name         VARCHAR,
            resource_id        VARCHAR,
            resource_name      VARCHAR,
            source_modified_at VARCHAR,
            row_count          BIGINT,
            loaded_at          TIMESTAMP
        )
        """
    )
    return con


def load_csv(
    con: duckdb.DuckDBPyConnection, csv_path: Path, table: str, resource: Resource
) -> int:
    """Replace raw.<table> with the contents of `csv_path`. Returns the row count."""
    qualified = f"{RAW_SCHEMA}.{table}"
    # The files are pipe-delimited with every value wrapped in double quotes, but
    # quotes inside values are NOT escaped: Hebrew abbreviations use gershayim, e.g.
    # "איסוזו ארה"ב". A standard CSV parser chokes on that. Values never contain
    # the '|' delimiter, so we read with quoting turned off and strip the outer
    # quotes ourselves. DuckDB still fails loudly if a row has the wrong number of
    # fields, so a stray delimiter could not slip through silently.
    #
    # all_varchar: raw tables keep the source text as published (e.g. plate numbers
    # keep their leading zeros); typing and cleaning happen later in dbt.
    con.execute(
        f"""
        CREATE OR REPLACE TABLE {qualified} AS
        SELECT nullif(regexp_replace(COLUMNS(*), '^"(.*)"$', '\\1'), '')
        FROM read_csv(?, delim='|', quote='', escape='', header=true, all_varchar=true)
        """,
        [str(csv_path)],
    )
    (row_count,) = con.execute(f"SELECT count(*) FROM {qualified}").fetchone()
    con.execute(
        f"INSERT INTO {RAW_SCHEMA}._ingest_log VALUES (?, ?, ?, ?, ?, ?)",
        [
            table,
            resource.id,
            resource.name,
            resource.last_modified,
            row_count,
            datetime.now(timezone.utc).replace(tzinfo=None),
        ],
    )
    return row_count
