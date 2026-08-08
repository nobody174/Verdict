#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Comparison Engine — ARCHITECTURE.md 3.4.

Pure logic, no I/O. Takes the outputs of the System Scan, Project Scan,
and Version Source (already-fetched data, passed in as plain arguments)
and produces one ComparisonRecord per installed app.

This module must never call winget, touch the registry, or read a file —
if it needs to do any of those things, that's a sign the caller should be
doing it and passing the result in instead. Keeping this pure is what
lets QA (per TEAM.md) test it exhaustively without mocking subprocess
calls or the filesystem.
"""

from __future__ import annotations

import re

from verdict.comparison.version_math import compare_versions
from verdict.models import (
    BreakingChangeRisk,
    ComparisonRecord,
    DependencyPin,
    InstalledApp,
    LatestVersionInfo,
    PinMatch,
)


def _normalize_dependency_name(name: str) -> str:
    """Loose normalization for matching a DependencyPin's dependency_name
    against an InstalledApp's name. Mirrors the approach in
    verdict/scanner/system_scanner.py's _normalize, since both are
    solving the same "these two human-ish name strings probably refer to
    the same thing" problem. Kept as a separate copy rather than a shared
    import — the two modules' name spaces (installed-app display names vs.
    package/dependency identifiers) are different enough in practice that
    tuning one's normalization shouldn't silently change the other's
    behavior.
    """
    lowered = name.lower()
    lowered = re.sub(r"\([^)]*\)", "", lowered)
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return lowered.strip()


def _build_pin_index(pins: list[DependencyPin]) -> dict[str, list[DependencyPin]]:
    index: dict[str, list[DependencyPin]] = {}
    for pin in pins:
        key = _normalize_dependency_name(pin.dependency_name)
        if not key:
            continue
        index.setdefault(key, []).append(pin)
    return index


def _breaking_change_risk_for(update_delta: str, version_source_available: bool) -> BreakingChangeRisk:
    """Phase 1's conservative heuristic, per ARCHITECTURE.md 3.4/3.5: risk
    scales with the size of the version-number jump, and only applies at
    all when we actually have a real version source to base it on. No
    changelog analysis exists yet — enriching this beyond a delta-size
    heuristic is explicitly deferred to Phase 2+, not guessed at here.
    """
    if not version_source_available:
        return "unknown"
    if update_delta == "major":
        return "high"
    if update_delta == "minor":
        return "medium"
    if update_delta in ("patch", "none"):
        return "low"
    return "unknown"


def compare(
    installed_apps: list[InstalledApp],
    project_pins: list[DependencyPin],
    version_lookups: dict[str, LatestVersionInfo],
) -> list[ComparisonRecord]:
    """Produces one ComparisonRecord per installed app.

    ``version_lookups`` is keyed by winget_id — the caller (an
    orchestration layer, not this module) is responsible for having
    already queried the Version Source Adapter for every winget_id
    present in ``installed_apps``. An app whose winget_id has no entry
    in ``version_lookups`` at all is treated identically to an entry
    with ``available=False`` — both mean "no confirmed latest version,"
    per the Trust Model. This function never calls the Version Source
    itself; doing so would violate the pure-logic boundary.
    """
    pin_index = _build_pin_index(project_pins)
    records: list[ComparisonRecord] = []

    for app in installed_apps:
        normalized_name = _normalize_dependency_name(app.name)
        matching_pins = pin_index.get(normalized_name, [])

        pin_matches = tuple(
            PinMatch(
                constraint=pin.constraint,
                manifest_path=pin.manifest_path,
                manifest_kind=pin.manifest_kind,
            )
            for pin in matching_pins
        )
        distinct_constraints = {p.constraint for p in pin_matches}
        has_conflicting_pins = len(distinct_constraints) > 1

        version_info = version_lookups.get(app.winget_id) if app.winget_id else None
        version_source_available = bool(version_info and version_info.available)
        latest_version = version_info.latest_version if version_source_available else None

        update_delta = compare_versions(app.installed_version, latest_version)
        breaking_change_risk = _breaking_change_risk_for(update_delta, version_source_available)

        records.append(
            ComparisonRecord(
                name=app.name,
                installed_version=app.installed_version,
                install_path=app.install_path,
                display_icon=app.display_icon,
                winget_id=app.winget_id,
                latest_version=latest_version,
                version_source_available=version_source_available,
                is_pinned=bool(pin_matches),
                pin_matches=pin_matches,
                has_conflicting_pins=has_conflicting_pins,
                breaking_change_risk=breaking_change_risk,
                update_delta=update_delta,
            )
        )

    return records


# Built with assistance from Claude Code by Anthropic.
