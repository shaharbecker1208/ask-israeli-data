"""The app's pages: the story (home), Ask, and a low-key page for developers."""

import json
import time
from html import escape

import duckdb
import pandas as pd
import streamlit as st

from app import db, sql_guard
from app.agent import Answer, ask
from app.config import MAX_QUESTION_CHARS, MAX_QUESTIONS_PER_10_MIN, MAX_QUESTIONS_PER_SESSION, SHOW_DEV_PAGE
from app.llm import ProviderBusyError, get_llm
from app.ratelimit import SlidingWindowLimiter
from app.schema_context import load_docs
from app.sql_guard import UnsafeSQLError
from app.ui import story
from app.ui.charts import bar_chart, choose_visual, format_number, line_chart, rtl_table

PAGES = ["הסיפור", "שאלו"] + (["למפתחים"] if SHOW_DEV_PAGE else [])
ASK_PAGE = PAGES[1]

# Shown on the Ask page before the first question: a real answer, computed from the data
# with this fixed SQL (no LLM call), so visitors see what an answer looks like.
EXAMPLE = {
    "question": "אילו מותגים מובילים ברכבים חשמליים?",
    "title": "המותגים המובילים ברכבים חשמליים",
    "explanation": "ספירת הרכבים החשמליים הרשומים, לפי מותג.",
    "sql": """
SELECT brand AS "מותג", count(*) AS "רכבים חשמליים"
FROM marts.vehicles
WHERE propulsion_technology = 'רכב חשמלי'
GROUP BY 1
ORDER BY 2 DESC
LIMIT 8""",
}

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


# Shared by every visitor of this server process (module state outlives sessions).
SITE_LIMITER = SlidingWindowLimiter(MAX_QUESTIONS_PER_10_MIN, window=600)

# --- Shared pieces -----------------------------------------------------------


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def show_table(df: pd.DataFrame, height: int | None = None) -> None:
    kwargs = {"height": height} if height else {}
    st.dataframe(rtl_table(df), hide_index=True, width="stretch", **kwargs)


def csv_bytes(df: pd.DataFrame) -> bytes:
    """The result as CSV for Excel. Text cells that start like a formula get a leading
    apostrophe, so opening the file never runs a formula (CSV injection)."""
    safe = df.map(lambda v: f"'{v}" if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v)
    return safe.to_csv(index=False).encode("utf-8-sig")


def scroll_to(selector: str | None) -> None:
    """Scroll the page to the first element matching `selector`, or to the top.

    Streamlit keeps the scroll position across reruns, so a new page would open
    halfway down, and on a phone a new answer would sit below the fold.
    """
    st.session_state._scrolls = st.session_state.get("_scrolls", 0) + 1  # new text, so it runs again
    js = f"""
    (function go(tries) {{
      const main = document.querySelector('[data-testid="stMain"]');
      const sel = {json.dumps(selector)};
      const el = sel ? document.querySelector(sel) : null;
      if (!main || (sel && !el)) {{ if (tries > 0) setTimeout(() => go(tries - 1), 100); return; }}
      if (!el) {{ main.scrollTo({{ top: 0 }}); return; }}
      // Wait a moment for the chart to take its height, so the answer lands at the top.
      setTimeout(() => main.scrollTo({{
        top: el.getBoundingClientRect().top + main.scrollTop - 80, behavior: "smooth" }}), 350);
    }})(30); // {st.session_state._scrolls}
    """
    with st.container(key="scroll_js"):
        st.html(f"<script>{js}</script>", unsafe_allow_javascript=True)


def page_header(title: str, lead: str) -> None:
    html(f'<div class="page-title">{escape(title)}</div><div class="page-lead">{escape(lead)}</div>')


# --- Asking ----------------------------------------------------------------------
# Questions can start on the story page or the Ask page; both hand the question to
# the Ask page through session_state["pending"], which runs it and shows the answer.


def _go_ask(question: str | None) -> None:
    if question and question.strip():
        st.session_state.pending = question.strip()
        st.session_state.nav = ASK_PAGE  # allowed: callbacks run before widgets are drawn


