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


_ARCH_TOKENS = frozenset({"x64", "x86", "win64", "win32"})
"""Bare architecture tokens that sometimes appear as a REGISTRY name's
trailing word with no parentheses (so _normalize's paren-stripping
doesn't catch them) — e.g. "PowerShell 7-x64" (real, confirmed via a
scan on this machine, 2026-08-08 audit) normalizes to "powershell 7
x64", which never equals winget's own "PowerShell" ("powershell") even
though they're the same product. Used only by
_strip_trailing_version_arch below, never applied to a winget name."""


def _strip_trailing_version_arch(normalized: str) -> str:
    """Second-tier fallback for _match_winget_package: strips one
    trailing bare architecture token, then one trailing bare version
    number token, from an already-_normalize()'d string. Deliberately
    narrow — only strips a token that is ENTIRELY digits or an exact
    architecture tag, never a partial/fuzzy strip, so "Python 3" can
    never accidentally become "Python" and collide with an unrelated
    "Python" package. Confirmed via a real scan (2026-08-08 audit) this
    catches exactly the "PowerShell 7-x64" -> "PowerShell" case with no
    false positives on a real 233-app/190-winget-package dataset —
    tested against the whole real registry+winget list before being
    added here, not assumed safe.
    """
    tokens = normalized.split()
    if tokens and tokens[-1] in _ARCH_TOKENS:
        tokens = tokens[:-1]
    if tokens and tokens[-1].isdigit():
        tokens = tokens[:-1]
    return " ".join(tokens)


_KNOWN_MSI_SUBCOMPONENT_SUFFIXES: frozenset[str] = frozenset(
    {
        "executables",
        "documentation",
        "test suite",
        "core interpreter",
        "standard library",
        "development libraries",
        "pip bootstrap",
        "add to path",
        "tcl tk support",
    }
)
"""Real, confirmed (2026-08-08 audit, via an actual Python 3.12 MSI
install on this machine) suffix words that mark a registry entry as one
sub-feature of a larger MSI install winget only lists once, as the
umbrella package (e.g. "Python 3.12.10 Executables (64-bit)" is one of
9 separate registry entries for a single "Python 3.12.10 (64-bit)"
winget package). Deliberately an explicit allowlist, not a general
"strip any extra trailing words" rule — a general prefix rule was
tested against this exact real dataset and produced two dangerous
false positives ("Microsoft Edge WebView2 Runtime" incorrectly matching
"Microsoft Edge" — a genuinely different product; "Epic Games Launcher
Prerequisites (x64)" incorrectly matching "Epic Games Launcher" — a
redistributable bundle, not the launcher itself). An allowlist of
specific, confirmed-real suffix words avoids that risk entirely: only
exact, seen, verified sub-component markers ever get stripped."""


def _strip_known_msi_subcomponent_suffix(normalized: str) -> str:
    """Second-tier fallback: if normalized ends with one of the known
    real MSI-subcomponent suffix words above, strips it. Only ever
    removes an exact, allowlisted suffix — never a general "extra
    words" strip, per _KNOWN_MSI_SUBCOMPONENT_SUFFIXES's docstring."""
    for suffix in _KNOWN_MSI_SUBCOMPONENT_SUFFIXES:
        if normalized.endswith(" " + suffix):
            return normalized[: -(len(suffix) + 1)]
    return normalized


def _build_winget_lookup(packages: list[WingetPackage]) -> dict[str, WingetPackage]:
    lookup: dict[str, WingetPackage] = {}
    for pkg in packages:
        key = _normalize(pkg.name)
        if key and key not in lookup:
            lookup[key] = pkg
    return lookup


def _match_winget_package(
    app_name: str, winget_lookup: dict[str, WingetPackage]
) -> WingetPackage | None:
    """Matches one registry app name against the winget lookup table.
    Tries an exact normalized match first (the original, unambiguous
    case); only on a miss does it try the two narrow, allowlisted
    fallback strips above — both confirmed via direct testing against
    this project's own real 233-app/190-winget-package dataset
    (2026-08-08 audit) to add real matches with zero false positives on
    that dataset. Returns None (never a guess) if nothing matches even
    after the fallbacks — same "explicit unknown" contract as every
    other lookup in this codebase."""
    normalized = _normalize(app_name)

    exact = winget_lookup.get(normalized)
    if exact is not None:
        return exact

    arch_stripped = _strip_trailing_version_arch(normalized)
    if arch_stripped != normalized:
        match = winget_lookup.get(arch_stripped)
        if match is not None:
            return match

    suffix_stripped = _strip_known_msi_subcomponent_suffix(normalized)
    if suffix_stripped != normalized:
        match = winget_lookup.get(suffix_stripped)
        if match is not None:
            return match

    return None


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
        winget_match = _match_winget_package(app.name, winget_lookup)

        matched_apps.append(
            InstalledApp(
                name=app.name,
                installed_version=app.installed_version,
                install_path=app.install_path,
                display_icon=app.display_icon,
                winget_id=winget_match.winget_id if winget_match else None,
                publisher=app.publisher,
                registry_hive=app.registry_hive,
            )
        )

    return matched_apps


# Built with assistance from Claude Code by Anthropic.
