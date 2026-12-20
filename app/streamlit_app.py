"""Streamlit UI for exploring the warehouse.

Run from the project root:
    streamlit run app/streamlit_app.py
"""

import sys
import time
from pathlib import Path

# `streamlit run` puts this file's folder on sys.path, not the project root;
# add the root so `from app...` imports work the same as everywhere else.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt  # noqa: E402  (ships with Streamlit)
import duckdb  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import db  # noqa: E402
from app.sql_guard import DEFAULT_MAX_ROWS, UnsafeSQLError  # noqa: E402

BAR_COLOR = "#257de0"  # single-series bars: one hue, so no legend is needed

EXAMPLE_QUERIES = {
    "Top 10 manufacturers": """
SELECT tozeret_nm AS manufacturer, count(*) AS vehicles
FROM raw.private_vehicles
GROUP BY 1
ORDER BY vehicles DESC
LIMIT 10""",
    "Most common car colours": """
SELECT tzeva_rechev AS colour, count(*) AS vehicles
FROM raw.private_vehicles
GROUP BY 1
ORDER BY vehicles DESC
LIMIT 10""",
    "Electric vehicles by production year": """
SELECT shnat_yitzur AS year, count(*) AS vehicles
FROM raw.private_vehicles
WHERE sug_delek_nm = 'חשמל'
GROUP BY 1
ORDER BY 1""",
    "Join registry to models (CO2 of top models)": """
WITH models AS (
    -- one row per model code, manufacturer and year
    SELECT tozeret_cd, degem_cd, shnat_yitzur,
           any_value(kinuy_mishari) AS model_name,
           any_value(TRY_CAST(CO2_WLTP AS DOUBLE)) AS co2_wltp
    FROM raw.car_models
    GROUP BY ALL
)
SELECT m.model_name, count(*) AS vehicles, round(avg(m.co2_wltp), 1) AS avg_co2_wltp
FROM raw.private_vehicles v
JOIN models m
  ON ltrim(v.tozeret_cd, '0') = ltrim(m.tozeret_cd, '0')
 AND ltrim(v.degem_cd, '0')   = ltrim(m.degem_cd, '0')
 AND v.shnat_yitzur          = m.shnat_yitzur
GROUP BY 1
ORDER BY vehicles DESC
LIMIT 15""",
}


st.set_page_config(page_title="Ask Israeli Data", page_icon="🚗", layout="wide")


@st.cache_resource(show_spinner=False)
def get_connection() -> duckdb.DuckDBPyConnection:
    # Locally the warehouse comes from `python -m ingest.run`. On the hosted demo it
    # is missing at first start, so fetch the published copy once. cache_resource
    # makes this run once per server process, not once per visitor.
    if not db.WAREHOUSE_PATH.exists():
        with st.spinner("First start: downloading the data (about 140 MB, takes up to a minute)..."):
            db.download_warehouse()
    return db.connect()


@st.cache_data(show_spinner=False)
def query(sql: str, max_rows: int = DEFAULT_MAX_ROWS) -> pd.DataFrame:
    """Run trusted, app-defined SQL (still guarded) and cache the result."""
    return db.run_query(get_connection(), sql, max_rows)[1]


def bar_chart(df: pd.DataFrame, category: str, value: str, horizontal: bool = True) -> alt.Chart:
    """Thin single-hue bars with a tooltip per bar."""
    value_enc = alt.X(value, type="quantitative", title=None, axis=alt.Axis(format="~s", grid=True))
    if horizontal:
        cat_enc = alt.Y(category, type="nominal", sort="-x", title=None)
        enc = {"x": value_enc, "y": cat_enc}
        corners = {"cornerRadiusTopRight": 4, "cornerRadiusBottomRight": 4}
    else:
        cat_enc = alt.X(category, type="ordinal", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True))
        enc = {"x": cat_enc, "y": alt.Y(value, type="quantitative", title=None, axis=alt.Axis(format="~s"))}
        corners = {"cornerRadiusTopLeft": 4, "cornerRadiusTopRight": 4}
    return (
        alt.Chart(df)
        .mark_bar(color=BAR_COLOR, **corners)
        .encode(
            **enc,
            tooltip=[alt.Tooltip(category, title=category), alt.Tooltip(value, format=",", title=value)],
        )
        .configure_view(stroke=None)
        .configure_axis(domain=False, ticks=False, gridOpacity=0.35)
    )


def chart_with_table(title: str, df: pd.DataFrame, category: str, value: str, horizontal: bool = True, height: int = 380):
    st.markdown(f"**{title}**")
    st.altair_chart(bar_chart(df, category, value, horizontal).properties(height=height), width="stretch")
    with st.expander("Show as table"):
        st.dataframe(df, hide_index=True, width="stretch")


# --- Pages -------------------------------------------------------------------


