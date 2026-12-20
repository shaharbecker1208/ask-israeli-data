"""Visual design: an Apple-like, right-to-left Hebrew look from a three-colour palette.

Palette: cream #f5ecc2, orange #f99d1b, deep teal #064f6e, plus tints of those.
Teal carries text and data (strong contrast on cream); orange is an accent for
fills, focus and highlights only, because orange text on cream is too faint to read.
"""

import base64
from pathlib import Path

import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"
LOGO_SVG = ASSETS_DIR / "logo.svg"
LOGO_PNG = ASSETS_DIR / "logo.png"  # favicon
# Inlined as a data URI so the logo needs no static file server.
LOGO_DATA_URI = "data:image/svg+xml;base64," + base64.b64encode(LOGO_SVG.read_bytes()).decode()

CREAM = "#f5ecc2"
ORANGE = "#f99d1b"
TEAL = "#064f6e"
PAGE_BG = "#faf6e1"          # cream mixed 50% with white
TEXT_SECONDARY = "#064f6ec7"  # teal at 78%: still 4.5:1 on the page background
HAIRLINE = "#064f6e1a"        # teal at 10%

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Heebo:wght@300;400;500;600;700;800&display=swap');

:root {{
  --cream: {CREAM};
  --orange: {ORANGE};
  --teal: {TEAL};
  --page: {PAGE_BG};
  --text-2: {TEXT_SECONDARY};
  --hairline: {HAIRLINE};
  --card: rgba(255, 255, 255, 0.72);
  --shadow: 0 1px 2px rgba(6, 79, 110, 0.05), 0 10px 30px rgba(6, 79, 110, 0.07);
}}

/* ---------- Page: right-to-left, soft warm background ---------- */
.stApp {{
  direction: rtl;
  background:
    radial-gradient(1200px 500px at 85% -10%, rgba(249, 157, 27, 0.10), transparent 60%),
    radial-gradient(900px 500px at 0% 0%, rgba(245, 236, 194, 0.9), transparent 60%),
    var(--page);
}}
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
  text-align: right;
  font-family: Heebo, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}}
/* Streamlit's markdown container sets text-align: left, which every custom HTML
   block (titles, cards, KPIs) inherits. Align them to the start of the line instead. */
.stApp [data-testid="stMarkdownContainer"] {{ text-align: right; }}
.block-container {{ max-width: 1120px; padding-top: 1.5rem; padding-bottom: 4rem; }}

/* Streamlit chrome we don't want in a product page */
header[data-testid="stHeader"] {{ background: transparent; }}
#MainMenu, footer, [data-testid="stDecoration"] {{ display: none !important; }}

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

/* ---------- Typography ---------- */
.hero-title {{
  font-size: clamp(2.2rem, 4.6vw, 3.4rem); font-weight: 800; letter-spacing: -0.03em;
  line-height: 1.15; color: var(--teal); margin: 1.4rem 0 0.9rem;
}}
.hero-title .accent {{
  background: linear-gradient(transparent 62%, rgba(249, 157, 27, 0.45) 62%);
  padding: 0 0.1em;
}}
.hero-sub {{ font-size: 1.12rem; color: var(--text-2); margin: 0 0 1.4rem; font-weight: 400; }}
.eyebrow {{
  font-size: 0.78rem; font-weight: 600; letter-spacing: 0.06em; color: var(--text-2);
  text-transform: uppercase; margin-bottom: 0.15rem;
}}
.section-title {{ font-size: 1.5rem; font-weight: 700; letter-spacing: -0.02em; margin: 1.6rem 0 0.6rem; }}

/* ---------- Top bar ---------- */
.topbar {{
  display: flex; align-items: center; justify-content: space-between; gap: 1rem;
  padding: 0.55rem 0.9rem; margin-bottom: 0.4rem;
  background: rgba(255, 255, 255, 0.55); backdrop-filter: saturate(180%) blur(20px);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  border: 1px solid var(--hairline); border-radius: 18px; box-shadow: var(--shadow);
}}
.brand {{ display: flex; align-items: center; gap: 0.6rem; font-weight: 700; font-size: 1.05rem; color: var(--teal); }}
.brand-mark {{ width: 34px; height: 34px; display: block; filter: drop-shadow(0 2px 4px rgba(6, 79, 110, 0.18)); }}
.topbar-meta {{ font-size: 0.85rem; color: var(--text-2); }}
.topbar-meta a {{ color: var(--teal); text-decoration: none; font-weight: 600; }}

