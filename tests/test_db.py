"""The database layer: read-only, sandboxed, and every query goes through the guard."""

import duckdb
import pytest

from app import db
from app.sql_guard import UnsafeSQLError


@pytest.fixture
def warehouse(tmp_path):
    """A tiny stand-in for the warehouse, plus a CSV file next to it."""
    path = tmp_path / "warehouse.duckdb"
    con = duckdb.connect(str(path))
    con.execute("CREATE SCHEMA marts")
    con.execute("CREATE TABLE marts.vehicles AS SELECT range AS id, 'טויוטה' AS brand FROM range(5)")
    con.close()
    (tmp_path / "secret.csv").write_text("a,b\n1,2\n")
    return path


def test_runs_guarded_queries(warehouse):
    con = db.connect(warehouse)
    executed, df = db.run_query(con, "SELECT count(*) AS n FROM marts.vehicles")
    assert df.n[0] == 5
    assert executed.endswith("LIMIT 1000")


def test_rejects_writes_before_they_reach_the_database(warehouse):
    con = db.connect(warehouse)
    with pytest.raises(UnsafeSQLError):
        db.run_query(con, "DELETE FROM marts.vehicles")


def test_connection_is_read_only(warehouse):
    con = db.connect(warehouse)
    with pytest.raises(duckdb.Error):
        con.execute("CREATE TABLE marts.x AS SELECT 1")


def test_cannot_read_files_from_disk(warehouse):
    # A valid SELECT, so the guard lets it through: the connection itself must block it.
    con = db.connect(warehouse)
    csv = (warehouse.parent / "secret.csv").as_posix()
    with pytest.raises(duckdb.Error):
        db.run_query(con, f"SELECT * FROM read_csv('{csv}')")


def test_missing_warehouse_has_a_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="ingest.run"):
        db.connect(tmp_path / "missing.duckdb")
