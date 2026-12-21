"""The home page story: surprising facts from the data, told one screen at a time.

Every number is computed from the warehouse on load (and cached), so the story stays
true after a data refresh. The page is one HTML block with its own CSS and JS
(static/story.css, static/story.js): scroll-driven animations need real DOM access,
which st.html gives with unsafe_allow_javascript=True. The JS is ours, never user input.
"""

import base64
import hashlib
import math
from dataclasses import dataclass
from html import escape
from pathlib import Path

import pandas as pd

STATIC = Path(__file__).parent / "static"

# The registry's propulsion values, in the order they stack, with short display names.
PROPULSION = [
    ("הנעה רגילה", "מנוע רגיל"),
    ("היברידי רגיל", "היברידי"),
    ("PLUG IN", "פלאג-אין"),
    ("רכב חשמלי", "חשמלי"),
]
MIX_BASE_YEAR = 2016


@dataclass
class Facts:
    vehicles: int
    updated: str
    china_by_year: pd.DataFrame      # year, pct
    china_brand: str
    china_brand_cars: int
    china_brand_since: int
    top_color: str
    top_color_pct: float
    top_color_ev_pct: float
    colors: pd.DataFrame             # color, pct (top 4)
    rare_colors: pd.DataFrame        # color, n
    mix: pd.DataFrame                # year, kind, n
    power: pd.DataFrame              # brand, model, hp, n
    top_models: pd.DataFrame         # brand, model, n
    one_offs: pd.DataFrame           # brand, model
    oldest_year: int
    oldest_cars: int
    co2_by_year: pd.DataFrame        # year, co2


def load_facts(query, updated: str) -> Facts:
    """Run the story's queries. `query` is the app's cached, guarded query function."""
    v = "marts.vehicles"
    latest = f"(SELECT max(production_year) FROM {v})"
    china = query(f"""
        SELECT production_year AS year, round(100 * avg((manufacturer_country = 'סין')::int), 1) AS pct
        FROM {v} WHERE production_year BETWEEN 2015 AND {latest}
        GROUP BY 1 ORDER BY 1""")
    china_top = query(f"""
        WITH top AS (
            SELECT brand, count(*) AS n FROM {v}
            WHERE production_year = {latest} AND manufacturer_country = 'סין'
            GROUP BY 1 ORDER BY 2 DESC LIMIT 1)
        SELECT brand, n, (SELECT min(production_year) FROM {v} x WHERE x.brand = top.brand) AS since
        FROM top""").iloc[0]
    color_top = query(f"""
        WITH top AS (SELECT color FROM {v} GROUP BY 1 ORDER BY count(*) DESC LIMIT 1)
        SELECT top.color,
               round(100 * avg((x.color = top.color)::int), 1) AS pct,
               round(100 * avg(CASE WHEN x.propulsion_technology = 'רכב חשמלי'
                                    THEN (x.color = top.color)::int END), 1) AS ev_pct
        FROM {v} x, top GROUP BY top.color""").iloc[0]
    colors = query(f"""
        SELECT color, round(100 * count(*) / sum(count(*)) OVER (), 1) AS pct
        FROM {v} GROUP BY 1 ORDER BY count(*) DESC LIMIT 4""")
    rare = query(f"""
        SELECT color, count(*) AS n FROM {v}
        WHERE color IS NOT NULL AND color <> 'אחר' GROUP BY 1 ORDER BY 2, 1 LIMIT 4""")
    mix = query(f"""
        SELECT production_year AS year, propulsion_technology AS kind, count(*) AS n FROM {v}
        WHERE production_year BETWEEN {MIX_BASE_YEAR} AND {latest} AND propulsion_technology IS NOT NULL
        GROUP BY 1, 2""")
    power = query(f"""
        SELECT brand, mode(commercial_name) AS model, max(horsepower) AS hp,
               mode(propulsion_technology) AS propulsion, count(*) AS n FROM {v}
        WHERE horsepower = (SELECT max(horsepower) FROM {v})
        GROUP BY brand ORDER BY n DESC""")
    top_models = query(f"""
        SELECT brand, commercial_name AS model, count(*) AS n FROM {v}
        GROUP BY 1, 2 ORDER BY n DESC LIMIT 2""")
    one_offs = query(f"""
        SELECT brand, any_value(commercial_name) AS model FROM {v}
        GROUP BY brand HAVING count(*) = 1 ORDER BY max(production_year) DESC, brand""")
    oldest = query(f"""
        SELECT production_year AS year, count(*) AS n FROM {v}
        WHERE production_year = (SELECT min(production_year) FROM {v}) GROUP BY 1""").iloc[0]
    # EVs have no CO2 figure, so this is the average of new cars that have an engine.
    co2 = query(f"""
        SELECT production_year AS year, round(avg(co2_wltp_g_km)) AS co2 FROM {v}
        WHERE production_year >= 2019 AND co2_wltp_g_km IS NOT NULL
        GROUP BY 1 HAVING count(*) > 1000 ORDER BY 1""")
    total = int(query(f"SELECT count(*) AS n FROM {v}").iloc[0, 0])

    return Facts(
        vehicles=total, updated=updated,
        china_by_year=china, china_brand=china_top.brand, china_brand_cars=int(china_top.n),
        china_brand_since=int(china_top.since),
        top_color=color_top.color, top_color_pct=float(color_top.pct), top_color_ev_pct=float(color_top.ev_pct),
        colors=colors, rare_colors=rare, mix=mix, power=power, top_models=top_models, one_offs=one_offs,
        oldest_year=int(oldest.year), oldest_cars=int(oldest.n), co2_by_year=co2,
    )


