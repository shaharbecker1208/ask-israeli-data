"""Pick and draw the right visual for a query result.

The decision is deterministic (not left to the LLM), from the result's shape:
  one number                     -> a big headline number
  label + number, 2-40 rows      -> bars (horizontal for categories, vertical for years)
  date + number                  -> a line
  anything else                  -> the table only
Single-series charts use one hue (teal) and need no legend; the hovered bar turns
orange. Bars grow from the right, matching the right-to-left page.
"""

from dataclasses import dataclass
from typing import Literal

import altair as alt
import pandas as pd

from app.ui.theme import HAIRLINE, ORANGE, TEAL, TEXT_SECONDARY

Kind = Literal["number", "hbar", "vbar", "line", "table"]
FONT = "Heebo, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"


@dataclass
class Visual:
    kind: Kind
    label_col: str | None = None
    value_col: str | None = None


def _is_year(series: pd.Series) -> bool:
    if not pd.api.types.is_integer_dtype(series):
        return False
    s = series.dropna()
    return not s.empty and s.between(1950, 2035).all()


def choose_visual(df: pd.DataFrame) -> Visual:
    if df is None or df.empty:
        return Visual("table")
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not _is_year(df[c])]
    if df.shape == (1, 1) and numeric:
        return Visual("number", value_col=df.columns[0])
    if df.shape[1] == 2 and 2 <= len(df) <= 40 and len(numeric) == 1:
        value = numeric[0]
        label = next(c for c in df.columns if c != value)
        if pd.api.types.is_datetime64_any_dtype(df[label]):
            return Visual("line", label, value)
        if _is_year(df[label]):
            return Visual("vbar", label, value)
        return Visual("hbar", label, value)
    return Visual("table")


def format_number(value) -> str:
    """Thousands separators; one decimal only when the value is not whole."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{f:,.0f}" if f.is_integer() else f"{f:,.1f}"


def _configure(chart: alt.Chart) -> alt.Chart:
    return (
        chart.configure(font=FONT)
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=TEXT_SECONDARY, titleColor=TEXT_SECONDARY, labelFontSize=12,
            gridColor=HAIRLINE, domain=False, ticks=False, labelPadding=8,
        )
    )


def bar_chart(df: pd.DataFrame, label: str, value: str, horizontal: bool = True,
              height: int | None = None) -> alt.Chart:
    """Single-hue bars; `height` fixes the plot height (e.g. to align charts side by side)."""
    hover = alt.selection_point(on="pointerover", clear="pointerout", fields=[label], empty=False)
    color = alt.condition(hover, alt.value(ORANGE), alt.value(TEAL))
    tooltip = [alt.Tooltip(label, title=label), alt.Tooltip(value, title=value, format=",")]
    value_axis = alt.Axis(format="~s", title=None, grid=True, tickCount=5)

    if horizontal:
        rows = len(df)
        chart = (
            alt.Chart(df)
            .mark_bar(cornerRadiusTopLeft=5, cornerRadiusBottomLeft=5, height={"band": 0.62})
            .encode(
                # reverse=True: bars start at the right edge and grow leftwards (RTL).
                x=alt.X(value, type="quantitative", axis=value_axis, scale=alt.Scale(reverse=True)),
                y=alt.Y(label, type="nominal", sort="-x", title=None,
                        axis=alt.Axis(orient="right", labelLimit=180, labelFontSize=13, labelColor=TEAL)),
                color=color, tooltip=tooltip,
            )
            .properties(height=height or max(160, 34 * rows))
        )
    else:
        chart = (
            alt.Chart(df)
            .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, width={"band": 0.7})
            .encode(
                x=alt.X(f"{label}:O", title=None, sort=None,
                        axis=alt.Axis(labelAngle=0, labelOverlap=True)),
                y=alt.Y(value, type="quantitative",
                        axis=alt.Axis(format="~s", title=None, orient="right", tickCount=5)),
                color=color, tooltip=tooltip,
            )
            .properties(height=height or 300)
        )
    return _configure(chart.add_params(hover))


def line_chart(df: pd.DataFrame, label: str, value: str) -> alt.Chart:
    base = alt.Chart(df).encode(
        x=alt.X(label, type="temporal", title=None),
        y=alt.Y(value, type="quantitative", title=None, axis=alt.Axis(format="~s", orient="right")),
    )
    line = base.mark_line(color=TEAL, strokeWidth=2.5)
    points = base.mark_point(color=TEAL, filled=True, size=40).encode(
        tooltip=[alt.Tooltip(label, title=label), alt.Tooltip(value, title=value, format=",")]
    )
    return _configure((line + points).properties(height=300))


def rtl_table(df: pd.DataFrame) -> pd.DataFrame:
    """Reverse column order so the first column shows on the right.

    st.dataframe draws left-to-right only; flipping the columns gives the
    right-to-left reading order a Hebrew table should have.
    """
    return df[df.columns[::-1]]
