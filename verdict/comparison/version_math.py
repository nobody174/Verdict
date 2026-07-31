#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Version parsing/comparison helpers for the Comparison Engine.

Pure functions, no I/O — this module exists to keep the messy reality of
"real-world version strings are not always clean semver" out of
comparison.py's main logic. Windows software versions are frequently
4-component (e.g. "7.10.1464.1889"), so this is a loose numeric-tuple
comparer rather than a strict semver parser, with an explicit failure
mode for anything that can't be parsed at all.
"""

from __future__ import annotations

import re

_VERSION_TOKEN = re.compile(r"\d+")


def _parse(version: str) -> tuple[int, ...] | None:
    """Extracts leading dot-separated integer components from a version
    string. Returns None if no numeric components can be found at all —
    e.g. purely textual versions like "latest" or "unknown".

    Deliberately lenient about trailing non-numeric suffixes (e.g.
    "1.2.3-beta" parses as (1, 2, 3), ignoring "-beta") — Phase 1's
    update_delta is a coarse signal, not an exact semver-prerelease
    comparison, and refusing to compare anything with a suffix would
    make the majority of real-world installer versions produce
    'unknown', which is a worse trust outcome than a slightly coarse
    but honest comparison.
    """
    if not version or not version.strip():
        return None

    # Only look at the leading run of the string up to the first
    # character that isn't a digit or a dot, so "1.2.3-beta+build" and
    # "1.2.3 (x64)" both parse as (1, 2, 3) without picking up stray
    # digits from a build suffix later in the string.
    match = re.match(r"^\s*(\d+(?:\.\d+)*)", version)
    if not match:
        return None

    parts = match.group(1).split(".")
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return None


def compare_versions(installed: str | None, latest: str | None) -> str:
    """Returns one of 'none', 'patch', 'minor', 'major', 'unknown'.

    'unknown' whenever either input is missing/unparseable — this
    function never guesses at a delta it can't actually support, per the
    Trust Model (ARCHITECTURE.md 4).
    """
    if installed is None or latest is None:
        return "unknown"

    installed_parts = _parse(installed)
    latest_parts = _parse(latest)
    if installed_parts is None or latest_parts is None:
        return "unknown"

    # Pad the shorter tuple with zeros so (1, 2) vs (1, 2, 0, 1) compares
    # component-wise correctly instead of raising or truncating.
    length = max(len(installed_parts), len(latest_parts))
    installed_padded = installed_parts + (0,) * (length - len(installed_parts))
    latest_padded = latest_parts + (0,) * (length - len(latest_parts))

    if installed_padded >= latest_padded:
        # Installed is already at or ahead of "latest" (e.g. a pre-release
        # build, or the version source is stale) — no update available.
        return "none"

    if installed_padded[0] != latest_padded[0]:
        return "major"
    if len(installed_padded) > 1 and installed_padded[1] != latest_padded[1]:
        return "minor"
    if installed_padded == latest_padded:
        return "none"
    return "patch"


# Built with assistance from Claude Code by Anthropic.