# --- HTML ----------------------------------------------------------------------------


def _n(value: float) -> str:
    return f"{int(round(value)):,}"


def _hero(f: Facts) -> str:
    return f"""
<section class="hero">
  <div class="hero-brand rv"><span class="wordmark">שביל <span class="wm-insert"><span
      class="wm-clip"><span class="wm-add">רכבי</span></span></span>ישראל</span></div>
  <h1 class="hero-number rv">{_n(f.vehicles)}</h1>
  <p class="hero-lead rv">רכבים על הכביש בישראל. כל אחד מהם רשום במאגר פתוח,
  ויחד הם מספרים סיפור.</p>
  <ul class="trailhead rv">
    <li><span class="blaze" aria-hidden="true"></span>מסלול מסומן</li>
    <li>רמת קושי: קלה</li>
    <li>נתונים מעודכנים ל-{escape(f.updated)}</li>
  </ul>
  <button class="jump rv" data-jump="ask">שאלו שאלה משלכם</button>
</section>"""


# The climb of Chinese cars, in phases: (lowest share that starts the phase, its name).
# Pinned charts step through a few phases instead of one year per scroll. Each list
# holds (threshold, name); a year enters a phase once its value passes the threshold.
CHINA_PHASES = [(0, "כמעט ולא קיימים"), (1, "הצעדים הראשונים"), (10, "ההמראה"), (25, "ההשתלטות")]
# Share of new cars with a regular engine (falling).
MIX_PHASES = [(100, "עידן המנוע הרגיל"), (80, "ההיברידיות נכנסות"), (60, "החשמליות מצטרפות"),
              (45, "המנוע הרגיל במיעוט")]
# Grams of CO2 below the first year (rising).
CO2_PHASES = [(0, "נקודת המוצא"), (5, "ירידה מתונה"), (15, "הצלילה")]


def _phases(values, phases: list, falling: bool = False) -> list[int]:
    """The phase of each value. Uses the running best, so a dip year stays in its phase."""
    out, best = [], None
    for v in values:
        best = v if best is None else (min(best, v) if falling else max(best, v))
        out.append(max(i for i, (cut, _) in enumerate(phases) if (best <= cut if falling else best >= cut)))
    return out


