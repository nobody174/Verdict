#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""winget-backed Version Source Adapter — ARCHITECTURE.md 3.3.

Answers "what is the latest available version of this package id" by
shelling out to `winget show --id <id>`. This is a read-only query — it
never installs or modifies anything, and is safe to call from Phase 1.

Deliberately separate from verdict/scanner/winget_scanner.py, which only
answers "what's installed" (per that module's own docstring). Mixing the
two would blur the Comparison Engine's pure-logic boundary.

Implements the VersionSource protocol (verdict/sources/version_source.py)
so the Comparison Engine can consume this uniformly with any future
vendor-specific source.
"""

from __future__ import annotations

import subprocess

from verdict.models import LatestVersionInfo

_SOURCE_NAME = "winget"
_NOT_FOUND_MARKERS = (
    "No package found",
    "No installed package found",
)


def _run_winget_show(winget_id: str) -> subprocess.CompletedProcess[str]:
    # winget's output (package descriptions, release notes) is frequently
    # not representable in the Windows console's default codepage
    # (cp1252) — real-world bug found via adversarial live testing on
    # this machine's actual installed-app list: subprocess.run(text=True)
    # uses locale.getpreferredencoding() by default, which crashed with
    # UnicodeDecodeError on a package whose release notes contained a
    # character outside cp1252. Forcing UTF-8 with errors="replace"
    # guarantees this call never raises on decode and never silently
    # returns None for stdout — a substituted replacement character in
    # release-notes prose is harmless since we only ever look for the
    # literal ASCII "Version:" field prefix.
    return subprocess.run(
        [
            "winget", "show",
            "--id", winget_id,
            "--exact",
            "--disable-interactivity",
            "--accept-source-agreements",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )


def _parse_show_output(raw_output: str) -> str | None:
    """Extracts the `Version:` field from `winget show` output.

    Only the first line starting with the literal prefix "Version:" (no
    leading whitespace) is matched — real top-level field lines in
    winget's output are never indented, so this avoids ever picking up
    something that merely mentions "Version:" inside an indented
    Release Notes block.
    """
    for line in raw_output.splitlines():
        if line.startswith("Version:"):
            value = line[len("Version:"):].strip()
            return value or None
    return None


def _looks_like_no_match(raw_output: str) -> bool:
    return any(marker in raw_output for marker in _NOT_FOUND_MARKERS)


class WingetVersionSource:
    """VersionSource implementation backed by `winget show`.

    Every method fails closed to ``available=False`` rather than raising
    or guessing — per the Trust Model (ARCHITECTURE.md 4), an absent or
    unreachable version source must be an explicit state, never silently
    treated as "up to date" or dropped from the result.
    """

    def latest_version_for(self, winget_id: str) -> LatestVersionInfo:
        if not winget_id or not winget_id.strip() or winget_id.startswith("ARP\\"):
            # Blank ids and winget's synthetic "ARP\..." registry-only ids
            # (see winget_scanner.py) are never valid `winget show` input —
            # fail closed rather than shelling out with garbage.
            return LatestVersionInfo(
                winget_id=winget_id, latest_version=None, available=False, source=_SOURCE_NAME
            )

        try:
            result = _run_winget_show(winget_id)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return LatestVersionInfo(
                winget_id=winget_id, latest_version=None, available=False, source=_SOURCE_NAME
            )

        raw_output = result.stdout or ""
        if _looks_like_no_match(raw_output):
            return LatestVersionInfo(
                winget_id=winget_id, latest_version=None, available=False, source=_SOURCE_NAME
            )

        version = _parse_show_output(raw_output)
        return LatestVersionInfo(
            winget_id=winget_id,
            latest_version=version,
            available=version is not None,
            source=_SOURCE_NAME,
        )

    def latest_versions_for(self, winget_ids: list[str]) -> dict[str, LatestVersionInfo]:
        """Queries each id individually — `winget show` has no documented
        bulk mode. Duplicate ids are only looked up once, since multiple
        registry entries can map to the same winget id (observed with
        multi-arch installs)."""
        results: dict[str, LatestVersionInfo] = {}
        for winget_id in winget_ids:
            if winget_id in results:
                continue
            results[winget_id] = self.latest_version_for(winget_id)
        return results


# Built with assistance from Claude Code by Anthropic.
