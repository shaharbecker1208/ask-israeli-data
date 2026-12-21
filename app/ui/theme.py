"""Visual design: an Apple-like, right-to-left Hebrew look from a three-colour palette.

Palette: cream #f5ecc2, orange #f99d1b, deep teal #064f6e, plus tints of those.
Teal carries text and data (strong contrast on cream); orange is an accent for
fills, focus and highlights only, because orange text on cream is too faint to read.
The home page story has its own stylesheet: static/story.css.
"""

import base64
from pathlib import Path

import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"
LOGO_SVG = ASSETS_DIR / "logo.svg"
LOGO_PNG = ASSETS_DIR / "logo.png"  # favicon
# Inlined as a data URI so the logo needs no static file server.
LOGO_DATA_URI = "data:image/svg+xml;base64," + base64.b64encode(LOGO_SVG.read_bytes()).decode()

# "שביל רכבי ישראל" with a small, light "רכבי": at a glance it reads "שביל ישראל"
# (the Israel National Trail, whose marker colours this palette echoes).
WORDMARK = '<span class="wordmark">שביל <span class="wm-small">רכבי</span> ישראל</span>'

CREAM = "#f5ecc2"
ORANGE = "#f99d1b"
TEAL = "#064f6e"
PAGE_BG = "#faf6e1"          # cream mixed 50% with white
TEXT_SECONDARY = "#064f6ec7"  # teal at 78%: still 4.5:1 on the page background
HAIRLINE = "#064f6e1a"        # teal at 10%

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Heebo:wght@300;400;500;600;700;800;900&display=swap');

:root {{
  --cream: {CREAM};
  --orange: {ORANGE};
  --teal: {TEAL};
  --page: {PAGE_BG};
  --text-2: {TEXT_SECONDARY};
  --hairline: {HAIRLINE};
  --deep-orange: #a85f00;
}}

/* ---------- Page: right-to-left, flat warm background ---------- */
.stApp {{ direction: rtl; background: var(--page); }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
  text-align: right;
  font-family: Heebo, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}}
/* Streamlit's markdown container sets text-align: left, which every custom HTML
   block inherits. Align them to the start of the line instead. */
.stApp [data-testid="stMarkdownContainer"] {{ text-align: right; }}
.block-container {{ max-width: 1120px; padding-top: 0.6rem; padding-bottom: 3rem; }}
/* The story breaks out to full width; clip the sideways overflow that 100vw causes. */
[data-testid="stMain"] {{ overflow-x: hidden; }}

/* Streamlit chrome we don't want in a product page */
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stDecoration"] {{ display: none !important; }}

/* Mixed Hebrew/English text: let each line take the direction of its first letter,
   so "Which Tesla model?" keeps its question mark on the right end of the sentence. */
.answer-q, .answer-title, .explain, .notice,
button[data-variant="pills"] p, [data-testid="stExpander"] summary p {{
  unicode-bidi: plaintext;
}}

/* SQL, code, tables and charts keep left-to-right internals */
.stApp pre, .stApp code, [data-testid="stCode"], [data-testid="stCode"] * {{
  direction: ltr !important; text-align: left !important;
}}
[data-testid="stDataFrame"], [data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"] {{
  direction: ltr;
}}

