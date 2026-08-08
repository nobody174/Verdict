#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Queries winget for its view of installed packages.

Per ARCHITECTURE.md, winget is used as a subprocess (not the native COM
API) for Phase 1 simplicity. winget's package IDs are more reliable for
identity-matching than raw registry DisplayName strings, so this module's
job is to give the Registry Scanner's output a winget_id where one exists.

This module does not query "latest available version" — that is the
Version Source Adapter's job (verdict/sources/winget_source.py, not yet
built). This module only answers "what does winget think is installed."
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass

_NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
"""Suppresses the console window Windows otherwise briefly flashes for
this child process launch — same fix and reasoning as
verdict/sources/winget_cli.py's identically-named constant (confirmed
real via manual QA of the first packaged --noconsole build,
2026-08-08); see that module for the full explanation."""


@dataclass(frozen=True, slots=True)
class WingetPackage:
    """One package as reported by `winget list`."""

    name: str
    winget_id: str
    installed_version: str | None


def _run_winget_list() -> str:
    # --disable-interactivity avoids any prompt hangs in an automated context.
    # -o json is not supported by winget list directly, so we parse the
    # human-readable table output instead (see _parse_table below).
    #
    # encoding="utf-8", errors="replace": found via adversarial live
    # testing (see winget_source.py's matching fix) that some installed
    # package names/metadata aren't representable in the Windows
    # console's default codepage (cp1252) — without forcing UTF-8 decode
    # with a replacement fallback, subprocess.run(text=True) can raise
    # UnicodeDecodeError and crash the entire System Scan over a single
    # unrelated package's metadata.
    result = subprocess.run(
        ["winget", "list", "--disable-interactivity", "--accept-source-agreements"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
        creationflags=_NO_WINDOW_FLAGS,
    )
    return result.stdout or ""


def _parse_table(raw_output: str) -> list[WingetPackage]:
    """Parses winget's fixed-width table output.

    winget list has no native JSON output mode as of this writing, so we
    rely on column-position parsing anchored to the header row. This is the
    fragility ARCHITECTURE.md flags under "Open Questions" — revisit if
    winget's output format changes across versions.
    """
    lines = raw_output.splitlines()

    header_index = None
    for i, line in enumerate(lines):
        if line.strip().startswith("Name") and "Id" in line:
            header_index = i
            break

    if header_index is None:
        return []

    header_line = lines[header_index]
    name_col = header_line.index("Name")
    id_col = header_line.index("Id")
    version_col = header_line.index("Version")
    # "Available" or "Source" columns may or may not be present; we only
    # need up to Version for identity + installed-version matching.
    next_col_candidates = [
        header_line.index(col)
        for col in ("Available", "Source")
        if col in header_line[version_col:]
    ]
    version_end = min(next_col_candidates) if next_col_candidates else None

    packages: list[WingetPackage] = []
    # Skip header and the separator line ("----...") beneath it.
    for line in lines[header_index + 2:]:
        if not line.strip():
            continue

        name = line[name_col:id_col].strip()
        winget_id = line[id_col:version_col].strip()
        version_field = line[version_col:version_end].strip() if version_end else line[version_col:].strip()

        if not name or not winget_id:
            continue

        # winget list emits synthetic ids like "ARP\Machine\X64\<hash>" for
        # entries it only sees via the registry (ARP = Add/Remove Programs)
        # and has no actual winget source/manifest for. These are not real
        # package identities and must never be treated as a winget match —
        # doing so previously matched Windows Driver Package entries as if
        # they were tracked software, a false-confidence bug caught during
        # manual QA testing.
        if winget_id.startswith("ARP\\"):
            continue

        packages.append(
            WingetPackage(
                name=name,
                winget_id=winget_id,
                installed_version=version_field or None,
            )
        )

    return packages


def scan_winget() -> list[WingetPackage]:
    """Returns winget's list of installed packages, or an empty list if
    winget is unavailable/errors out. Callers must treat an empty result
    as 'no winget data' — not as 'zero apps have winget IDs' — per the
    Trust Model's no-silent-confidence rule (ARCHITECTURE.md 4).
    """
    try:
        raw_output = _run_winget_list()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []

    return _parse_table(raw_output)


# Built with assistance from Claude Code by Anthropic.