def _phase_steps(years: list[int], shown: list[str], phase_of: list[int], phases: list,
                 extra=lambda last: "") -> tuple[list[int], str]:
    """The scroll step of each year, and one hidden step element per phase that
    carries what the ticker shows: the phase's last value and "years · name"."""
    used = sorted(set(phase_of))
    at = [used.index(ph) for ph in phase_of]
    steps = []
    for phase in used:
        idx = [i for i, ph in enumerate(phase_of) if ph == phase]
        y0, y1 = years[idx[0]], years[idx[-1]]
        span = f"{y0}–{y1}" if y0 != y1 else f"{y0}"
        steps.append(f'<li data-step data-year="{y1}" data-val="{shown[idx[-1]]}" '
                     f'data-name="{span} · {phases[phase][1]}"{extra(idx[-1])}></li>')
    return at, "".join(steps)


def _china(f: Facts) -> str:
    rows = f.china_by_year
    first, last = rows.iloc[0], rows.iloc[-1]
    peak = max(rows.pct.max(), 1)
    years = [int(y) for y in rows.year]
    at, steps = _phase_steps(years, [f"{p}%" for p in rows.pct], _phases(rows.pct, CHINA_PHASES), CHINA_PHASES)
    bars = "".join(
        f'<div class="col" data-at="{a}">'
        f'<div class="col-bar" style="--h:{r.pct / peak:.3f}"></div>'
        f'<div class="col-year">{str(int(r.year))[2:]}\'</div></div>'
        for r, a in zip(rows.itertuples(), at, strict=True)
    )
    first_i = at.count(0) - 1  # the last year of the first phase (phases only move forward)
    return f"""
<section class="chapter scrolly" data-kind="cols" style="--steps:{max(at) + 1}; --step-h:38vh">
  <div class="sticky">
    <div class="copy">
      <h2>הדרקון<br>נכנס לחניה.</h2>
      <div class="t-phase"><span class="t-name"></span></div>
      <div class="ticker"><span class="t-pct">{rows.pct.iloc[first_i]}%</span>
        <span class="t-label">מהרכבים משנת
          <span class="t-year">{years[first_i]}</span> יוצרו בסין</span></div>
      <p>ב-{int(first.year)} זה היה {first.pct}%. ב-{int(last.year)} כבר {last.pct}%.
      המותג הסיני הנפוץ של {int(last.year)} הוא <b>{escape(f.china_brand)}</b>, עם {_n(f.china_brand_cars)} רכבים,
      והרכב הראשון שלו כאן הוא משנת {f.china_brand_since}.</p>
    </div>
    <div class="viz cols" role="img" aria-label="אחוז הרכבים מתוצרת סין לפי שנת ייצור">{bars}</div>
    <ol class="steps" hidden>{steps}</ol>
  </div>
</section>"""


def _colors(f: Facts) -> str:
    # 100 dots, one per percent. Pinned, in two steps: the leading colour, then the rest.
    shares = [round(p) for p in f.colors.pct]
    dots = []
    for rank, share in enumerate(shares):
        dots += [f'<i class="dot c{rank}" data-rank="{min(rank, 1)}"></i>'] * share
    dots += ['<i class="dot rest"></i>'] * max(0, 100 - len(dots))
    legend = "".join(
        f'<li data-at="{min(i, 1)}"><i class="dot c{i}"></i>{escape(r.color)} <b>{r.pct}%</b></li>'
        for i, r in enumerate(f.colors.itertuples())
    )
    first, rest = f.colors.iloc[0], f.colors.iloc[1:]
    names = list(rest.color)
    rest_name = escape(", ".join(names[:-1]) + " או " + names[-1] if len(names) > 1 else names[0])
    steps = (f'<li data-step data-val="{first.pct}%" data-name="{escape(first.color)}"></li>'
             f'<li data-step data-val="{rest.pct.sum():.1f}%" data-name="{rest_name}"></li>')
    rare = " · ".join(f"{_n(r.n)} ב{escape(r.color)}" for r in f.rare_colors.itertuples())
    return f"""
<section class="chapter scrolly sc-colors" data-kind="colors" style="--steps:2; --step-h:40vh">
  <div class="sticky">
    <div class="copy">
      <h2>כמעט כל רכב שני<br>הוא {escape(f.top_color)}.</h2>
      <div class="ticker"><span class="t-pct">{first.pct}%</span>
        <span class="t-label">מהרכבים בצבע <span class="t-name">{escape(first.color)}</span></span></div>
      <ul class="legend">{legend}</ul>
      <p class="aside">ברכבים חשמליים ה{escape(f.top_color)} מגיע ל-{f.top_color_ev_pct}%.
      ובקצה השני של הפלטה: {rare}.</p>
    </div>
    <div class="viz dots" role="img" aria-label="מאה נקודות, כל אחת אחוז מהרכבים לפי צבע">{"".join(dots)}</div>
    <ol class="steps" hidden>{steps}</ol>
  </div>
</section>"""