/* ---------- Sticky, frosted top bar ---------- */
/* Streamlit wraps the container in a same-height div, so that wrapper is what sticks. */
[data-testid="stLayoutWrapper"]:has(> .st-key-topnav) {{ position: sticky; top: 0.6rem; z-index: 100; }}
.st-key-topnav {{
  justify-content: space-between;
  padding: 0.45rem 0.6rem 0.45rem 0.9rem; border-radius: 20px;
  background: rgba(250, 246, 225, 0.72); backdrop-filter: saturate(180%) blur(20px);
  -webkit-backdrop-filter: saturate(180%) blur(20px); border: 1px solid var(--hairline);
}}
.st-key-topnav > div {{ width: auto !important; flex: 0 0 auto; }}
/* Streamlit gives text blocks a -1rem bottom margin; in the bar it pushed the logo out of line. */
.st-key-topnav [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.brand {{ display: flex; align-items: center; gap: 0.6rem; color: var(--teal); white-space: nowrap; }}
.brand-mark {{ width: 34px; height: 34px; display: block; }}
.wordmark {{ font-size: 1.3rem; font-weight: 800; letter-spacing: -0.02em; color: var(--teal); }}
.wm-small {{ font-size: 0.62em; font-weight: 400; color: rgba(6, 79, 110, 0.55); letter-spacing: 0; }}

/* Navigation: an Apple-style segmented control (also used for the table picker). */
.st-key-nav [role="radiogroup"], .st-key-table_choice [role="radiogroup"] {{
  background: rgba(6, 79, 110, 0.07); border-radius: 999px; padding: 3px; gap: 2px;
}}
.st-key-nav button, .st-key-table_choice button {{
  border: none !important; background: transparent !important; border-radius: 999px !important;
  padding: 0.3rem 1.05rem !important; color: var(--text-2) !important; box-shadow: none !important;
}}
.st-key-nav button p, .st-key-table_choice button p {{ font-weight: 500; }}
.st-key-nav button[aria-checked="true"], .st-key-table_choice button[aria-checked="true"] {{
  background: #ffffff !important; color: var(--teal) !important;
  box-shadow: 0 1px 3px rgba(6, 79, 110, 0.16), 0 0 0 0.5px rgba(6, 79, 110, 0.08) !important;
}}
.st-key-nav button[aria-checked="true"] p, .st-key-table_choice button[aria-checked="true"] p {{ font-weight: 700; }}

/* The scroll helper (pages.scroll_to) is a script with nothing to show. */
/* Zero height rather than display: none, which keeps Streamlit from running the script. */
[data-testid="stLayoutWrapper"]:has(> .st-key-scroll_js), .st-key-scroll_js {{
  height: 0 !important; min-height: 0 !important; overflow: hidden; margin: 0 !important; padding: 0 !important;
}}

/* ---------- Page titles (Ask, developers) ---------- */
.page-title {{
  font-size: clamp(2.4rem, 5vw, 4rem); font-weight: 900; letter-spacing: -0.04em; line-height: 1.05;
  color: var(--teal); margin: 3.2rem 0 0.6rem;
}}
.page-lead {{ font-size: 1.2rem; color: var(--text-2); margin-bottom: 1.8rem; max-width: 40rem; }}
.section-title {{ font-size: 1.5rem; font-weight: 800; letter-spacing: -0.02em; margin: 3rem 0 0.6rem; }}

/* ---------- Question box ---------- */
[data-testid="InputInstructions"] {{ display: none !important; }}
[data-testid="stTextInputRootElement"] {{
  height: 3.6rem; border-radius: 18px !important;
  border: 1px solid rgba(6, 79, 110, 0.16) !important; background: #fffdf5 !important;
  transition: box-shadow 0.2s, border-color 0.2s;
}}
[data-testid="stTextInputRootElement"]:focus-within {{
  border-color: var(--orange) !important; box-shadow: 0 0 0 4px rgba(249, 157, 27, 0.25);
}}
.stTextInput input {{ font-size: 1.15rem; padding: 0 1.2rem; direction: rtl; background: transparent !important; }}
.stFormSubmitButton button {{ height: 3.6rem; min-width: 7rem; font-size: 1.05rem; font-weight: 700; }}
[data-testid="stForm"] {{ border: none; padding: 0; }}
.stTextArea textarea {{
  direction: ltr; text-align: left; font-family: 'SF Mono', ui-monospace, Menlo, Consolas, monospace;
  background: #fffdf5 !important;
}}

/* Suggestions: quiet text pills */
button[data-variant="pills"] {{
  background: transparent !important; border: 1px solid rgba(6, 79, 110, 0.16) !important;
  color: var(--teal) !important; box-shadow: none;
}}
button[data-variant="pills"]:hover, button[data-variant="pills"][aria-checked="true"] {{
  border-color: var(--orange) !important; background: rgba(249, 157, 27, 0.1) !important;
}}

/* The question box at the end of the story sits in a teal-tinted band. */
.st-key-story_ask {{ padding: 0 0 4rem; }}

/* ---------- Answers ---------- */
[class*="st-key-answer_"] {{ margin-top: 2.4rem; padding-top: 2rem; border-top: 1px solid var(--hairline); }}
.example-tag {{
  display: inline-block; margin-bottom: 0.7rem; font-size: 0.78rem; font-weight: 700; letter-spacing: 0.04em;
  color: var(--text-2); border: 1px solid var(--hairline); border-radius: 99px; padding: 0.15rem 0.7rem;
}}
.answer-q {{ font-size: 1rem; color: var(--text-2); margin-bottom: 0.2rem; }}
.answer-title {{
  font-size: clamp(1.6rem, 3vw, 2.3rem); font-weight: 800; letter-spacing: -0.03em;
  line-height: 1.15; margin-bottom: 1rem;
}}
.big-number {{
  font-size: clamp(3.6rem, 9vw, 6.5rem); font-weight: 900; letter-spacing: -0.05em; color: var(--teal);
  line-height: 1; margin: 0.4rem 0 0.2rem; display: inline-block; direction: ltr;
  border-bottom: 7px solid var(--orange); padding-bottom: 0.15rem;
}}
.big-number-label {{ font-size: 1.05rem; color: var(--text-2); margin-top: 0.6rem; }}
.explain {{ font-size: 1.02rem; color: var(--text-2); margin-top: 0.8rem; line-height: 1.6; }}
.sql-label {{ font-size: 0.85rem; font-weight: 700; color: var(--deep-orange); margin-bottom: 0.4rem; }}
.meta {{ font-size: 0.82rem; color: var(--text-2); margin: 0.3rem 0 0.8rem; }}
.notice {{
  border-radius: 16px; padding: 0.9rem 1.1rem; background: rgba(249, 157, 27, 0.14);
  border: 1px solid rgba(249, 157, 27, 0.35); color: var(--teal);
}}

/* Expanders and code */
[data-testid="stExpander"] details {{ border-radius: 14px; border-color: var(--hairline); background: transparent; }}
[data-testid="stCode"] pre {{ border-radius: 14px; background: rgba(6, 79, 110, 0.05) !important; font-size: 0.82rem; }}
/* SQL syntax colours from the palette: teal keywords, deep-orange strings. */
[data-testid="stCode"] code, [data-testid="stCode"] .token {{ color: var(--teal) !important; }}
[data-testid="stCode"] .token.keyword, [data-testid="stCode"] .token.function {{ font-weight: 700; }}
[data-testid="stCode"] .token.string, [data-testid="stCode"] .token.number {{ color: var(--deep-orange) !important; }}
[data-testid="stCode"] .token.operator, [data-testid="stCode"] .token.punctuation {{ color: var(--text-2) !important; }}

/* ---------- Footer with the maker's signature ---------- */
.footer {{
  display: flex; flex-direction: column; align-items: center; gap: 0.55rem;
  margin-top: 2rem; padding-top: 1.6rem; border-top: 1px solid var(--hairline);
}}
.footer, .footer * {{ text-align: center !important; }}
.signature {{
  display: inline-flex; align-items: center; gap: 0.7rem;
  padding: 0.5rem 0.55rem 0.5rem 1.2rem; border-radius: 999px;  /* logo side (right) is tighter */
  background: #fffdf5; border: 1px solid var(--hairline);
  color: var(--teal); text-decoration: none !important; transition: transform 0.15s ease, box-shadow 0.15s ease;
}}
.signature:hover {{ transform: translateY(-1px); box-shadow: 0 0 0 3px rgba(249, 157, 27, 0.25); }}
.signature img {{ width: 30px; height: 30px; }}
.signature-text {{ display: flex; flex-direction: column; line-height: 1.2; }}
.signature-text * {{ text-align: right !important; }}
.signature-by {{ font-size: 0.72rem; color: var(--text-2); font-weight: 500; }}
.signature-name {{ font-size: 1rem; font-weight: 700; letter-spacing: -0.01em; color: var(--teal); }}
.footer-meta {{ color: var(--text-2); font-size: 0.8rem; }}
.footer-meta a {{ color: var(--teal); font-weight: 600; text-decoration: none; }}

/* ---------- Phones: most visitors arrive here (from LinkedIn), so keep it calm ---------- */
@media (max-width: 640px) {{
  /* One slim bar: the logo and the navigation. The full name opens the story below it. */
  .st-key-topnav {{ flex-wrap: nowrap !important; padding: 0.35rem 0.4rem 0.35rem 0.5rem; border-radius: 18px; }}
  .brand .wordmark {{ display: none; }}
  .brand-mark {{ width: 32px; height: 32px; }}
  .st-key-nav button {{ padding: 0.3rem 0.85rem !important; }}
  .page-title {{ margin-top: 2rem; }}
  .page-lead {{ font-size: 1.05rem; margin-bottom: 1.4rem; }}
  /* The chart's hover toolbar has no hover on a phone and sat on top of the title. */
  [data-testid="stElementToolbar"] {{ display: none !important; }}
  .answer-title {{ margin-bottom: 1.4rem; }}
}}
</style>
"""


def apply() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
