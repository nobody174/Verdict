#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/ui/theme.py's dark/light palette switching.

set_active_theme() mutates module-level state — every test that calls
it restores theme.py to DARK afterward (a fixture, not per-test
cleanup scattered inline) so no test run's outcome depends on test
execution order, since the rest of this project's test suite (every
UI-module test) implicitly assumes theme.X reads the DARK palette's
values unless a test explicitly opts into light.
"""

from __future__ import annotations

import pytest

from verdict.ui import theme


@pytest.fixture(autouse=True)
def _restore_dark_theme():
    theme.set_active_theme("dark")
    yield
    theme.set_active_theme("dark")


def test_defaults_to_dark_on_import() -> None:
    assert theme.active_theme() == "dark"
    assert theme.BACKGROUND == theme.DARK.background
    assert theme.ACCENT == theme.DARK.accent


def test_set_active_theme_light_updates_every_module_level_name() -> None:
    theme.set_active_theme("light")

    assert theme.active_theme() == "light"
    assert theme.BACKGROUND == theme.LIGHT.background
    assert theme.SURFACE == theme.LIGHT.surface
    assert theme.BORDER == theme.LIGHT.border
    assert theme.ACCENT == theme.LIGHT.accent
    assert theme.ACCENT_DIM == theme.LIGHT.accent_dim
    assert theme.TEXT_PRIMARY == theme.LIGHT.text_primary
    assert theme.TEXT_SECONDARY == theme.LIGHT.text_secondary
    assert theme.STATUS_SAFE == theme.LIGHT.status_safe
    assert theme.STATUS_CAUTION == theme.LIGHT.status_caution
    assert theme.STATUS_HOLD == theme.LIGHT.status_hold
    assert theme.STATUS_DISMISSED == theme.LIGHT.status_dismissed


def test_set_active_theme_dark_restores_every_module_level_name() -> None:
    theme.set_active_theme("light")
    theme.set_active_theme("dark")

    assert theme.active_theme() == "dark"
    assert theme.BACKGROUND == theme.DARK.background
    assert theme.ACCENT == theme.DARK.accent


def test_dark_and_light_palettes_are_genuinely_different_colors() -> None:
    """Guards against a future edit accidentally making LIGHT an alias
    of DARK (e.g. a copy-paste that forgot to change values) — the two
    palettes existing as distinct real color sets is the entire point
    of this feature."""
    assert theme.DARK.background != theme.LIGHT.background
    assert theme.DARK.text_primary != theme.LIGHT.text_primary
    assert theme.DARK.accent != theme.LIGHT.accent


def _relative_luminance(hex_color: str) -> float:
    """Minimal, test-local WCAG relative-luminance implementation —
    not imported from verdict/ since this project has no existing
    color-math module and adding one just for a test assertion would
    be more than this single check needs; deliberately independent of
    however the palette values themselves were originally derived, so
    this test can't pass merely because it shares a bug with the code
    that picked the colors."""
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4))

    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _contrast_ratio(hex_a: str, hex_b: str) -> float:
    lum_a, lum_b = _relative_luminance(hex_a), _relative_luminance(hex_b)
    lighter, darker = max(lum_a, lum_b), min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize(
    "fg_field,bg_field",
    [
        ("text_primary", "background"),
        ("text_primary", "surface"),
        ("text_secondary", "background"),
        ("text_secondary", "surface"),
        ("accent", "background"),
        ("accent", "surface"),
        ("status_safe", "surface"),
        ("status_caution", "surface"),
        ("status_hold", "surface"),
        ("status_dismissed", "surface"),
    ],
)
def test_light_palette_text_colors_clear_wcag_aa_contrast(fg_field: str, bg_field: str) -> None:
    """Locks in the real contrast-ratio design work behind the light
    palette (verdict/ui/theme.py's module docstring) as an executable
    test, not just a claim in a comment — every text/status color
    against every background it's actually used on in the real UI
    (SURFACE for cards, BACKGROUND for the page) must clear 4.5:1
    (WCAG AA for normal-size text), so a future edit that accidentally
    picks a low-contrast light-mode color fails a test immediately
    instead of only being caught by eye."""
    fg = getattr(theme.LIGHT, fg_field)
    bg = getattr(theme.LIGHT, bg_field)
    assert _contrast_ratio(fg, bg) >= 4.5


@pytest.mark.parametrize(
    "fg_field,bg_field",
    [
        ("text_primary", "background"),
        ("text_primary", "surface"),
        ("text_secondary", "background"),
        ("text_secondary", "surface"),
    ],
)
def test_dark_palette_text_colors_clear_wcag_aa_contrast(fg_field: str, bg_field: str) -> None:
    """Same check applied to the original, already-shipped dark
    palette — confirms the existing, pre-this-feature color choices
    were already accessible (they were designed by eye against a real
    mockup, not measured), and guards against a future edit
    regressing dark-mode contrast while focused on light-mode work."""
    fg = getattr(theme.DARK, fg_field)
    bg = getattr(theme.DARK, bg_field)
    assert _contrast_ratio(fg, bg) >= 4.5


# Built with assistance from Claude Code by Anthropic.
