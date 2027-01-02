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
SURFACE_TOKENS = ["bg", "surface", "card", "table-surface", "header-bg"]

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


# Tinted states: text sits on a translucent accent or danger tint, so the tint
# is composited over each surface first. The literal tints are the ones in
# nav.css for the voted buttons.
LITERAL_TINTS = {
    "voted-up": (240, 130, 26, 0.15),
    "voted-down": (255, 60, 60, 0.15),
}


def _check_tints(theme, mode):
    tokens = THEMES[(theme, mode)]
    page = _solid_surface(tokens, "bg", (0, 0, 0))
    text = _resolve(tokens, "text")
    failures = []
    for surface in SURFACE_TOKENS:
        backdrop = _solid_surface(tokens, surface, page)
        if backdrop is None:
            continue
        tints = {"accent-glow": _resolve(tokens, "accent-glow")}
        for name, (r, g, b, a) in LITERAL_TINTS.items():
            tints[name] = ((r, g, b), a)
        for name, tint in tints.items():
            if tint is None:
                failures.append(f"{theme}/{mode}: --{name} is missing")
                continue
            shown_tint = _composite(tint, backdrop)
            ratio = _ratio(text[0], shown_tint)
            if ratio < 4.5:
                failures.append(
                    f"{theme}/{mode}: --text on the {name} tint over "
                    f"--{surface} is {ratio:.2f}:1, needs 4.5:1"
                )
    return failures


@pytest.mark.parametrize("theme,mode", sorted(THEMES))
def test_tinted_states_meet_aa(theme, mode):
    failures = _check_tints(theme, mode)
    assert not failures, "\n".join(
        failures
        + [
            (
                "Fix: the tinted states (active pill, picker count, voted buttons) "
                "use --text, so change the tint or the --text token, not the colour "
                "of the text on the tint."
            )
        ]
    )


PLAIN_DECL = re.compile(r"([a-z-]+)\s*:\s*([^;]+?)\s*(?:;|$)")


def _merged_decls(text, selector, filename):
    """Every declaration for selector, later rules overriding earlier ones.

    A selector counts when it appears in a comma-separated list, so a grouped
    rule or a later override cannot hide a declaration.
    """
    found = {}
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    for sel, body in BLOCK.findall(text):
        if selector in [s.strip() for s in sel.split(",")]:
            found.update(PLAIN_DECL.findall(body))
    if not found:
        raise AssertionError(f"{selector} rule is missing from {filename}")
    return found


def _rule_decls(selector):
    return _merged_decls(CSS_PATH.read_text(), selector, "global.css")


def test_footer_joke_not_faded():
    """The footer joke uses a theme text token with no opacity or filter."""
    decls = _rule_decls(".footer-joke")
    assert "opacity" not in decls, "footer-joke must not use opacity"
    assert "filter" not in decls, "footer-joke must not use filter"
    assert decls.get("color", "").strip() == "var(--text-dim)"


STYLES = Path(__file__).resolve().parents[2] / "frontend/src/styles"
TINTED_RULES = [
    (".filter-pill.active", "leaderboard.css"),
    (".picker-count", "picker.css"),
    (".vote-up.voted", "nav.css"),
    (".vote-down.voted", "nav.css"),
]


def _css_rule_decls(selector, filename):
    return _merged_decls((STYLES / filename).read_text(), selector, filename)


def test_disabled_secondary_has_no_opacity():
    """Disabled secondary button dims by colour, not opacity or filter.

    Opacity fades the text under the surface colour, so a theme's text
    contrast stops holding while the button is disabled, and a transition
    out of that state can be read by axe mid-fade (2.25:1 on contrast).
    """
    decls = _rule_decls(".btn-secondary:disabled")
    assert "opacity" not in decls, "btn-secondary:disabled must not use opacity"
    assert "filter" not in decls, "btn-secondary:disabled must not use filter"
    assert decls.get("border-color", "").strip() == "var(--text-dim)", (
        "btn-secondary:disabled border must use var(--text-dim), the same token "
        "as its text"
    )


@pytest.mark.parametrize("theme,mode", sorted(THEMES))
def test_disabled_secondary_text_meets_aa(theme, mode):
    """The disabled secondary button text meets 4.5:1 on every surface."""
    tokens = THEMES[(theme, mode)]
    page = _solid_surface(tokens, "bg", (0, 0, 0))
    color = _rule_decls(".btn-secondary:disabled").get("color", "").strip()
    ref = re.fullmatch(r"var\(--([a-z0-9-]+)\)", color)
    assert ref, ".btn-secondary:disabled colour must be a theme token"
    fg = _resolve(tokens, ref.group(1))
    assert fg is not None, f"{theme}/{mode}: --{ref.group(1)} is missing"
    failures = []
    for surface in SURFACE_TOKENS:
        backdrop = _solid_surface(tokens, surface, page)
        if backdrop is None:
            continue
        rgb, alpha = fg
        shown = _composite((rgb, alpha), backdrop) if alpha < 1 else rgb
        ratio = _ratio(shown, backdrop)
        if ratio < 4.5:
            failures.append(
                f"{theme}/{mode}: disabled .btn-secondary --{ref.group(1)} on "
                f"--{surface} is {ratio:.2f}:1, needs 4.5:1"
            )
    assert not failures, "\n".join(
        failures
        + [
            (
                "Fix: dim a disabled .btn-secondary with a theme text token "
                "(color: var(--text-dim)), never with opacity."
            )
        ]
    )


