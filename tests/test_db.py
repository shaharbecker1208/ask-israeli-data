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
    with pytest.raises(UnsafeSQLError, match="disabled"):
        db.run_query(con, f"SELECT * FROM read_csv('{csv}')")


def test_missing_warehouse_has_a_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="ingest.run"):
        db.connect(tmp_path / "missing.duckdb")


def test_slow_queries_are_stopped(warehouse, monkeypatch):
    # One endless SELECT must not keep the shared server busy.
    monkeypatch.setattr(db, "QUERY_TIMEOUT_SECONDS", 0.5)
    con = db.connect(warehouse)
    with pytest.raises(db.QueryTimeoutError):
        db.run_query(con, "SELECT sum(i) FROM range(1000000000000) t(i)")
    # The connection still works afterwards.
    assert db.run_query(con, "SELECT 1 AS x")[1].x[0] == 1


def test_file_access_error_hides_server_paths(warehouse):
    con = db.connect(warehouse)
    with pytest.raises(UnsafeSQLError) as err:
        db.run_query(con, "SELECT * FROM glob('*')")
    assert str(warehouse.parent) not in str(err.value)


def test_settings_cannot_be_changed(warehouse):
    # Even past the guard, the locked configuration refuses to re-enable file access.
    con = db.connect(warehouse)
    with pytest.raises(duckdb.Error):
        con.execute("SET enable_external_access = true")


def test_download_rejects_a_file_with_the_wrong_checksum(tmp_path, monkeypatch):
    import gzip
    import io

    payload = gzip.compress(b"not the real warehouse")

    class FakeResponse:
        raw = io.BytesIO(payload)

        def raise_for_status(self):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(db.requests, "get", lambda *a, **k: FakeResponse())
    monkeypatch.setenv("WAREHOUSE_SHA256", "0" * 64)
    target = tmp_path / "demo.duckdb"
    with pytest.raises(OSError, match="checksum"):
        db.download_warehouse(target)
    assert not target.exists() and not target.with_suffix(".part").exists()
