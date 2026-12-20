"""The four pages of the app: Ask (home), Overview, Tables and SQL."""

import time
from datetime import date
from html import escape

import duckdb
import pandas as pd
import streamlit as st

from app import db
from app.agent import Answer, ask
from app.config import MAX_QUESTIONS_PER_SESSION
from app.llm import ProviderBusyError, get_llm
from app.schema_context import load_docs
from app.sql_guard import UnsafeSQLError
from app.ui.charts import bar_chart, choose_visual, format_number, line_chart, rtl_table

SUGGESTIONS = [
    "כמה רכבים חשמליים יש על הכביש?",
    "10 המותגים הנפוצים ביותר",
    "רכבים חשמליים לפי שנת ייצור",
    "מה צבע הרכב הנפוץ ביותר?",
    "איזה מותג מוביל ברכבים היברידיים?",
    "Which Tesla model is most common?",
]

SQL_EXAMPLES = {
    "10 המותגים הנפוצים": """
SELECT brand AS "מותג", count(*) AS "רכבים"
FROM marts.vehicles
GROUP BY 1
ORDER BY 2 DESC
LIMIT 10""",
    "פליטת CO2 ממוצעת לפי סוג הנעה": """
SELECT propulsion_technology AS "הנעה",
       round(avg(co2_wltp_g_km), 1) AS "CO2 ממוצע (ג'/ק\"מ)",
       count(co2_wltp_g_km) AS "רכבים עם נתון"
FROM marts.vehicles
GROUP BY 1
ORDER BY 2""",
    "הדגמים הבטוחים עם הכי הרבה רכבים": """
SELECT brand AS "מותג", commercial_name AS "דגם",
       max(safety_score) AS "ציון בטיחות", sum(vehicles_on_road) AS "על הכביש"
FROM marts.car_models
WHERE safety_score >= 7
GROUP BY 1, 2
ORDER BY 4 DESC
LIMIT 15""",
}


# --- Shared pieces -----------------------------------------------------------


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def kpi(label: str, value: str, note: str = "", share: float | None = None, css_class: str = "") -> None:
    bar = f'<div class="kpi-bar"><span style="width:{min(max(share, 0), 1) * 100:.1f}%"></span></div>' if share is not None else ""
    html(
        f'<div class="kpi {css_class}"><div class="kpi-label">{escape(label)}</div>'
        f'<div class="kpi-value">{escape(value)}</div>'
        f'<div class="kpi-note">{escape(note)}</div>{bar}</div>'
    )


def show_table(df: pd.DataFrame, height: int | None = None) -> None:
    kwargs = {"height": height} if height else {}
    st.dataframe(rtl_table(df), hide_index=True, width="stretch", **kwargs)


def chart_card(title: str, df: pd.DataFrame, label: str, value: str, horizontal: bool = True,
               height: int | None = None) -> None:
    with st.container(border=True):
        html(f'<div class="answer-title">{escape(title)}</div>')
        st.altair_chart(bar_chart(df, label, value, horizontal, height=height), width="stretch")
        with st.expander("הצגה כטבלה"):
            show_table(df)


# --- Ask (home) ----------------------------------------------------------------


def _on_suggestion() -> None:
    if st.session_state.get("suggestion"):
        st.session_state.pending = st.session_state.suggestion
        st.session_state.suggestion = None  # let the same chip be tapped again later


def _run_question(question: str, con: duckdb.DuckDBPyConnection, schema: str) -> Answer:
    try:
        return ask(question, get_llm(), con, schema)
    except ProviderBusyError:
        return Answer(question, error="המודל עמוס כרגע (מגבלת שימוש חינמית). נסו שוב בעוד דקה.")
    except RuntimeError as exc:  # e.g. missing API key
        return Answer(question, error=f"שירות השאלות לא מוגדר: {exc}")
    except Exception as exc:  # network or provider failure: show it, don't crash the page
        return Answer(question, error=f"שגיאה בפנייה למודל: {type(exc).__name__}")


