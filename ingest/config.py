"""Paths, API settings and the datasets this project ingests."""

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
WAREHOUSE_PATH = PROJECT_ROOT / "data" / "warehouse.duckdb"

CKAN_BASE_URL = "https://data.gov.il"
CKAN_API_URL = f"{CKAN_BASE_URL}/api/3/action"

# data.gov.il sits behind a CDN that answers 403 to non-browser user agents,
# so we present a generic browser UA (no personal or project details).
HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    )
}

RAW_SCHEMA = "raw"


@dataclass(frozen=True)
class ResourceSpec:
    """One CSV resource inside a CKAN package, and the raw table it loads into."""

    table: str
    # The resource is picked by its (Hebrew) name: it must contain `name_includes`
    # and must not contain `name_excludes`.
    name_includes: str = ""
    name_excludes: str = ""


@dataclass(frozen=True)
class DatasetSpec:
    """A CKAN package found via package_search, plus the resources we want from it."""

    key: str
    search_query: str
    # Substring the package title must contain, to pick the right search hit.
    title_includes: str
    resources: tuple[ResourceSpec, ...]


DATASETS: tuple[DatasetSpec, ...] = (
    DatasetSpec(
        key="private_vehicles",
        search_query="מספרי רישוי כלי רכב פרטיים ומסחריים",
        title_includes="מספרי רישוי של כלי רכב פרטיים ומסחריים",
        resources=(
            # Main registry: one row per vehicle (plate, model, year, colour, fuel...).
            ResourceSpec(table="private_vehicles", name_excludes="המשך"),
            # "Continuation" file: NOT more rows but extra columns (tyres, tow hook)
            # for the same vehicles, keyed by mispar_rechev. Kept as its own table.
            ResourceSpec(table="private_vehicles_extra", name_includes="המשך"),
        ),
    ),
    DatasetSpec(
        key="car_models",
        search_query="WLTP",
        title_includes="תוצרים ודגמים",
        resources=(
            # Model catalogue with WLTP emissions. The package also holds an unrelated
            # "vehicle counts by model" file, which we skip.
            ResourceSpec(table="car_models", name_includes="WLTP"),
        ),
    ),
)