def overview_page():
    stats = query(
        """
        SELECT
            (SELECT count(*) FROM raw.private_vehicles)                AS vehicles,
            (SELECT count(DISTINCT tozeret_nm) FROM raw.private_vehicles) AS manufacturers,
            (SELECT count(*) FROM raw.car_models)                       AS model_rows,
            (SELECT max(source_modified_at) FROM raw._ingest_log)        AS source_updated
        """
    ).iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Registered vehicles", f"{stats.vehicles:,}")
    c2.metric("Manufacturers", f"{stats.manufacturers:,}")
    c3.metric("Model catalogue rows", f"{stats.model_rows:,}")
    c4.metric("Source updated", str(stats.source_updated)[:10] if stats.source_updated else "unknown")

    left, right = st.columns(2)
    with left:
        top_makes = query(
            """
            SELECT tozeret_nm AS manufacturer, count(*) AS vehicles
            FROM raw.private_vehicles GROUP BY 1 ORDER BY 2 DESC LIMIT 15
            """
        )
        chart_with_table("Top 15 manufacturers", top_makes, "manufacturer", "vehicles", height=420)
    with right:
        fuel = query(
            """
            SELECT coalesce(sug_delek_nm, 'לא ידוע') AS fuel, count(*) AS vehicles
            FROM raw.private_vehicles GROUP BY 1 ORDER BY 2 DESC
            """
        )
        chart_with_table("Vehicles by fuel type", fuel, "fuel", "vehicles", height=420)

    by_year = query(
        """
        SELECT TRY_CAST(shnat_yitzur AS INTEGER) AS year, count(*) AS vehicles
        FROM raw.private_vehicles
        WHERE TRY_CAST(shnat_yitzur AS INTEGER) >= 1990
        GROUP BY 1 ORDER BY 1
        """
    )
    chart_with_table("Vehicles on the road by production year (1990+)", by_year, "year", "vehicles", horizontal=False, height=300)


def browse_page():
    tables = db.list_tables(get_connection())
    names = [f"{r.table_schema}.{r.table_name}" for r in tables.itertuples()]
    choice = st.selectbox("Table", names)
    if not choice:
        return
    schema, table = choice.split(".", 1)

    cols = db.table_columns(get_connection(), schema, table)
    (row_count,) = query(f'SELECT count(*) FROM "{schema}"."{table}"').iloc[0]
    st.caption(f"{row_count:,} rows · {len(cols)} columns")

    left, right = st.columns([1, 3])
    with left:
        st.markdown("**Columns**")
        st.dataframe(cols, hide_index=True, width="stretch", height=520)
    with right:
        st.markdown("**First 100 rows**")
        st.dataframe(query(f'SELECT * FROM "{schema}"."{table}"', 100), hide_index=True, width="stretch", height=520)


def sql_page():
    st.markdown(
        "Write a read-only query (SELECT or WITH). Every query is checked and capped at "
        f"{DEFAULT_MAX_ROWS:,} rows, and the connection cannot write or read files."
    )
    example = st.selectbox("Start from an example", ["(blank)", *EXAMPLE_QUERIES])
    if st.session_state.get("_example") != example:
        # Load the chosen example into the editor only when the selection changes,
        # so edits are not overwritten on every rerun.
        st.session_state["_example"] = example
        st.session_state["sql_text"] = EXAMPLE_QUERIES.get(example, "").strip()

    sql = st.text_area("SQL", key="sql_text", height=220, placeholder="SELECT ... FROM raw.private_vehicles ...")
    if not st.button("Run query", type="primary"):
        return

    try:
        started = time.perf_counter()
        executed_sql, result = db.run_query(get_connection(), sql)
        elapsed = time.perf_counter() - started
    except UnsafeSQLError as exc:
        st.error(f"Query rejected: {exc}")
        return
    except duckdb.Error as exc:
        st.error(f"DuckDB error: {exc}")
        return

    sql_col, result_col = st.columns([2, 3])
    with sql_col:
        st.markdown("**SQL that ran**")
        st.code(executed_sql, language="sql")
    with result_col:
        st.markdown(f"**Result** · {len(result):,} rows · {elapsed:.2f}s")
        st.dataframe(result, hide_index=True, width="stretch")
        st.download_button("Download CSV", result.to_csv(index=False).encode("utf-8-sig"), "result.csv", "text/csv")


# --- Layout ------------------------------------------------------------------

st.title("Ask Israeli Data")
st.caption(
    "Israel's Ministry of Transport vehicle registry and model catalogue, from data.gov.il. "
    "Asking questions in plain Hebrew or English is coming once the LLM layer lands."
)

try:
    get_connection()
except (FileNotFoundError, OSError) as exc:  # OSError covers a failed download
    st.error(f"Could not load the data: {exc}")
    st.stop()

overview_tab, browse_tab, sql_tab = st.tabs(["Overview", "Browse tables", "SQL"])
with overview_tab:
    overview_page()
with browse_tab:
    browse_page()
with sql_tab:
    sql_page()