@pytest.mark.parametrize("theme,mode", sorted(THEMES))
def test_disabled_secondary_edge_3_to_1(theme, mode):
    """The disabled secondary button edge meets 3:1 on every surface."""
    tokens = THEMES[(theme, mode)]
    page = _solid_surface(tokens, "bg", (0, 0, 0))
    edge = _rule_decls(".btn-secondary:disabled").get("border-color", "").strip()
    ref = re.fullmatch(r"var\(--([a-z0-9-]+)\)", edge)
    assert ref, ".btn-secondary:disabled border-color must be a theme token"
    fg = _resolve(tokens, ref.group(1))
    assert fg is not None, f"{theme}/{mode}: --{ref.group(1)} is missing"
    failures = []
    for surface in SURFACE_TOKENS:
        backdrop = _solid_surface(tokens, surface, page)
        if backdrop is None:
            continue
        rgb, alpha = fg
        shown = _composite((rgb, alpha), backdrop) if alpha < 1 else rgb
        ratio = _ratio(shown, backdrop)
        if ratio < 3.0:
            failures.append(
                f"{theme}/{mode}: disabled .btn-secondary border --{ref.group(1)} "
                f"on --{surface} is {ratio:.2f}:1, needs 3:1"
            )
    assert not failures, "\n".join(failures)


def test_tinted_rules_use_text_token():
    """Tinted states set their text colour to --text, the token tested above."""
    for selector, filename in TINTED_RULES:
        decls = _css_rule_decls(selector, filename)
        assert decls.get("color", "").strip() == "var(--text)", (
            f"{selector} in {filename} must use color: var(--text) so it keeps "
            "4.5:1 on its tint"
        )


def test_theme_toggle_does_not_clip_focus_ring():
    """The theme selector group must not clip the focus ring of its buttons.

    The ring is drawn 2px outside each button, so overflow hidden on the group
    cuts it to a single bar. Round the end buttons instead.
    """
    decls = _css_rule_decls(".theme-toggle", "nav.css")
    overflow = decls.get("overflow", "").strip()
    assert overflow not in ("hidden", "clip"), (
        ".theme-toggle clips its buttons, so the focus ring is cut to one bar. "
        "Remove overflow from .theme-toggle in frontend/src/styles/nav.css and "
        "round .theme-btn:first-child and :last-child instead."
    )


# The footer credit and the popup photo and text credits are plain text, so
# they take their colour from a theme token and must meet 4.5:1 in every theme.
CREDIT_RULES = [
    (".footer", "global.css"),
    (".footer a", "global.css"),
    (".modal-text-credit", "global.css"),
    (".modal-text-credit a", "global.css"),
]


def _credit_color_ref(selector, filename):
    """The theme token a credit rule's colour names, e.g. text-dim."""
    color = _css_rule_decls(selector, filename).get("color", "").strip()
    ref = re.fullmatch(r"var\(--([a-z0-9-]+)\)", color)
    assert ref, f"{selector} colour must be a theme token, not {color!r}"
    return ref.group(1)


@pytest.mark.parametrize("theme,mode", sorted(THEMES))
def test_footer_popup_credit_text_aa(theme, mode):
    """Footer and popup credit text meets 4.5:1 on every surface."""
    tokens = THEMES[(theme, mode)]
    page = _solid_surface(tokens, "bg", (0, 0, 0))
    failures = []
    for selector, filename in CREDIT_RULES:
        name = _credit_color_ref(selector, filename)
        fg = _resolve(tokens, name)
        assert fg is not None, f"{theme}/{mode}: --{name} is missing"
        rgb, alpha = fg
        for surface in SURFACE_TOKENS:
            backdrop = _solid_surface(tokens, surface, page)
            if backdrop is None:
                continue
            shown = _composite((rgb, alpha), backdrop) if alpha < 1 else rgb
            ratio = _ratio(shown, backdrop)
            if ratio < 4.5:
                failures.append(
                    f"{theme}/{mode}: {selector} --{name} on --{surface} is "
                    f"{ratio:.2f}:1, needs 4.5:1"
                )
    assert not failures, "\n".join(
        failures
        + [
            (
                "Fix: pick a text token (--text-dim or --text-muted) that reaches "
                "4.5:1 on every surface in frontend/src/styles/global.css."
            )
        ]
    )