def _render_visual(answer: Answer) -> None:
    df = answer.result
    visual = choose_visual(df)
    if visual.kind == "number":
        value = df.iloc[0, 0]
        col = str(visual.value_col)
        suffix = "%" if ("אחוז" in col or "%" in col or "percent" in col.lower()) else ""
        html(f'<div class="big-number">{format_number(value)}{suffix}</div>'
             f'<div class="big-number-label">{escape(col)}</div>')
    elif df.shape == (1, 1):  # a single text value, e.g. "the data has no prices"
        html(f'<div class="notice">{escape(str(df.iloc[0, 0]))}</div>')
    elif visual.kind in ("hbar", "vbar"):
        st.altair_chart(bar_chart(df, visual.label_col, visual.value_col, visual.kind == "hbar"), width="stretch")
    elif visual.kind == "line":
        st.altair_chart(line_chart(df, visual.label_col, visual.value_col), width="stretch")
    else:
        show_table(df, height=min(420, 38 + 35 * len(df)))


def render_answer(answer: Answer) -> None:
    with st.container(border=True):
        title = answer.title or answer.question
        # Show the question above the title only when the title rephrases it.
        question_line = f'<div class="answer-q">{escape(answer.question)}</div>' if title.strip() != answer.question.strip() else ""
        html(f'{question_line}<div class="answer-title">{escape(title)}</div>')
        if not answer.ok:
            html(f'<div class="notice">{escape(answer.error or "לא התקבלה תשובה.")}</div>')
            if answer.attempts:
                with st.expander("מה ניסינו"):
                    for i, attempt in enumerate(answer.attempts, 1):
                        st.caption(f"ניסיון {i}: {attempt.error or ''}")
                        if attempt.sql:
                            st.code(attempt.sql, language="sql")
            return

        # In RTL, the first column renders on the right: the answer, then its SQL.
        main, side = st.columns([3, 2], gap="large")
        with main:
            _render_visual(answer)
            if answer.explanation:
                html(f'<div class="explain">{escape(answer.explanation)}</div>')
        with side:
            html('<div class="sql-label">השאילתה שהורצה</div>')
            st.code(answer.sql, language="sql", wrap_lines=True)

        retries = len(answer.attempts) - 1
        chips = [f"{answer.seconds:.1f} שניות", answer.model, f"{len(answer.result):,} שורות"]
        chips_html = "".join(f'<span class="chip">{escape(c)}</span>' for c in chips)
        if retries:
            chips_html += f'<span class="chip warm">תוקן אוטומטית אחרי {retries} שגיאות</span>'
        html(f'<div class="meta-row">{chips_html}</div>')

        if choose_visual(answer.result).kind != "table" and answer.result.shape != (1, 1):
            with st.expander("הצגה כטבלה"):
                show_table(answer.result)
        st.download_button(
            "הורדת CSV", answer.result.to_csv(index=False).encode("utf-8-sig"),
            file_name="answer.csv", mime="text/csv", key=f"dl-{id(answer)}",
        )