/* ---------- Cards (st.container(border=True)) ---------- */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {{
  background: var(--card);
  backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  border: 1px solid var(--hairline) !important; border-radius: 22px !important;
  box-shadow: var(--shadow);
}}

/* ---------- Navigation: an Apple-style segmented control ---------- */
/* (also used for the table picker). Selected segment = white "thumb" on a teal-tint track. */
.st-key-nav {{ align-self: center; margin: 0.5rem auto 0.4rem; }}
.st-key-nav [role="radiogroup"], .st-key-table_choice [role="radiogroup"] {{
  background: rgba(6, 79, 110, 0.07); border-radius: 999px; padding: 4px; gap: 2px;
}}
.st-key-nav button, .st-key-table_choice button {{
  border: none !important; background: transparent !important; border-radius: 999px !important;
  padding: 0.35rem 1.15rem !important; color: var(--text-2) !important; box-shadow: none !important;
}}
.st-key-nav button {{ min-width: 6.5rem; }}
.st-key-nav button p, .st-key-table_choice button p {{ font-weight: 500; }}
.st-key-nav button[aria-checked="true"], .st-key-table_choice button[aria-checked="true"] {{
  background: #ffffff !important; color: var(--teal) !important;
  box-shadow: 0 1px 3px rgba(6, 79, 110, 0.16), 0 0 0 0.5px rgba(6, 79, 110, 0.08) !important;
}}
.st-key-nav button[aria-checked="true"] p, .st-key-table_choice button[aria-checked="true"] p {{ font-weight: 700; }}

/* ---------- Widgets ---------- */[data-testid="InputInstructions"] {{ display: none !important; }}
/* Inputs are near-white like Apple's fields; the cream stays in the page around them. */
[data-testid="stTextInputRootElement"] {{
  height: 3.5rem; border-radius: 18px !important; box-shadow: var(--shadow);
  border: 1px solid var(--hairline) !important; background: rgba(255, 255, 255, 0.94) !important;
}}
[data-testid="stTextInputRootElement"]:focus-within {{
  border-color: var(--orange) !important;
  box-shadow: 0 0 0 4px rgba(249, 157, 27, 0.25), var(--shadow);
}}
.stTextInput input {{
  font-size: 1.15rem; padding: 0 1.2rem; direction: rtl; background: transparent !important;
}}
.stTextArea textarea, .stTextArea [data-testid="stTextAreaRootElement"] {{
  background: rgba(255, 255, 255, 0.94) !important;
}}

.stTextArea textarea {{ direction: ltr; text-align: left; font-family: 'SF Mono', ui-monospace, Menlo, Consolas, monospace; }}
.stFormSubmitButton button, .stButton button[kind="primary"], .stDownloadButton button {{
  font-weight: 600; padding: 0.55rem 1.4rem;
}}
.stFormSubmitButton button {{
  height: 3.5rem; min-width: 7rem; font-size: 1.05rem; box-shadow: 0 6px 18px rgba(6, 79, 110, 0.22);
}}
[data-testid="stForm"] {{ border: none; padding: 0; }}

/* Suggestion chips (st.pills) */
button[data-variant="pills"] {{
  background: rgba(255, 255, 255, 0.78) !important; border: 1px solid var(--hairline) !important;
  color: var(--teal) !important; box-shadow: 0 1px 2px rgba(6, 79, 110, 0.05);
}}
button[data-variant="pills"]:hover, button[data-variant="pills"][aria-checked="true"] {{
  border-color: var(--orange) !important; background: rgba(249, 157, 27, 0.12) !important;
}}

/* Expanders and code */
[data-testid="stExpander"] details {{ border-radius: 16px; border-color: var(--hairline); background: rgba(255,255,255,0.5); }}
[data-testid="stCode"] pre {{ border-radius: 14px; background: rgba(6, 79, 110, 0.05) !important; font-size: 0.84rem; }}
/* SQL syntax colours from the palette: teal keywords, deep-orange strings
   (a darker shade of the brand orange, so it stays readable on a light background). */