def _mix(f: Facts) -> str:
    mix = f.mix
    years = sorted(int(y) for y in mix.year.unique())
    latest = years[-1]

    def shares(year: int) -> dict:
        part = mix[mix.year == year].set_index("kind").n
        total = part.sum()
        return {kind: 100 * part.get(kind, 0) / total for kind, _ in PROPULSION}

    regular_by_year = [shares(y)[PROPULSION[0][0]] for y in years]
    at, steps = _phase_steps(years, [f"{v:.0f}%" for v in regular_by_year],
                             _phases(regular_by_year, MIX_PHASES, falling=True), MIX_PHASES)
    cols = []
    for year, a in zip(years, at, strict=True):
        s = shares(year)
        # column-reverse in CSS stacks the first segment (regular engine) at the bottom.
        segs = "".join(f'<span class="seg s{i}" style="--h:{s[kind]:.2f}%"></span>'
                       for i, (kind, _) in enumerate(PROPULSION))
        cols.append(f'<div class="col" data-at="{a}">'
                    f'<div class="col-stack">{segs}</div><div class="col-year">{str(year)[2:]}\'</div></div>')
    new = shares(latest)
    legend = "".join(
        f'<li><i class="sw s{i}"></i>{label} <b>{new[kind]:.0f}%</b></li>' for i, (kind, label) in enumerate(PROPULSION)
    )
    regular = new[PROPULSION[0][0]]
    first_i = at.count(0) - 1  # the last year of the first phase (phases only move forward)
    return f"""
<section class="chapter scrolly band" data-kind="cols" style="--steps:{max(at) + 1}; --step-h:38vh">
  <div class="sticky">
    <div class="copy">
      <h2>רק {regular:.0f}% מרכבי {latest}<br>נוסעים על מנוע רגיל.</h2>
      <div class="t-phase"><span class="t-name"></span></div>
      <div class="ticker"><span class="t-pct">{regular_by_year[first_i]:.0f}%</span>
        <span class="t-label">מרכבי <span class="t-year">{years[first_i]}</span> עם מנוע רגיל בלבד</span></div>
      <ul class="legend">{legend}</ul>
    </div>
    <div class="viz cols mix-cols" role="img" aria-label="סוג ההנעה של הרכבים לפי שנת ייצור">{"".join(cols)}</div>
    <ol class="steps" hidden>{steps}</ol>
  </div>
</section>"""


def _power(f: Facts) -> str:
    top = f.power.iloc[0]
    others = f.power.iloc[1:]
    hp = int(top.hp)
    car = f"{escape(top.brand)} {escape(top.model)}"
    if top.propulsion == "רכב חשמלי":
        headline = "הרכב החזק בכביש?<br>חשמלי."
    elif top.brand != "פרארי":
        headline = "הרכב החזק בכביש?<br>לא פרארי."
    else:
        headline = "הרכב החזק בכביש."
    if top.n == 1:
        who = f"רק רכב אחד במאגר מגיע לזה: <b>{car}</b>, עם {hp} כוחות סוס."
    else:
        who = f"<b>{_n(top.n)}</b> רכבי {car} רשומים עם {hp} כוחות סוס, ההספק הגבוה ביותר במאגר."
    rivals = "".join(f"<li><b>{_n(r.n)}</b> {escape(r.brand)} {escape(r.model)}</li>" for r in others.itertuples())
    rivals_html = f'<ul class="rivals rv"><li class="lead">באותו הספק בדיוק:</li>{rivals}</ul>' if rivals else ""
    return f"""
<section class="chapter center">
  <h2 class="rv">{headline}</h2>
  <div class="giant rv">{_n(hp)}<span class="unit">כ"ס</span></div>
  <p class="rv">{who}</p>
  {rivals_html}
  <p class="aside rv">כמה רכבים רשומים עם 999 כ"ס, אבל זו התקרה של השדה במאגר ולא ההספק האמיתי, אז לא ספרנו אותם.</p>
</section>"""


