#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InstalledApp:
    """One application detected on the system by the System Scanner.

    Per ARCHITECTURE.md 3.1 — sourced from the Windows registry Uninstall
    keys, optionally cross-referenced with a matching winget package id.
    """

    name: str
    installed_version: str | None
    install_path: str | None
    winget_id: str | None
    publisher: str | None
    registry_hive: str
    """Which registry view this entry came from, e.g. 'HKLM64' or 'HKLM32'.
    Kept for debugging duplicate/conflicting entries across views."""


@dataclass(frozen=True, slots=True)
class LatestVersionInfo:
    """Result of a Version Source Adapter lookup for one winget package id.

    Per the Trust Model (ARCHITECTURE.md 4), "unknown" must be an explicit,
    visible state — never a silent guess. ``available`` distinguishes
    "we checked and there's nothing newer" (available=True, latest_version
    == installed) from "we could not determine this" (available=False).
    When available is False, latest_version is always None and callers
    must not present any confidence about update status.
    """

    winget_id: str
    latest_version: str | None
    available: bool
    """False means the lookup failed or returned no usable data — e.g.
    winget errored, timed out, the id wasn't found, or output couldn't be
    parsed. Never treat available=False the same as 'up to date'."""
    source: str
    """Which adapter produced this, e.g. 'winget'. Lets the UI/Comparison
    Engine attribute the data and lets future multi-source blending trace
    provenance."""


@dataclass(frozen=True, slots=True)
class DependencyPin:
    """One version constraint discovered by the Project Scanner —
    ARCHITECTURE.md 3.2.

    Represents "Project X pins dependency Y to constraint Z", sourced from
    a specific manifest file in a folder the user explicitly configured.
    Never produced via auto-discovery — see TEAM.md's Security-mandated
    constraint on the Project Scanner.
    """

    dependency_name: str
    constraint: str
    """Raw constraint string as found in the manifest, e.g. '>=3.10,<3.13'
    or '^18.2.0'. Intentionally not parsed into a structured version range
    for Phase 1 — the Comparison Engine only needs to know a pin exists and
    display it verbatim; that's more trustworthy than silently reinterpreting
    ecosystem-specific range syntax."""
    manifest_path: str
    """Absolute path to the manifest file this pin was read from."""
    manifest_kind: str
    """e.g. 'requirements.txt', 'pyproject.toml', 'package.json',
    '.csproj', 'Gemfile', 'Pipfile'."""


# Built with assistance from Claude Code by Anthropic.
