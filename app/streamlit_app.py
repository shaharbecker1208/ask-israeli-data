"""Ask Israeli Data: Streamlit entry point.

Run from the project root:
    streamlit run app/streamlit_app.py
"""

import sys
from html import escape
from pathlib import Path

# `streamlit run` puts this file's folder on sys.path, not the project root;
# add the root so `from app...` imports work the same as everywhere else.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import duckdb  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import db  # noqa: E402
from app.schema_context import build_schema_context  # noqa: E402
from app.sql_guard import DEFAULT_MAX_ROWS  # noqa: E402
from app.ui import pages, theme  # noqa: E402

REPO_URL = "https://github.com/shaharbecker1208/ask-israeli-data"
AUTHOR_URL = "https://github.com/shaharbecker1208"

st.set_page_config(page_title="שאלו את הנתונים · רכבי ישראל", page_icon=str(theme.LOGO_PNG), layout="wide")
theme.apply()


@st.cache_resource(show_spinner=False)
def get_connection() -> duckdb.DuckDBPyConnection:
    # Locally the warehouse comes from the ingest + dbt. On the hosted demo it is
    # downloaded from the pinned data release (once per server process; cached).
    with st.spinner("טוען את הנתונים. בהפעלה ראשונה זה מוריד כ-100MB ולוקח עד דקה..."):
        path = db.resolve_warehouse()
    return db.connect(path)


@st.cache_resource(show_spinner=False)
def get_schema() -> str:
    return build_schema_context(get_connection())


@st.cache_data(show_spinner=False)
def query(sql: str, max_rows: int = DEFAULT_MAX_ROWS) -> pd.DataFrame:
    """Run app-defined SQL (still guarded) and cache the result."""
    return db.run_query(get_connection(), sql, max_rows)[1]


try:
    con = get_connection()
    stats = query(
        """
        SELECT (SELECT count(*) FROM marts.vehicles) AS vehicles,
               (SELECT max(source_modified_at) FROM raw._ingest_log) AS updated
        """
    ).iloc[0]
except (OSError, duckdb.Error) as exc:  # OSError covers a failed download
    st.error(f"לא ניתן לטעון את הנתונים: {exc}")
    st.stop()

updated = str(stats.updated)[:10] if stats.updated else ""
updated_he = ".".join(reversed(updated.split("-"))) if updated else "לא ידוע"
pages.html(
    '<div class="topbar">'
    f'<div class="brand"><img class="brand-mark" src="{theme.LOGO_DATA_URI}" alt="">שאלו את הנתונים</div>'
    f'<div class="topbar-meta">משרד התחבורה · עודכן {escape(updated_he)} · '
    f'<a href="{REPO_URL}" target="_blank">GitHub</a></div>'
    "</div>"
)

PAGES = ["שאלה", "סקירה", "טבלאות", "SQL"]
page = st.segmented_control("ניווט", PAGES, default=PAGES[0], key="nav", label_visibility="collapsed") or PAGES[0]

if page == "שאלה":
    pages.ask_page(con, get_schema(), int(stats.vehicles))
elif page == "סקירה":
    pages.overview_page(query)
elif page == "טבלאות":
    pages.tables_page(con, query)
else:
    pages.sql_page(con)

pages.html(
    '<div class="footer">'
    f'<a class="signature" href="{AUTHOR_URL}" target="_blank">'
    f'<img src="{theme.LOGO_DATA_URI}" alt="">'
    '<span class="signature-text"><span class="signature-by">עוצב ונבנה על ידי</span>'
    '<span class="signature-name">שחר בקר</span></span></a>'
    '<div class="footer-meta">נתונים: <a href="https://data.gov.il" target="_blank">data.gov.il</a> '
    f'(משרד התחבורה) · קוד פתוח ב-<a href="{REPO_URL}" target="_blank">GitHub</a></div>'
    "</div>"
)