def _race(f: Facts) -> str:
    a, b = f.top_models.iloc[0], f.top_models.iloc[1]
    gap = int(a.n - b.n)
    rows = "".join(
        f'<div class="race-row"><div class="race-name">{escape(r.brand)} {escape(r.model)}</div>'
        f'<div class="race-track"><div class="race-bar" style="--w:{100 * r.n / a.n:.2f}%"></div></div>'
        f'<div class="race-n">{_n(r.n)}</div></div>'
        for r in (a, b)
    )
    return f"""
<section class="chapter">
  <h2 class="rv">הדגם הנפוץ בישראל<br>מנצח ב-{_n(gap)} רכבים.</h2>
  <p class="rv">מתוך {_n(f.vehicles)} רכבים, {escape(a.brand)} {escape(a.model)} ו{escape(b.brand)} {escape(b.model)}
  כמעט צמודות.</p>
  <div class="viz race rv">{rows}</div>
</section>"""


def _rarities(f: Facts) -> str:
    tiles = [f'<div class="tile"><div class="tile-n">{_n(f.oldest_cars)}</div>'
             f'<div class="tile-t">רכבים משנת {f.oldest_year}, השנה הוותיקה במאגר, עדיין רשומים</div></div>']
    tiles += [f'<div class="tile"><div class="tile-n">1</div><div class="tile-t">{escape(r.brand)}'
              f'<span>{escape(str(r.model))}</span></div></div>' for r in f.one_offs.itertuples()]
    return f"""
<section class="chapter">
  <h2 class="rv">יש מותגים<br>עם רכב אחד בלבד.</h2>
  <p class="rv">{len(f.one_offs)} מותגים רשומים במאגר עם רכב יחיד.</p>
  <div class="tiles rv">{"".join(tiles)}</div>
</section>"""


def _co2(f: Facts) -> str:
    rows = f.co2_by_year
    first, last = rows.iloc[0], rows.iloc[-1]
    drop = 100 * (first.co2 - last.co2) / first.co2
    lo, hi = rows.co2.min() * 0.92, rows.co2.max() * 1.03
    w, h = 600, 360
    # RTL time axis: the first year on the right, the latest on the left.
    pts = [(w - i * w / (len(rows) - 1), h - (r.co2 - lo) / (hi - lo) * h) for i, r in enumerate(rows.itertuples())]
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    # How far along the line each point sits (0..1), so a scroll step can draw up to it.
    seg = [0.0] + [math.dist(a, b) for a, b in zip(pts, pts[1:], strict=False)]
    cum = [sum(seg[: i + 1]) for i in range(len(seg))]
    years = [int(y) for y in rows.year]
    at, steps = _phase_steps(years, [str(int(v)) for v in rows.co2],
                             _phases([first.co2 - v for v in rows.co2], CO2_PHASES), CO2_PHASES,
                             extra=lambda i: f' data-f="{cum[i] / cum[-1]:.4f}"')
    # Points and end labels carry their phase's step in data-i.
    dots = "".join(f'<circle class="pt" data-i="{a}" cx="{x:.1f}" cy="{y:.1f}" r="7"/>'
                   for a, (x, y) in zip(at, pts, strict=True))
    # Labels only at the ends: the start is there from the first step, the end appears with it.
    ends = [(0, first, pts[0], "start"), (at[-1], last, pts[-1], "end")]
    labels = "".join(
        f'<text class="lab {side}" data-i="{i}" x="{x:.1f}" y="{y - 24:.1f}">'
        f'<tspan class="lab-v" x="{x:.1f}">{int(r.co2)}</tspan>'
        f'<tspan class="lab-y" x="{x:.1f}" dy="-2.1em">{int(r.year)}</tspan></text>'
        for i, r, (x, y), side in ends
    )
    # st.html strips inline <svg>, so the markup travels in a data attribute and
    # story.js inserts it (see "Inline SVG" there).
    svg = (f'<svg viewBox="-30 -40 {w + 60} {h + 80}"><path d="{path}" pathLength="1"/>'
           f'{dots}{labels}</svg>')
    return f"""
<section class="chapter scrolly sc-line" data-kind="line" style="--steps:{max(at) + 1}; --step-h:38vh">
  <div class="sticky">
    <div class="copy">
      <h2>{drop:.0f}% פחות CO₂<br>בתוך {int(last.year - first.year)} שנים.</h2>
      <div class="t-phase"><span class="t-name"></span></div>
      <div class="ticker"><span class="t-pct">{int(rows.co2.iloc[at.count(0) - 1])}</span>
        <span class="t-label">גרם CO₂ לק"מ, בממוצע לרכב חדש משנת
          <span class="t-year">{years[at.count(0) - 1]}</span></span></div>
      <p class="aside">רכבים חשמליים לא פולטים בכלל, ולכן לא נכללים בממוצע.</p>
    </div>
    <div class="viz line" role="img" aria-label="פליטת CO2 ממוצעת לפי שנת ייצור"
         data-svg="{escape(svg)}"></div>
    <ol class="steps" hidden>{steps}</ol>
  </div>
</section>"""


