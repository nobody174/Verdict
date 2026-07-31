#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Shared color palette, sourced from design/mockups/Verdict_Main.png per
design/DESIGN_DIRECTION.md. Background and accent values were sampled
directly from the reference image's pixels, not eyeballed — see that
document for the locked design rationale (including why card.png's
different muted-teal palette was explicitly rejected in favor of this
one, for a single coherent visual direction).
"""

from __future__ import annotations

BACKGROUND = "#141A22"
SURFACE = "#1B2330"
"""Slightly lighter than BACKGROUND — used for cards/panels sitting on
top of the page background, so they read as distinct surfaces."""
BORDER = "#2A3441"

ACCENT = "#5DC5DE"
"""The bright cyan-blue from the shield icon / button borders in the
reference mockup."""
ACCENT_DIM = "#3A5A66"
"""A muted version of ACCENT for secondary/inactive states."""

TEXT_PRIMARY = "#F5F7FA"
TEXT_SECONDARY = "#8B99A8"

# Verdict status colors — UX_SPEC.md 4, established in the card.png
# reference for badge coloring specifically (the one piece of that
# rejected mockup whose color choice still applies, since status colors
# are a semantic convention independent of the two mockups' differing
# background palettes).
STATUS_SAFE = "#4CAF50"
STATUS_CAUTION = "#E6B800"
STATUS_HOLD = "#E05252"
STATUS_DISMISSED = "#6B7684"


# Built with assistance from Claude Code by Anthropic.
