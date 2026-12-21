"""UI logic that doesn't need a browser: picking a visual, number formatting, the story script."""

import re

import pandas as pd
import pytest

from app.ui import story
from app.ui.charts import choose_visual, format_number


@pytest.mark.parametrize(
    ("df", "kind"),
    [
        (pd.DataFrame({"n": [254150]}), "number"),
        (pd.DataFrame({"brand": ["טויוטה", "קיה", "מזדה"], "n": [3, 2, 1]}), "hbar"),
        (pd.DataFrame({"year": [2023, 2024, 2025], "n": [1, 2, 3]}), "vbar"),
        (pd.DataFrame({"month": pd.to_datetime(["2025-01-01", "2025-02-01"]), "n": [1, 2]}), "line"),
        (pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]}), "table"),
        (pd.DataFrame({"brand": ["טויוטה"] * 50, "n": range(50)}), "table"),  # too many bars
        (pd.DataFrame(), "table"),
    ],
)
def test_choose_visual(df, kind):
    assert choose_visual(df).kind == kind


@pytest.mark.parametrize(
    ("value", "text"),
    [(4203898, "4,203,898"), (214.25, "214.2"), (6.0, "6"), ("טויוטה", "טויוטה"), (None, "None")],
)
def test_format_number(value, text):
    assert format_number(value) == text


def test_story_script_has_no_tag_like_text():
    # st.html cleans the page's HTML; text such as "<svg>" inside the script (even in a
    # comment) made it drop the whole script, which silently stopped every animation.
    js = (story.STATIC / "story.js").read_text(encoding="utf-8")
    assert not re.search(r"</?[a-zA-Z]", js)
