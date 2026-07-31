#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Pipeline orchestration — wires the I/O-performing components
(System Scanner, Project Scanner, Version Source Adapter) into the pure
logic components (Comparison Engine, Verdict Logic) per the data flow in
ARCHITECTURE.md section 2.

This is deliberately the ONLY module that both performs I/O and calls
the pure-logic layer — every other module is either pure I/O (scanners,
sources) or pure logic (comparison, verdict_logic), never both. Keeping
that boundary in one place is what makes the pure-logic modules trivially
testable without mocking subprocess/filesystem calls.
"""

from __future__ import annotations

from verdict.comparison.engine import compare
from verdict.models import LatestVersionInfo, Verdict
from verdict.project_scanner.config import ProjectScannerConfig
from verdict.project_scanner.scanner import scan_projects
from verdict.scanner.system_scanner import scan_system
from verdict.sources.version_source import VersionSource
from verdict.sources.winget_source import WingetVersionSource
from verdict.verdict_logic import evaluate_all


def run_full_scan(
    project_scanner_config: ProjectScannerConfig | None = None,
    version_source: VersionSource | None = None,
) -> list[Verdict]:
    """Runs the entire Phase 1 pipeline end to end and returns a Verdict
    per installed app.

    ``project_scanner_config`` defaults to an empty config (no folders
    configured) rather than None-meaning-"scan everything" — there is no
    implicit "scan everything" mode anywhere in this codebase, per the
    Security-mandated explicit-folder-list constraint.

    ``version_source`` defaults to WingetVersionSource — the only Phase 1
    source — but is swappable per ARCHITECTURE.md 3.3's stated intent,
    and useful for tests that want to inject a fake source instead of
    shelling out to winget.
    """
    config = project_scanner_config or ProjectScannerConfig(folders=())
    source = version_source or WingetVersionSource()

    installed_apps = scan_system()
    project_pins = scan_projects(config)

    winget_ids = [app.winget_id for app in installed_apps if app.winget_id]
    version_lookups: dict[str, LatestVersionInfo] = source.latest_versions_for(winget_ids)

    comparison_records = compare(installed_apps, project_pins, version_lookups)
    return evaluate_all(comparison_records)


# Built with assistance from Claude Code by Anthropic.
