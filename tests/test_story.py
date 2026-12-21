"""The story's pinned charts step through phases, not single years."""

from app.ui import story


def test_rising_phases_keep_a_dip_year_in_place():
    # China's share: the 2019 dip (0.5) stays in the phase 2018 reached.
    assert story._phases([0.2, 1.4, 0.5, 12, 30], story.CHINA_PHASES) == [0, 1, 1, 2, 3]


def test_falling_phases():
    regular = [95.9, 84.9, 78.3, 58.7, 41.6]
    assert story._phases(regular, story.MIX_PHASES, falling=True) == [0, 0, 1, 2, 3]


def test_phase_steps_label_each_phase_with_its_years():
    at, steps = story._phase_steps([2019, 2020, 2021], ["146", "145", "139"], [0, 0, 2], story.CO2_PHASES)
    assert at == [0, 0, 1]  # unused phases are skipped
    assert steps.count("data-step") == 2
    assert 'data-name="2019–2020 · נקודת המוצא"' in steps and 'data-val="145"' in steps
    assert 'data-name="2021 · הצלילה"' in steps


def test_design_version_changes_with_the_story_assets(tmp_path, monkeypatch):
    # A changed CSS file must give a new cache key, so a push shows without a reboot.
    for name in ("story.css", "story.js"):
        (tmp_path / name).write_text("a", encoding="utf-8")
    monkeypatch.setattr(story, "STATIC", tmp_path)
    before = story.design_version()
    (tmp_path / "story.css").write_text("b", encoding="utf-8")
    assert story.design_version() != before