[data-testid="stCode"] code, [data-testid="stCode"] .token {{ color: var(--teal) !important; }}
[data-testid="stCode"] .token.keyword, [data-testid="stCode"] .token.function {{ font-weight: 700; }}
[data-testid="stCode"] .token.string, [data-testid="stCode"] .token.number {{ color: #a85f00 !important; }}
[data-testid="stCode"] .token.operator, [data-testid="stCode"] .token.punctuation {{ color: var(--text-2) !important; }}

/* ---------- Custom components ---------- */
.kpi {{
  background: var(--card); border: 1px solid var(--hairline); border-radius: 22px;
  padding: 1.1rem 1.25rem; box-shadow: var(--shadow); min-height: 8.4rem; margin-bottom: 0.9rem;
}}
.kpi-label {{ font-size: 0.88rem; color: var(--text-2); font-weight: 500; }}
.kpi-value {{ font-size: 2.1rem; font-weight: 800; letter-spacing: -0.03em; color: var(--teal); line-height: 1.15; }}
.kpi-note {{ font-size: 0.8rem; color: var(--text-2); }}
.step .kpi-value {{ font-size: 1.35rem; letter-spacing: -0.01em; margin: 0.15rem 0 0.2rem; }}
.step .kpi-label {{ color: #a85f00; font-weight: 700; font-size: 0.8rem; letter-spacing: 0.04em; }}
.kpi-bar {{ height: 4px; border-radius: 4px; background: var(--hairline); margin-top: 0.6rem; overflow: hidden; }}
.kpi-bar > span {{ display: block; height: 100%; background: var(--orange); border-radius: 4px; }}

.answer-q {{ font-size: 0.95rem; color: var(--text-2); margin-bottom: 0.1rem; }}
.answer-title {{ font-size: 1.45rem; font-weight: 700; letter-spacing: -0.02em; margin: 0 0 0.4rem; }}
.big-number {{
  font-size: clamp(3rem, 7vw, 4.6rem); font-weight: 800; letter-spacing: -0.04em; color: var(--teal);
  line-height: 1; margin: 0.4rem 0 0.2rem; display: inline-block;
  border-bottom: 6px solid var(--orange); padding-bottom: 0.15rem;
}}
.big-number-label {{ font-size: 1rem; color: var(--text-2); margin-top: 0.5rem; }}
.explain {{ font-size: 0.95rem; color: var(--text-2); margin-top: 0.6rem; }}
.meta-row {{ display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.4rem; }}
.chip {{
  font-size: 0.78rem; padding: 0.18rem 0.65rem; border-radius: 999px;
  background: rgba(6, 79, 110, 0.07); color: var(--teal); font-weight: 500;
}}
.chip.warm {{ background: rgba(249, 157, 27, 0.18); }}
.sql-label {{ font-size: 0.8rem; font-weight: 600; color: var(--text-2); margin-bottom: 0.3rem; letter-spacing: 0.03em; }}
.notice {{
  border-radius: 18px; padding: 0.9rem 1.1rem; background: rgba(249, 157, 27, 0.14);
  border: 1px solid rgba(249, 157, 27, 0.35); color: var(--teal);
}}
/* ---------- Footer with the maker's signature ---------- */
.footer {{
  display: flex; flex-direction: column; align-items: center; gap: 0.55rem;
  margin-top: 3.5rem; padding-top: 1.6rem; border-top: 1px solid var(--hairline);
}}
.footer, .footer * {{ text-align: center !important; }}
.signature {{
  display: inline-flex; align-items: center; gap: 0.7rem;
  padding: 0.5rem 0.55rem 0.5rem 1.2rem; border-radius: 999px;  /* logo side (right) is tighter */
  background: var(--card); border: 1px solid var(--hairline); box-shadow: var(--shadow);
  color: var(--teal); text-decoration: none !important; transition: transform 0.15s ease, box-shadow 0.15s ease;
}}
.signature:hover {{ transform: translateY(-1px); box-shadow: 0 0 0 3px rgba(249, 157, 27, 0.25), var(--shadow); }}
.signature img {{ width: 30px; height: 30px; }}
.signature-text {{ display: flex; flex-direction: column; line-height: 1.2; }}
.signature-text * {{ text-align: right !important; }}
.signature-by {{ font-size: 0.72rem; color: var(--text-2); font-weight: 500; }}
.signature-name {{ font-size: 1rem; font-weight: 700; letter-spacing: -0.01em; color: var(--teal); }}
.footer-meta {{ color: var(--text-2); font-size: 0.8rem; }}
.footer-meta a {{ color: var(--teal); font-weight: 600; text-decoration: none; }}
</style>
"""


def apply() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