def ask_page(con: duckdb.DuckDBPyConnection, schema: str, vehicles: int) -> None:
    history: list[Answer] = st.session_state.setdefault("history", [])

    html(
        '<div class="hero-title">שאלו כל דבר על <span class="accent">רכבי ישראל</span></div>'
        f'<div class="hero-sub">{vehicles / 1e6:.1f} מיליון רכבים ממאגר משרד התחבורה. '
        "שואלים בעברית או באנגלית ומקבלים תשובה, גרף, והשאילתה שמאחוריהם.</div>"
    )

    with st.form("ask", border=False, clear_on_submit=False):
        field, button = st.columns([6, 1], vertical_alignment="bottom")
        question = field.text_input(
            "שאלה", key="question_input", label_visibility="collapsed",
            placeholder="למשל: כמה טויוטות משנת 2020 יש על הכביש?",
        )
        submitted = button.form_submit_button("שאל", type="primary", width="stretch")
    st.pills("נסו לשאול", SUGGESTIONS, key="suggestion", on_change=_on_suggestion, label_visibility="collapsed")

    if submitted and question.strip():
        st.session_state.pending = question.strip()

    pending = st.session_state.pop("pending", None)
    if pending:
        used = st.session_state.get("questions_asked", 0)
        if used >= MAX_QUESTIONS_PER_SESSION:
            html(f'<div class="notice">הגעתם למכסה של {MAX_QUESTIONS_PER_SESSION} שאלות לביקור. '
                 "רעננו את הדף מאוחר יותר כדי לשאול שוב.</div>")
        else:
            st.session_state.questions_asked = used + 1
            with st.spinner("כותב שאילתה ומריץ אותה על המאגר..."):
                history.insert(0, _run_question(pending, con, schema))

    if not history:
        html('<div class="section-title">איך זה עובד</div>')
        cols = st.columns(3)
        steps = [
            ("1", "שואלים", "בשפה חופשית, בעברית או באנגלית."),
            ("2", "המודל כותב SQL", "על בסיס תיעוד העמודות, ונבדק שהשאילתה לקריאה בלבד."),
            ("3", "מקבלים תשובה", "מספר, גרף או טבלה, יחד עם השאילתה המלאה."),
        ]
        for col, (num, title, text) in zip(cols, steps):
            with col:
                kpi(f"שלב {num}", title, text, css_class="step")
        return

    render_answer(history[0])
    if len(history) > 1:
        html('<div class="section-title">שאלות קודמות</div>')
        for old in history[1:]:
            with st.expander(old.question):
                render_answer(old)


# --- Overview --------------------------------------------------------------------


def overview_page(query) -> None:
    html('<div class="hero-title" style="font-size:2.4rem">סקירה</div>'
         '<div class="hero-sub">התמונה הגדולה של צי הרכב בישראל.</div>')
    stats = query(
        f"""
        SELECT count(*) AS vehicles,
               count(DISTINCT brand) AS brands,
               avg(CASE WHEN fuel_type = 'חשמל' THEN 1 ELSE 0 END) AS ev_share,
               avg({date.today().year} - production_year) AS avg_age
        FROM marts.vehicles
        """
    ).iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi("רכבים רשומים", f"{int(stats.vehicles):,}", "פרטיים ומסחריים")
    with c2:
        kpi("מותגים", f"{int(stats.brands):,}", "על הכביש היום")
    with c3:
        kpi("חשמליים", f"{stats.ev_share * 100:.1f}%", "מכלל הרכבים", share=stats.ev_share)
    with c4:
        kpi("גיל ממוצע", f"{stats.avg_age:.1f}", "שנים מאז הייצור")

    chart_card("10 המותגים הנפוצים", query(
        'SELECT brand AS "מותג", count(*) AS "רכבים" FROM marts.vehicles '
        "WHERE brand IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 10"), "מותג", "רכבים")

    # Two short category charts side by side: similar row counts keep the cards level.
    left, right = st.columns(2, gap="medium")
    with left:
        chart_card("לפי סוג הנעה", query(
            'SELECT propulsion_technology AS "הנעה", count(*) AS "רכבים" FROM marts.vehicles '
            "WHERE propulsion_technology IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"), "הנעה", "רכבים", height=190)
    with right:
        chart_card("לפי סוג בעלות", query(
            'SELECT ownership_type AS "בעלות", count(*) AS "רכבים" FROM marts.vehicles '
            "GROUP BY 1 ORDER BY 2 DESC"), "בעלות", "רכבים", height=190)
    chart_card("רכבים חשמליים לפי שנת ייצור", query(
        'SELECT production_year AS "שנה", count(*) AS "רכבים" FROM marts.vehicles '
        "WHERE fuel_type = 'חשמל' AND production_year >= 2015 GROUP BY 1 ORDER BY 1"), "שנה", "רכבים", horizontal=False)
    chart_card("כל הרכבים לפי שנת ייצור", query(
        'SELECT production_year AS "שנה", count(*) AS "רכבים" FROM marts.vehicles '
        "WHERE production_year >= 2000 GROUP BY 1 ORDER BY 1"), "שנה", "רכבים", horizontal=False)


# --- Tables ----------------------------------------------------------------------


