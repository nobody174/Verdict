#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Winget package manifest metadata — UX_SPEC.md 4.1's online-lookup
category/description tier.

Real, vendor-authored data from the same hash-pinned, PR-reviewed winget
manifest repo already trusted for version data (ARCHITECTURE.md 4), via
the same `winget show` subprocess call already made for version lookups
(verdict/sources/winget_source.py) — this module parses additional
fields that call's output already contains beyond `Version:`, rather
than making a second network round-trip.

Confirmed against real `winget show` output during manual verification
(Piriform.CCleaner, 7zip.7zip, JetBrains.PyCharm.Professional,
Discord.Discord, Docker.DockerDesktop, and 6 more) before this module was
written: `Publisher:`, `Moniker:`, and `Description:` are reliably
present and substantive for real packages. `Tags:` exists as a field but
was EMPTY in every one of the 10 real packages checked — parsed here for
completeness/future-proofing (winget may populate it more in the
future), but no tag-to-category mapping is built on top of it in this
pass, since building meaningful logic on a field with a 0/10 real-world
hit rate would be untested-in-practice dead code, not a real feature.
"""

from __future__ import annotations

import subprocess

from verdict.models import WingetMetadata
from verdict.sources.winget_cli import looks_like_no_match, run_winget_show


def _parse_field(raw_output: str, prefix: str) -> str | None:
    """Extracts a `Prefix: value` field, same matching style as
    winget_source.py's _parse_show_output — only an unindented line
    starting with the literal prefix counts, so multi-line indented
    blocks (Release Notes, Documentation) are never mistaken for a
    top-level field.

    Handles BOTH real shapes winget's own output uses for a field's
    value, confirmed via real `winget show` output across multiple
    packages (2026-08-09 bug find): a short value stays inline on the
    same line (`Description: Inject instant speed...`, e.g.
    Piriform.CCleaner), but a long value is wrapped onto one or more
    indented continuation lines below a bare `Prefix:` header (e.g.
    Git.Git, RaspberryPiFoundation.RaspberryPiImager) — winget itself
    decides which shape to use per-package, not something this parser
    can predict from the prefix alone. The original version only
    handled the inline shape, which happened to be correct for every
    package checked during that pass (all had short descriptions) but
    silently returned None for every package with a long one — a real,
    confirmed regression found via a user report that Git/Godot Engine/
    Raspberry Pi Imager/GPU-Z/other real installed apps with genuine
    winget descriptions were all showing 'no description available'."""
    lines = raw_output.splitlines()
    for i, line in enumerate(lines):
        if not line.startswith(prefix):
            continue
        inline_value = line[len(prefix):].strip()
        if inline_value:
            return inline_value

        continuation_lines = []
        for next_line in lines[i + 1 :]:
            if not next_line.strip():
                break
            if not next_line[:1].isspace():
                break
            continuation_lines.append(next_line.strip())
        return " ".join(continuation_lines) or None
    return None


def _parse_tags(raw_output: str) -> tuple[str, ...]:
    raw_value = _parse_field(raw_output, "Tags:")
    if not raw_value:
        return ()
    return tuple(tag.strip() for tag in raw_value.split(",") if tag.strip())


def fetch_winget_metadata(winget_id: str) -> WingetMetadata | None:
    """Returns real vendor-authored metadata for a winget package id, or
    None if unavailable (blank id, package not found, winget missing,
    timeout, or any other failure) — never raises, never fabricates a
    partial/guessed result. Same fail-closed contract as
    WingetVersionSource.latest_version_for, deliberately kept consistent
    rather than inventing a different error-handling shape for a
    sibling lookup against the same underlying command.
    """
    if not winget_id or not winget_id.strip() or winget_id.startswith("ARP\\"):
        return None

    try:
        result = run_winget_show(winget_id)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None

    raw_output = result.stdout or ""
    if looks_like_no_match(raw_output):
        return None

    return WingetMetadata(
        publisher=_parse_field(raw_output, "Publisher:"),
        description=_parse_field(raw_output, "Description:"),
        tags=_parse_tags(raw_output),
        moniker=_parse_field(raw_output, "Moniker:"),
    )


# Built with assistance from Claude Code by Anthropic.
