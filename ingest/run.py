"""Ingest entry point: find datasets on data.gov.il, download them, load into DuckDB.

Usage:
    python -m ingest.run                 # download (if missing) and load everything
    python -m ingest.run --force         # re-download even if files exist
    python -m ingest.run --only car_models
"""

import argparse
import sys

from ingest import ckan
from ingest.config import DATASETS, RAW_DIR, RAW_SCHEMA, WAREHOUSE_PATH
from ingest.download import download_resource
from ingest.load import connect, load_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="re-download existing files")
    parser.add_argument(
        "--only",
        choices=[d.key for d in DATASETS],
        action="append",
        help="ingest only this dataset (repeatable)",
    )
    args = parser.parse_args(argv)

    # Windows consoles default to a legacy code page that cannot print Hebrew.
    sys.stdout.reconfigure(encoding="utf-8")

    datasets = [d for d in DATASETS if not args.only or d.key in args.only]
    con = connect()
    row_counts: dict[str, int] = {}

    for dataset in datasets:
        print(f"\n[{dataset.key}] searching data.gov.il for {dataset.search_query!r}")
        package = ckan.find_package(dataset)
        print(f"  found package: {package['name']} - {package['title']}")

        for spec in dataset.resources:
            resource = ckan.pick_resource(package, spec)
            print(f"  resource: {resource.name} (updated {resource.last_modified})")
            csv_path = download_resource(resource, RAW_DIR / f"{spec.table}.csv", force=args.force)
            print(f"    loading into {RAW_SCHEMA}.{spec.table} ...")
            row_counts[spec.table] = load_csv(con, csv_path, spec.table, resource)

    con.close()

    print(f"\nRow counts in {WAREHOUSE_PATH.name}:")
    width = max(len(f"{RAW_SCHEMA}.{t}") for t in row_counts)
    for table, count in row_counts.items():
        print(f"  {f'{RAW_SCHEMA}.{table}':<{width}}  {count:>12,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
