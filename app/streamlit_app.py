"""Shvil Rechvei Israel (Ask Israeli Data): Streamlit entry point.

Run from the project root:
    streamlit run app/streamlit_app.py
"""

import sys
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

st.set_page_config(page_title="שביל רכבי ישראל", page_icon=str(theme.LOGO_PNG), layout="wide")
theme.apply()


# The caches are keyed by the pinned data release, so pushing a new DEMO_DATA_TAG
# loads the new data even though Streamlit Cloud keeps the server process running.
@st.cache_resource(show_spinner=False, max_entries=1)
def get_connection(data_tag: str) -> duckdb.DuckDBPyConnection:
    # Locally the warehouse comes from the ingest + dbt. On the hosted demo it is
    # downloaded from the pinned data release (once per release; cached).
    with st.spinner("טוען את הנתונים. בהפעלה ראשונה זה מוריד כ-100MB ולוקח עד דקה..."):
        path = db.resolve_warehouse()
    return db.connect(path)


@st.cache_resource(show_spinner=False, max_entries=1)
def get_schema(data_tag: str) -> str:
    return build_schema_context(get_connection(data_tag))


@st.cache_data(show_spinner=False)
def _cached_query(sql: str, max_rows: int, data_tag: str) -> pd.DataFrame:
    return db.run_query(get_connection(data_tag), sql, max_rows)[1]


def query(sql: str, max_rows: int = DEFAULT_MAX_ROWS) -> pd.DataFrame:
    """Run app-defined SQL (still guarded) and cache the result."""
    return _cached_query(sql, max_rows, db.DEMO_DATA_TAG)


try:
    con = get_connection(db.DEMO_DATA_TAG)
    updated_raw = query("SELECT max(source_modified_at) AS updated FROM raw._ingest_log").iloc[0, 0]
except (OSError, duckdb.Error) as exc:  # OSError covers a failed download
    st.error(f"לא ניתן לטעון את הנתונים: {exc}")
    st.stop()

updated = str(updated_raw)[:10] if updated_raw else ""
updated_he = ".".join(reversed(updated.split("-"))) if updated else "לא ידוע"

# Sticky top bar: the wordmark on the right, navigation on the left.
with st.container(key="topnav", horizontal=True, vertical_alignment="center"):
    pages.html(f'<div class="brand"><img class="brand-mark" src="{theme.LOGO_DATA_URI}" alt="">'
               f"{theme.WORDMARK}</div>")
    page = st.segmented_control("ניווט", pages.PAGES, default=pages.PAGES[0], key="nav",
                                label_visibility="collapsed") or pages.PAGES[0]

# Open each page at its top (Streamlit would keep the previous page's scroll position).
if st.session_state.get("_shown_page", page) != page:
    pages.scroll_to(None)
st.session_state._shown_page = page

if page == pages.PAGES[0]:
    pages.story_page(query, updated_he, db.DEMO_DATA_TAG)
elif page == pages.ASK_PAGE:
    pages.ask_page(con, get_schema(db.DEMO_DATA_TAG), query)
else:
    pages.dev_page(con, query)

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
