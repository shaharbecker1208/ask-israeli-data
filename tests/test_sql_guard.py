"""The SQL guard: only a single SELECT/WITH query gets through, always row-limited."""

import duckdb
import pytest

from app.sql_guard import UnsafeSQLError, guard


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "select brand, count(*) from marts.vehicles group by 1",
        "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
        "-- a leading comment\nSELECT 1",
        "/* block comment */ SELECT 1",
        "SELECT 1;",
        "SELECT 1 -- trailing comment",
    ],
)
def test_allows_read_only_queries(sql):
    assert guard(sql).startswith("SELECT * FROM (")


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   ",
        "DROP TABLE marts.vehicles",
        "SELECT 1; DROP TABLE marts.vehicles",
        "INSERT INTO t VALUES (1)",
        "UPDATE t SET x = 1",
        "DELETE FROM t",
        "CREATE TABLE t AS SELECT 1",
        "COPY (SELECT 1) TO 'out.csv'",
        "ATTACH 'other.duckdb'",
        "PRAGMA version",           # DuckDB rewrites this to a SELECT internally
        "FROM marts.vehicles",      # DuckDB's FROM-first shorthand counts as SELECT
        "SUMMARIZE marts.vehicles",
        "EXPLAIN SELECT 1",
        "SELEC 1",                  # does not parse
    ],
)
def test_rejects_everything_else(sql):
    with pytest.raises(UnsafeSQLError):
        guard(sql)


def test_caps_rows_even_with_a_larger_inner_limit():
    con = duckdb.connect()
    rows = con.sql(guard("SELECT * FROM range(100) LIMIT 50", max_rows=10)).fetchall()
    assert len(rows) == 10


def test_smaller_inner_limit_still_wins():
    con = duckdb.connect()
    rows = con.sql(guard("SELECT * FROM range(100) LIMIT 3", max_rows=10)).fetchall()
    assert len(rows) == 3


def test_trailing_comment_does_not_swallow_the_wrapper():
    con = duckdb.connect()
    assert con.sql(guard("SELECT 42 AS answer -- the answer")).fetchone() == (42,)