def _on_submit(key: str) -> None:
    _go_ask(st.session_state.get(key))


def question_box(key: str) -> None:
    """The question field and its button. It submits via a callback, because changing
    the page (session_state.nav) is only allowed there."""
    with st.form(f"form_{key}", border=False):
        field, button = st.columns([6, 1], vertical_alignment="bottom")
        field.text_input("שאלה", key=key, label_visibility="collapsed", max_chars=MAX_QUESTION_CHARS,
                         placeholder="למשל: כמה טסלות יש על הכביש?")
        button.form_submit_button("שאלו", type="primary", width="stretch", on_click=_on_submit, args=(key,))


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


def render_answer(answer: Answer, tag: str = "") -> None:
    with st.container(key=f"answer_{id(answer)}"):
        title = answer.title or answer.question
        # Show the question above the title only when the title rephrases it.
        rephrased = title.strip() != answer.question.strip()
        question_line = f'<div class="answer-q">{escape(answer.question)}</div>' if rephrased else ""
        tag_html = f'<div class="example-tag">{escape(tag)}</div>' if tag else ""
        html(f'<div class="answer-head">{tag_html}{question_line}'
             f'<div class="answer-title">{escape(title)}</div></div>')
        if not answer.ok:
            html(f'<div class="notice">{escape(answer.error or "לא התקבלה תשובה.")}</div>')
            if answer.attempts:
                with st.expander("מה ניסינו"):
                    for i, attempt in enumerate(answer.attempts, 1):
                        st.caption(f"ניסיון {i}: {attempt.error or ''}")
                        if attempt.sql:
                            st.code(attempt.sql, language="sql")
            return

        # In RTL, the first column renders on the right: the answer, then the SQL behind it.
        main, side = st.columns([3, 2], gap="large")
        with main:
            _render_visual(answer)
            if answer.explanation:
                html(f'<div class="explain">{escape(answer.explanation)}</div>')
        with side:
            retries = max(len(answer.attempts) - 1, 0)  # the example answer has no attempts
            fixed = f" · תוקן אוטומטית אחרי {retries} שגיאות" if retries else ""
            html('<div class="sql-label">איך חישבנו את זה</div>')
            st.code(answer.sql, language="sql", wrap_lines=True)
            timing = f"{answer.seconds:.1f} שניות · " if answer.seconds else ""  # the example has none
            html(f'<div class="meta">{timing}{len(answer.result):,} שורות · '
                 f'{escape(answer.model)}{fixed}</div>')

        # A horizontal container, so the two buttons stay side by side on a phone too.
        tools = st.container(horizontal=True)
        if choose_visual(answer.result).kind != "table" and answer.result.shape != (1, 1):
            with tools.popover("טבלה"):
                show_table(answer.result)
        tools.download_button(
            "CSV", csv_bytes(answer.result),
            file_name="answer.csv", mime="text/csv", key=f"dl-{id(answer)}",
        )


def ask_page(con: duckdb.DuckDBPyConnection, schema: str, query) -> None:
    history: list[Answer] = st.session_state.setdefault("history", [])
    page_header("שאלו את הנתונים", "בעברית או באנגלית. התשובה מגיעה עם הגרף והשאילתה שמאחוריה.")

    question_box("question_input")

    pending = st.session_state.pop("pending", None)
    if pending:
        used = st.session_state.get("questions_asked", 0)
        if len(pending) > MAX_QUESTION_CHARS:  # max_chars is only enforced in the browser
            html(f'<div class="notice">השאלה ארוכה מדי (עד {MAX_QUESTION_CHARS} תווים).</div>')
        elif used >= MAX_QUESTIONS_PER_SESSION:
            html(f'<div class="notice">הגעתם למכסה של {MAX_QUESTIONS_PER_SESSION} שאלות לביקור. '
                 "רעננו את הדף מאוחר יותר כדי לשאול שוב.</div>")
        elif not SITE_LIMITER.try_acquire():
            html('<div class="notice">האתר מקבל עכשיו הרבה שאלות. נסו שוב בעוד כמה דקות.</div>')
        else:
            st.session_state.questions_asked = used + 1
            with st.spinner("מחפשים את התשובה בין מיליוני רכבים..."):
                history.insert(0, _run_question(pending, con, schema))
            scroll_to('[class*="st-key-answer_"]')

    if not history:
        example = Answer(EXAMPLE["question"], sql=None, title=EXAMPLE["title"],
                         explanation=EXAMPLE["explanation"], model="תשובה לדוגמה")
        example.result = query(EXAMPLE["sql"])
        example.sql = sql_guard.guard(EXAMPLE["sql"])  # the SQL as it runs, LIMIT included
        render_answer(example, tag="לדוגמה")
        return
    render_answer(history[0])
    if len(history) > 1:
        html('<div class="section-title">שאלות קודמות</div>')
        for old in history[1:]:
            with st.expander(old.question):
                render_answer(old)


