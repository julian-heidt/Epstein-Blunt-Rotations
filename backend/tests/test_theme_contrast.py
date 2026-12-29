"""WCAG 2.2 AA contrast check for every colour theme in global.css.

Reads the token blocks straight from the stylesheet, so a colour edit is
checked on the next pytest run with no browser needed.
"""

import re
from pathlib import Path

import pytest

CSS_PATH = Path(__file__).resolve().parents[2] / "frontend/src/styles/global.css"

TEXT_TOKENS = [
    "text",
    "text-dim",
    "text-muted",
    "muted",
    "secondary",
    "success",
    "danger",
    "accent-ink",
]
# Non-text: the focus ring and button edges need 3:1 against the surface.
NON_TEXT_TOKENS = ["accent"]
SURFACE_TOKENS = ["bg", "surface", "card", "table-surface"]

BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECL = re.compile(r"--([a-z0-9-]+)\s*:\s*([^;]+);")
THEME_SEL = re.compile(r'data-theme="([a-z]+)"\]\[data-mode="([a-z]+)"')


def _parse_hex(value):
    h = value.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4)), 1.0


def _parse_rgba(value):
    nums = [float(x) for x in re.findall(r"[-\d.]+", value)]
    rgb = tuple(int(v) for v in nums[:3])
    alpha = nums[3] if len(nums) > 3 else 1.0
    return rgb, alpha


def _parse_color(value):
    value = value.strip()
    if value.startswith("#"):
        return _parse_hex(value)
    if value.startswith("rgb"):
        return _parse_rgba(value)
    return None


def _composite(fg, bg):
    (rgb, alpha), backdrop = fg, bg
    return tuple(round(alpha * c + (1 - alpha) * b) for c, b in zip(rgb, backdrop))


def _luminance(rgb):
    def chan(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (chan(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _ratio(a, b):
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _load_themes():
    """Return {(theme, mode): {token: raw value}} for each theme block."""
    text = CSS_PATH.read_text()
    themes = {("blueprint", "dark"): {}}
    for selector, body in BLOCK.findall(text):
        selector = selector.strip()
        decls = dict(DECL.findall(body))
        if selector.startswith(":root"):
            themes[("blueprint", "dark")].update(decls)
            continue
        for theme, mode in THEME_SEL.findall(selector):
            themes.setdefault((theme, mode), {}).update(decls)
    return themes


def _resolve(tokens, name, seen=()):
    raw = tokens.get(name)
    if raw is None:
        return None
    raw = raw.strip()
    ref = re.fullmatch(r"var\(--([a-z0-9-]+)\)", raw)
    if ref:
        if ref.group(1) in seen:
            return None
        return _resolve(tokens, ref.group(1), seen + (name,))
    return _parse_color(raw)


def _solid_surface(tokens, name, page):
    color = _resolve(tokens, name)
    if color is None:
        return None
    rgb, alpha = color
    if alpha < 1:
        return _composite((rgb, alpha), page)
    return rgb


THEMES = _load_themes()


def _check_theme(theme, mode):
    tokens = THEMES[(theme, mode)]
    page = _solid_surface(tokens, "bg", (0, 0, 0))
    assert page is not None, f"{theme}/{mode}: --bg is missing"
    failures = []
    for surface in SURFACE_TOKENS:
        backdrop = _solid_surface(tokens, surface, page)
        if backdrop is None:
            continue
        for token in TEXT_TOKENS:
            fg = _resolve(tokens, token)
            if fg is None:
                continue
            rgb, alpha = fg
            shown = _composite((rgb, alpha), backdrop) if alpha < 1 else rgb
            ratio = _ratio(shown, backdrop)
            if ratio < 4.5:
                failures.append(
                    f"{theme}/{mode}: --{token} on --{surface} is {ratio:.2f}:1, "
                    "needs 4.5:1"
                )
        for token in NON_TEXT_TOKENS:
            edge = _resolve(tokens, token)
            if edge is None:
                continue
            rgb, alpha = edge
            shown = _composite((rgb, alpha), backdrop) if alpha < 1 else rgb
            ratio = _ratio(shown, backdrop)
            if ratio < 3.0:
                failures.append(
                    f"{theme}/{mode}: --{token} (focus ring) on --{surface} is "
                    f"{ratio:.2f}:1, needs 3:1"
                )
    return failures


def test_every_theme_is_declared():
    assert ("blueprint", "dark") in THEMES
    assert ("blueprint", "light") in THEMES
    assert ("forest", "dark") in THEMES
    assert ("forest", "light") in THEMES
    assert ("contrast", "dark") in THEMES
    assert ("contrast", "light") in THEMES


FIX_HINT = (
    "Fix: edit the token in frontend/src/styles/global.css so text reaches "
    "4.5:1 on that surface (focus ring --accent reaches 3:1)."
)


@pytest.mark.parametrize("theme,mode", sorted(THEMES))
def test_theme_text_contrast_meets_aa(theme, mode):
    failures = _check_theme(theme, mode)
    assert not failures, "\n".join(failures + [FIX_HINT])
