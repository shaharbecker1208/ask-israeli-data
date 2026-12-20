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

    # Copying into a fresh file drops space left behind by earlier
    # CREATE OR REPLACE runs, so the published file is as small as possible.
    con = duckdb.connect(str(DEMO_DB))
    # ATTACH does not accept a bound parameter, so quote the path as a literal.
    src_path = str(WAREHOUSE_PATH).replace("'", "''")
    con.execute(f"ATTACH '{src_path}' AS src (READ_ONLY)")
    con.execute(f"COPY FROM DATABASE src TO {DEMO_DB.stem}")
    con.execute("CHECKPOINT")
    con.close()

    with open(DEMO_DB, "rb") as src, gzip.open(DEMO_GZ, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, length=4 * 1024 * 1024)

    print(f"{DEMO_DB.name}: {DEMO_DB.stat().st_size / 1e6:,.0f} MB")
    print(f"{DEMO_GZ.name}: {DEMO_GZ.stat().st_size / 1e6:,.0f} MB  <- upload this to a GitHub Release")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
