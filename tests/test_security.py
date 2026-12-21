"""Abuse limits around the LLM, and safe CSV downloads."""

import io

import pandas as pd

from app.ratelimit import SlidingWindowLimiter
from app.ui.pages import csv_bytes


def test_limiter_caps_questions_per_window():
    now = [0.0]
    limiter = SlidingWindowLimiter(limit=3, window=60, clock=lambda: now[0])
    assert [limiter.try_acquire() for _ in range(4)] == [True, True, True, False]
    now[0] = 59.9
    assert not limiter.try_acquire()
    now[0] = 60.0  # the first questions have left the window
    assert limiter.try_acquire()


def test_csv_neutralises_formulas():
    df = pd.DataFrame({"name": ["=HYPERLINK(\"http://x\")", "@SUM(A1)", "טויוטה"], "n": [-1, 2, 3]})
    back = pd.read_csv(io.BytesIO(csv_bytes(df)), encoding="utf-8-sig")
    assert back.name.tolist() == ["'=HYPERLINK(\"http://x\")", "'@SUM(A1)", "טויוטה"]
    assert back.n.tolist() == [-1, 2, 3]  # numbers are left alone
