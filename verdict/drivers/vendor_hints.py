#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Vendor classification heuristic for driver records — Phase 2.

Pure function, no I/O. Exists to answer "which vendor-native version
source (design in verdict/drivers/vendor_sources.py) would this driver
map to" from a manufacturer/device-name string, without pretending to
recognize vendors it doesn't actually recognize. 'unknown' is the
correct, honest answer for anything this heuristic can't confidently
classify — never guessed at from a partial/fuzzy match.
"""

from __future__ import annotations

# Ordered from most to least specific where overlap is possible (e.g.
# "nvidia" appearing in a manufacturer string is unambiguous, so order
# doesn't functionally matter much here, but kept alphabetical for
# auditability).
_VENDOR_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("amd", ("advanced micro devices", "amd", "ati technologies", "radeon")),
    ("asus", ("asustek", "asus")),
    ("intel", ("intel corporation", "intel(r)", "intel ")),
    ("nvidia", ("nvidia",)),
    ("realtek", ("realtek",)),
)


def classify_vendor(manufacturer: str | None, device_name: str | None) -> str:
    """Returns a lowercase vendor tag ('nvidia', 'amd', 'intel', 'asus',
    'realtek') or 'unknown' if neither input string matches a known
    marker. Case-insensitive substring matching against both fields —
    manufacturer is authoritative when present, but device_name is
    checked too since some drivers report a generic/OEM manufacturer
    string with the real vendor only identifiable from the device name
    (e.g. some laptop-bundled peripheral drivers).
    """
    haystack = " ".join(part for part in (manufacturer, device_name) if part).lower()
    if not haystack:
        return "unknown"

    for vendor_tag, markers in _VENDOR_MARKERS:
        if any(marker in haystack for marker in markers):
            return vendor_tag

    return "unknown"


# Built with assistance from Claude Code by Anthropic.
