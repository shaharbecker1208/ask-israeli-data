"""Package the warehouse as one compressed file for the hosted demo.

The hosted app (Streamlit Community Cloud) cannot run the 1.2 GB ingest, and
GitHub rejects files over 100 MB, so the warehouse is published as a GitHub
Release asset instead. The app downloads it on first start (see app/db.py).

Usage:
    python -m ingest.build_demo
    gh release create data-<date> data/demo/warehouse.duckdb.gz --title "Demo data <date>"
"""

import gzip
import shutil

import duckdb

from ingest.config import PROJECT_ROOT, WAREHOUSE_PATH

DEMO_DIR = PROJECT_ROOT / "data" / "demo"
DEMO_DB = DEMO_DIR / "warehouse.duckdb"
DEMO_GZ = DEMO_DIR / "warehouse.duckdb.gz"


def main() -> int:
    if not WAREHOUSE_PATH.exists():
        raise SystemExit(f"{WAREHOUSE_PATH} not found. Run `python -m ingest.run` first.")
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    DEMO_DB.unlink(missing_ok=True)

    # The hosted app only queries the dbt marts (plus the ingest log for the
    # "updated" date), so the raw and staging layers are left out. Copying into a
    # fresh file also drops space left behind by earlier CREATE OR REPLACE runs.
    con = duckdb.connect(str(DEMO_DB))
    # ATTACH does not accept a bound parameter, so quote the path as a literal.
    src_path = str(WAREHOUSE_PATH).replace("'", "''")
    con.execute(f"ATTACH '{src_path}' AS src (READ_ONLY)")
    marts = [r[0] for r in con.execute(
        "SELECT table_name FROM duckdb_tables() WHERE database_name = 'src' AND schema_name = 'marts'"
    ).fetchall()]
    if not marts:
        raise SystemExit(
            "No marts tables found. Run dbt first: "
            "dbt build --project-dir dbt_project --profiles-dir dbt_project"
        )
    con.execute("CREATE SCHEMA marts")
    con.execute("CREATE SCHEMA raw")
    for table in marts:
        con.execute(f'CREATE TABLE marts."{table}" AS SELECT * FROM src.marts."{table}"')
    con.execute("CREATE TABLE raw._ingest_log AS SELECT * FROM src.raw._ingest_log")
    con.execute("CHECKPOINT")
    con.close()
    print(f"Copied marts: {', '.join(marts)}")

    with open(DEMO_DB, "rb") as src, gzip.open(DEMO_GZ, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, length=4 * 1024 * 1024)

    print(f"{DEMO_DB.name}: {DEMO_DB.stat().st_size / 1e6:,.0f} MB")
    print(f"{DEMO_GZ.name}: {DEMO_GZ.stat().st_size / 1e6:,.0f} MB  <- upload this to a GitHub Release")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
