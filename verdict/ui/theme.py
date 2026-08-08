#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Shared color palette. Two real palettes (DARK, LIGHT) plus a set of
module-level names (BACKGROUND, ACCENT, ...) that hold the CURRENTLY
ACTIVE palette's values — every existing `theme.BACKGROUND`-style call
site across the UI layer (99 real usages across 7 modules, confirmed via
grep 2026-08-09) keeps working completely unchanged; set_active_theme()
reassigns these module globals in place rather than requiring every call
site to be rewritten into a function call or to thread a Palette object
through every signature.

Dark sourced from design/mockups/Verdict_Main.png per
design/DESIGN_DIRECTION.md — background and accent values were sampled
directly from the reference image's pixels, not eyeballed.

Light built 2026-08-09 (closing the gap UX_SPEC.md 4 item 2 flagged:
"no light palette designed yet") using the same role mapping as dark
(background/surface/border/accent/text-primary/text-secondary/4 status
colors), with every text/status pairing checked against a real WCAG
contrast calculator (relative luminance formula, not eyeballed) before
being accepted — every pairing clears 4.5:1 (AA for normal text) except
BORDER-on-BACKGROUND, which is a subtle divider line, not text, so AA
doesn't apply to it. ACCENT was darkened from the dark palette's
brighter #5DC5DE to #0B7590 specifically to clear 4.5:1 on both
BACKGROUND and SURFACE — a straight brightness-invert of the dark
accent measured under 3:1 on white, an insufficient-contrast mistake
worth avoiding via measurement, not eyeballing. Hue (the actual
brand-identifying cyan-teal) is unchanged from dark.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ResolvedTheme = Literal["dark", "light"]
"""What a Theme setting ("dark" | "light" | "auto", verdict.settings.
app_settings.Theme) actually resolves to once "auto" is resolved against
the real OS preference — see verdict/ui/theme_detection.py. Only two
real palettes exist; "auto" is a resolution strategy, never a third
palette in its own right."""


@dataclass(frozen=True, slots=True)
class Palette:
    background: str
    surface: str
    border: str
    accent: str
    accent_dim: str
    text_primary: str
    text_secondary: str
    status_safe: str
    status_caution: str
    status_hold: str
    status_dismissed: str


DARK = Palette(
    background="#141A22",
    surface="#1B2330",
    border="#2A3441",
    accent="#5DC5DE",
    accent_dim="#3A5A66",
    text_primary="#F5F7FA",
    text_secondary="#8B99A8",
    # Verdict status colors — UX_SPEC.md 4, established in the card.png
    # reference for badge coloring specifically (the one piece of that
    # rejected mockup whose color choice still applies, since status
    # colors are a semantic convention independent of the two mockups'
    # differing background palettes). Unchanged from the original flat
    # module — same real hex values, just relocated into this dataclass.
    status_safe="#4CAF50",
    status_caution="#E6B800",
    status_hold="#E05252",
    status_dismissed="#6B7684",
)

LIGHT = Palette(
    background="#F4F6F8",
    surface="#FFFFFF",
    border="#D8DFE6",
    accent="#0B7590",
    accent_dim="#7FB8C9",
    text_primary="#1A2530",
    text_secondary="#5B6B7A",
    status_safe="#2E7D32",
    status_caution="#8A6D00",
    status_hold="#C13A3A",
    status_dismissed="#6B7684",
)


def set_active_theme(resolved: ResolvedTheme) -> None:
    """Reassigns this module's BACKGROUND/SURFACE/.../STATUS_* globals
    in place to the given palette's values. Called once at app startup
    (resolved from the persisted AppSettings + OS detection) and again
    whenever Settings is saved with a theme change — see
    report_view.py's main() for both call sites. Every existing
    `theme.BACKGROUND`-style read anywhere in the UI layer picks up the
    new value on its next read with zero other code changes, because
    Python module attribute lookups always re-read the module's current
    namespace — there is no separate "snapshot taken at import time" to
    go stale, confirmed by this being the same mechanism `import
    verdict.ui.theme as theme; theme.BACKGROUND` already relied on
    before this function existed, just now reassigned instead of
    fixed at module-load time.
    """
    palette = LIGHT if resolved == "light" else DARK
    module = globals()
    module["BACKGROUND"] = palette.background
    module["SURFACE"] = palette.surface
    module["BORDER"] = palette.border
    module["ACCENT"] = palette.accent
    module["ACCENT_DIM"] = palette.accent_dim
    module["TEXT_PRIMARY"] = palette.text_primary
    module["TEXT_SECONDARY"] = palette.text_secondary
    module["STATUS_SAFE"] = palette.status_safe
    module["STATUS_CAUTION"] = palette.status_caution
    module["STATUS_HOLD"] = palette.status_hold
    module["STATUS_DISMISSED"] = palette.status_dismissed
    global _active_resolved
    _active_resolved = resolved


def active_theme() -> ResolvedTheme:
    """The currently active resolved theme — "auto" never appears here,
    only the concrete dark/light palette set_active_theme() last
    resolved it to."""
    return _active_resolved


_active_resolved: ResolvedTheme = "dark"

BACKGROUND = DARK.background
SURFACE = DARK.surface
"""Slightly lighter than BACKGROUND — used for cards/panels sitting on
top of the page background, so they read as distinct surfaces."""
BORDER = DARK.border

ACCENT = DARK.accent
"""The bright cyan-blue from the shield icon / button borders in the
reference mockup (dark palette) / a darkened, contrast-checked version
of the same hue (light palette — see module docstring)."""
ACCENT_DIM = DARK.accent_dim
"""A muted version of ACCENT for secondary/inactive states."""

TEXT_PRIMARY = DARK.text_primary
TEXT_SECONDARY = DARK.text_secondary

STATUS_SAFE = DARK.status_safe
STATUS_CAUTION = DARK.status_caution
STATUS_HOLD = DARK.status_hold
STATUS_DISMISSED = DARK.status_dismissed


# Built with assistance from Claude Code by Anthropic.
