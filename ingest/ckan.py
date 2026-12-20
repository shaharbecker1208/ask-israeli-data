"""Minimal client for the data.gov.il CKAN API."""

from dataclasses import dataclass

import requests

from ingest.config import CKAN_API_URL, CKAN_BASE_URL, HTTP_HEADERS, DatasetSpec, ResourceSpec


@dataclass(frozen=True)
class Resource:
    id: str
    name: str
    package_name: str
    format: str
    size: int | None
    last_modified: str | None
    url: str

    @property
    def download_url(self) -> str:
        """Anonymous download URL for this resource.

        CKAN lists file URLs on e.data.gov.il, which now redirects to a Google
        sign-in. The same file is served without login from the main domain
        under CKAN's standard /dataset/<pkg>/resource/<id>/download/ route.
        """
        filename = self.url.rsplit("/", 1)[-1]
        return f"{CKAN_BASE_URL}/dataset/{self.package_name}/resource/{self.id}/download/{filename}"


def _call(action: str, **params) -> dict:
    response = requests.get(
        f"{CKAN_API_URL}/{action}", params=params, headers=HTTP_HEADERS, timeout=30
    )
    response.raise_for_status()
    body = response.json()
    if not body.get("success"):
        raise RuntimeError(f"CKAN {action} failed: {body.get('error')}")
    return body["result"]


def find_package(spec: DatasetSpec) -> dict:
    """Run package_search and return the hit whose title matches the spec."""
    result = _call("package_search", q=spec.search_query, rows=20)
    matches = [p for p in result["results"] if spec.title_includes in p["title"]]
    if not matches:
        titles = [p["title"] for p in result["results"]]
        raise LookupError(
            f"No package for {spec.key!r} with title containing {spec.title_includes!r}. "
            f"Search returned: {titles}"
        )
    if len(matches) > 1:
        raise LookupError(f"Ambiguous match for {spec.key!r}: {[p['title'] for p in matches]}")
    return matches[0]


def pick_resource(package: dict, spec: ResourceSpec) -> Resource:
    """Pick exactly one CSV resource from the package by its name."""
    candidates = [
        r
        for r in package["resources"]
        if r.get("format", "").upper() == "CSV"
        and spec.name_includes in r["name"]
        and not (spec.name_excludes and spec.name_excludes in r["name"])
    ]
    if len(candidates) != 1:
        names = [r["name"] for r in package["resources"]]
        raise LookupError(
            f"Expected one CSV resource for table {spec.table!r} in {package['name']!r}, "
            f"found {len(candidates)}. Resources: {names}"
        )
    r = candidates[0]
    return Resource(
        id=r["id"],
        name=r["name"],
        package_name=package["name"],
        format=r["format"],
        size=int(r["size"]) if r.get("size") else None,
        last_modified=r.get("last_modified"),
        url=r["url"],
    )