def tables_page(con: duckdb.DuckDBPyConnection, query) -> None:
    html('<div class="hero-title" style="font-size:2.4rem">טבלאות</div>'
         '<div class="hero-sub">אלו הטבלאות והעמודות שהמודל רואה. התיאורים מגיעים מתיעוד dbt.</div>')
    docs = {m["name"]: m for m in load_docs()}
    tables = db.list_tables(con)
    names = [f"{r.table_schema}.{r.table_name}" for r in tables.itertuples()]
    if not names:
        st.info("לא נמצאו טבלאות.")
        return
    # Open on the main table (the one most questions use), not the alphabetical first.
    default = "marts.vehicles" if "marts.vehicles" in names else names[0]
    choice = st.segmented_control("טבלה", names, default=default, key="table_choice", label_visibility="collapsed")
    choice = choice or default
    schema, table = choice.split(".", 1)
    doc = docs.get(table, {}) if schema == "marts" else {}

    row_count = query(f'SELECT count(*) AS n FROM "{schema}"."{table}"').iloc[0, 0]
    cols = db.table_columns(con, schema, table)
    descriptions = {c["name"]: " ".join(str(c.get("description", "")).split()) for c in doc.get("columns", [])}
    cols["description"] = cols["column_name"].map(descriptions).fillna("")
    cols = cols.rename(columns={"column_name": "עמודה", "data_type": "סוג", "description": "תיאור"})

    with st.container(border=True):
        html(f'<div class="answer-title">{escape(choice)}</div>'
             f'<div class="explain">{escape(" ".join(doc.get("description", "").split()))}</div>'
             f'<div class="meta-row"><span class="chip">{row_count:,} שורות</span>'
             f'<span class="chip">{len(cols)} עמודות</span></div>')
    with st.container(border=True):
        html('<div class="sql-label">עמודות</div>')
        show_table(cols, height=min(560, 38 + 35 * len(cols)))
    with st.container(border=True):
        html('<div class="sql-label">50 שורות ראשונות</div>')
        show_table(query(f'SELECT * FROM "{schema}"."{table}"', 50), height=420)


# --- SQL ---------------------------------------------------------------------------


def sql_page(con: duckdb.DuckDBPyConnection) -> None:
    html('<div class="hero-title" style="font-size:2.4rem">SQL</div>'
         '<div class="hero-sub">כתבו שאילתה בעצמכם. כל שאילתה נבדקת (SELECT או WITH בלבד), '
         "מוגבלת ל-1,000 שורות, והחיבור למאגר לקריאה בלבד.</div>")
    example = st.pills("דוגמאות", list(SQL_EXAMPLES), key="sql_example", label_visibility="collapsed")
    if example and st.session_state.get("_loaded_example") != example:
        # Load an example only when the choice changes, so edits are not overwritten.
        st.session_state._loaded_example = example
        st.session_state.sql_text = SQL_EXAMPLES[example].strip()

    with st.container(border=True):
        sql = st.text_area("SQL", key="sql_text", height=200, label_visibility="collapsed",
                           placeholder="SELECT ... FROM marts.vehicles ...")
        run = st.button("הרצה", type="primary")
    if not run:
        return
    try:
        started = time.perf_counter()
        executed, result = db.run_query(con, sql)
        elapsed = time.perf_counter() - started
    except UnsafeSQLError as exc:
        html(f'<div class="notice">השאילתה נדחתה: {escape(str(exc))}</div>')
        return
    except duckdb.Error as exc:
        html(f'<div class="notice">שגיאת DuckDB: {escape(str(exc))}</div>')
        return
    with st.container(border=True):
        html(f'<div class="meta-row"><span class="chip">{len(result):,} שורות</span>'
             f'<span class="chip">{elapsed:.2f} שניות</span></div>')
        show_table(result, height=min(480, 38 + 35 * len(result)))
        html('<div class="sql-label">השאילתה שהורצה</div>')
        st.code(executed, language="sql")
        st.download_button("הורדת CSV", result.to_csv(index=False).encode("utf-8-sig"), "result.csv", "text/csv")