# --- Story (home) -------------------------------------------------------------------


@st.cache_data(show_spinner=False)
def _story_html(_query, updated: str, data_tag: str, design: str) -> str:
    # `_query` is not hashed (leading underscore). A new data release (`data_tag`) or a
    # change to the story's code or assets (`design`) rebuilds the story.
    return story.render(story.load_facts(_query, updated))


def story_page(query, updated: str, data_tag: str) -> None:
    st.html(_story_html(query, updated, data_tag, story.design_version()), unsafe_allow_javascript=True)
    with st.container(key="story_ask"):
        question_box("story_question")


# --- For developers ---------------------------------------------------------------


def dev_page(con: duckdb.DuckDBPyConnection, query) -> None:
    page_header("למפתחים", "מתחת למכסה: הטבלאות שהמודל רואה, ועורך SQL לשאילתות משלכם. "
                "כל שאילתה נבדקת (SELECT או WITH בלבד) והחיבור למאגר לקריאה בלבד.")
    sql_tab, tables_tab = st.tabs(["SQL", "טבלאות"])
    with sql_tab:
        _sql_editor(con)
    with tables_tab:
        _tables(con, query)


def _tables(con: duckdb.DuckDBPyConnection, query) -> None:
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

    # The names come from the database's own table list, but quote them properly anyway.
    ident = ".".join('"' + part.replace('"', '""') + '"' for part in (schema, table))
    row_count = query(f"SELECT count(*) AS n FROM {ident}").iloc[0, 0]
    cols = db.table_columns(con, schema, table)
    descriptions = {c["name"]: " ".join(str(c.get("description", "")).split()) for c in doc.get("columns", [])}
    cols["description"] = cols["column_name"].map(descriptions).fillna("")
    cols = cols.rename(columns={"column_name": "עמודה", "data_type": "סוג", "description": "תיאור"})

    html(f'<div class="explain">{escape(" ".join(doc.get("description", "").split()))}</div>'
         f'<div class="meta">{row_count:,} שורות · {len(cols)} עמודות</div>')
    show_table(cols, height=min(560, 38 + 35 * len(cols)))
    html('<div class="sql-label">50 שורות ראשונות</div>')
    show_table(query(f"SELECT * FROM {ident}", 50), height=420)


def _sql_editor(con: duckdb.DuckDBPyConnection) -> None:
    example = st.pills("דוגמאות", list(SQL_EXAMPLES), key="sql_example", label_visibility="collapsed")
    if example and st.session_state.get("_loaded_example") != example:
        # Load an example only when the choice changes, so edits are not overwritten.
        st.session_state._loaded_example = example
        st.session_state.sql_text = SQL_EXAMPLES[example].strip()

    sql = st.text_area("SQL", key="sql_text", height=200, label_visibility="collapsed",
                       placeholder="SELECT ... FROM marts.vehicles ...")
    if not st.button("הרצה", type="primary"):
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
    html(f'<div class="meta">{len(result):,} שורות · {elapsed:.2f} שניות</div>')
    show_table(result, height=min(480, 38 + 35 * len(result)))
    html('<div class="sql-label">השאילתה שהורצה</div>')
    st.code(executed, language="sql")
    st.download_button("הורדת CSV", csv_bytes(result), "result.csv", "text/csv")
