#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""System Scanner — ARCHITECTURE.md 3.1.

Combines the Registry Scanner (source of truth for "what's installed") with
the winget Scanner (source of a trustworthy package id, where one exists)
into the InstalledApp list that the rest of the pipeline consumes.

This module deliberately does not query "latest version" — see
verdict/sources/ (not yet built) for the Version Source Adapter. Mixing
"what's installed" with "what's the latest" inside the scanner would
violate the Comparison Engine's pure-logic boundary in ARCHITECTURE.md 3.4.
"""

from __future__ import annotations

import re

from verdict.models import InstalledApp
from verdict.scanner.registry_scanner import scan_registry
from verdict.scanner.winget_scanner import WingetPackage, scan_winget


def _normalize(name: str) -> str:
    """Loose normalization for name-matching registry entries to winget
    packages. Registry DisplayNames and winget Names frequently differ in
    punctuation, bitness suffixes, and version numbers embedded in the
    name (e.g. "7-Zip 25.01 (x64 edition)" vs winget's "7-Zip").
    """
    lowered = name.lower()
    # Strip anything in parentheses (arch/edition suffixes).
    lowered = re.sub(r"\([^)]*\)", "", lowered)
    # Strip trailing version-looking tokens and non-alphanumerics.
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return lowered.strip()


def _build_winget_lookup(packages: list[WingetPackage]) -> dict[str, WingetPackage]:
    lookup: dict[str, WingetPackage] = {}
    for pkg in packages:
        key = _normalize(pkg.name)
        if key and key not in lookup:
            lookup[key] = pkg
    return lookup


def scan_system() -> list[InstalledApp]:
    """Runs the full System Scan: registry enumeration + winget cross-reference.

    Matching is name-based and best-effort. An app with no winget match
    still appears in the result with winget_id=None — per the Trust Model,
    this must surface later as an explicit 'no version source available'
    state, not be silently dropped (ARCHITECTURE.md 4).
    """
    registry_apps = scan_registry()
    winget_packages = scan_winget()
    winget_lookup = _build_winget_lookup(winget_packages)

    matched_apps: list[InstalledApp] = []
    for app in registry_apps:
        normalized = _normalize(app.name)
        winget_match = winget_lookup.get(normalized)

        matched_apps.append(
            InstalledApp(
                name=app.name,
                installed_version=app.installed_version,
                install_path=app.install_path,
                winget_id=winget_match.winget_id if winget_match else None,
                publisher=app.publisher,
                registry_hive=app.registry_hive,
            )
        )

    return matched_apps


# Built with assistance from Claude Code by Anthropic.