def _outro(f: Facts) -> str:
    return f"""
<section class="outro" id="ask">
  <h2 class="rv">יש לכם שאלה<br>שלא הופיעה כאן?</h2>
  <p class="rv">כתבו אותה בעברית או באנגלית. נחפש את התשובה בכל {f.vehicles / 1e6:.1f} מיליון הרכבים.</p>
</section>"""


def _topo_map() -> str:
    """Faint contour lines, like a hiking map, as a data URI for a CSS background.

    Each hill is a set of closed rings whose radius wobbles with a few sine waves,
    so the lines look surveyed rather than geometric.
    """
    rings = []
    for cx, cy, count, phase in [(1180, 260, 9, 0.0), (260, 760, 7, 1.7), (760, 40, 4, 3.1)]:
        for k in range(1, count + 1):
            pts = []
            for step in range(73):
                a = 2 * math.pi * step / 72
                r = (34 + 42 * k) * (1 + 0.13 * math.sin(3 * a + phase + k * 0.35)
                                     + 0.07 * math.sin(5 * a + 1.3 * phase)
                                     + 0.05 * math.cos(2 * a + k))
                pts.append(f"{cx + r * math.cos(a):.0f},{cy + r * 0.78 * math.sin(a):.0f}")
            rings.append(f'<polyline points="{" ".join(pts)}"/>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">'
           '<g fill="none" stroke="#064f6e" stroke-opacity="0.07" stroke-width="1.4">'
           + "".join(rings) + "</g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def design_version() -> str:
    """A fingerprint of the story's code, CSS and JS. The rendered story is cached, and
    Streamlit only notices changes to the cached function itself, so this goes into
    the cache key: a pushed design change then shows without rebooting the app."""
    h = hashlib.sha256()
    for path in (Path(__file__), STATIC / "story.css", STATIC / "story.js"):
        h.update(path.read_bytes())
    return h.hexdigest()[:12]


def render(f: Facts) -> str:
    css = (STATIC / "story.css").read_text(encoding="utf-8")
    # The map is generated here and passed through CSS, because st.html strips SVG markup.
    css += '\n.story .hero { background-image: url("' + _topo_map() + '"); }\n'
    js = (STATIC / "story.js").read_text(encoding="utf-8")
    body = "".join([_hero(f), _china(f), _colors(f), _mix(f), _power(f), _race(f), _rarities(f), _co2(f), _outro(f)])
    return f'<style>{css}</style><div class="story">{body}</div><script>{js}</script>'
