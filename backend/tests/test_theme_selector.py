"""Theme selector follows the WAI-ARIA radio group pattern.

Reads NavBar.jsx directly, so a change that drops the roving tab stop or
the arrow keys fails on the next pytest run. Real key presses are checked
in a browser on a local stack, not here.
"""

import re
from pathlib import Path

NAVBAR_PATH = (
    Path(__file__).resolve().parents[2] / "frontend/src/components/NavBar.jsx"
)

RADIO_THEMES = ["blueprint", "forest", "contrast"]


def _navbar_source():
    return NAVBAR_PATH.read_text(encoding="utf-8")


def test_each_radio_has_roving_tabindex():
    """Only the checked theme is a Tab stop."""
    source = _navbar_source()
    for theme in RADIO_THEMES:
        expected = f'tabIndex={{theme === "{theme}" ? 0 : -1}}'
        assert expected in source, (
            f"missing {expected!r} on the {theme} radio; give the checked "
            "radio tabIndex 0 and the others -1"
        )


def test_radiogroup_handles_keydown():
    """The radiogroup element owns the arrow key handler."""
    source = _navbar_source()
    group = re.search(r'role="radiogroup"[\s\S]*?>', source)
    assert group, "radiogroup element not found in NavBar.jsx"
    assert "onKeyDown={onThemeKeyDown}" in source[group.start() : group.end() + 120], (
        "add onKeyDown={onThemeKeyDown} to the radiogroup element"
    )


def test_modifier_keys_pass_through():
    """Alt, Ctrl or Meta with an arrow is left to the browser (Back etc.)."""
    source = _navbar_source()
    assert "e.altKey || e.ctrlKey || e.metaKey" in source, (
        "onThemeKeyDown must return early when altKey, ctrlKey or metaKey is set"
    )


def test_unknown_stored_theme_falls_back():
    """A stored theme that is not in THEMES falls back to blueprint."""
    source = _navbar_source()
    assert "THEMES.includes(stored)" in source, (
        "validate the stored theme against THEMES and fall back to blueprint"
    )
    assert '? stored : "blueprint"' in source, (
        "an unknown stored value must fall back to blueprint, not leave the group without a tab stop"
    )


def test_arrow_keys_move_and_wrap():
    """Left/Up and Right/Down step through themes with modulo wrap."""
    source = _navbar_source()
    for key in ["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"]:
        assert f"{key}:" in source, f"onThemeKeyDown must handle {key}"
    assert "THEMES.length) % THEMES.length" in source, (
        "next index must wrap with (i + step + THEMES.length) % THEMES.length"
    )
    assert "radios[next].focus()" in source, (
        "arrow keys must move focus to the new radio, not only select it"
    )
