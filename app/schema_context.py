"""Build the schema description the LLM writes SQL against (the semantic layer).

The source of truth is the dbt docs in dbt_project/models/marts/*.yml: table and
column descriptions are written there once and reused here. Column types come
from the warehouse, and for columns marked `meta: {llm_values: true}` the actual
distinct values are listed too, so the model uses the exact Hebrew spelling.
"""

from pathlib import Path

import duckdb
import yaml

from app.config import PROJECT_ROOT

MARTS_DOCS_DIR = PROJECT_ROOT / "dbt_project" / "models" / "marts"
MARTS_SCHEMA = "marts"
MAX_LISTED_VALUES = 80  # most frequent first; enough for brands (~130 in total)


def load_docs(docs_dir: Path = MARTS_DOCS_DIR) -> list[dict]:
    """All model entries from the marts' dbt YAML files."""
    models = []
    for path in sorted(docs_dir.glob("*.yml")):
        models.extend(yaml.safe_load(path.read_text(encoding="utf-8")).get("models", []))
    return models


def _column_types(con: duckdb.DuckDBPyConnection, table: str) -> dict[str, str]:
    rows = con.execute(
        """
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema = ? AND table_name = ?
        """,
        [MARTS_SCHEMA, table],
    ).fetchall()
    return dict(rows)


def _top_values(con: duckdb.DuckDBPyConnection, table: str, column: str) -> tuple[list[str], int]:
    """Most frequent non-NULL values of a column, and how many distinct values exist."""
    rows = con.execute(
        f'SELECT "{column}" FROM {MARTS_SCHEMA}."{table}" WHERE "{column}" IS NOT NULL '
        f"GROUP BY 1 ORDER BY count(*) DESC"
    ).fetchall()
    return [r[0] for r in rows[:MAX_LISTED_VALUES]], len(rows)


def build_schema_context(con: duckdb.DuckDBPyConnection) -> str:
    """Markdown-ish description of every mart table, for the LLM's system prompt."""
    parts = []
    for model in load_docs():
        table = model["name"]
        types = _column_types(con, table)
        if not types:
            continue  # documented but not built in this warehouse
        lines = [f"### Table {MARTS_SCHEMA}.{table}", " ".join(model.get("description", "").split()), ""]
        for col in model.get("columns", []):
            name = col["name"]
            desc = " ".join(str(col.get("description", "")).split())
            line = f"- {name} ({types.get(name, '?')}): {desc}"
            if (col.get("meta") or {}).get("llm_values"):
                values, total = _top_values(con, table, name)
                shown = ", ".join(f"'{v}'" for v in values)
                more = f" (+{total - len(values)} rarer values)" if total > len(values) else ""
                line += f"\n  Values: {shown}{more}"
            lines.append(line)
        parts.append("\n".join(lines))
    return "\n\n".join(parts)
