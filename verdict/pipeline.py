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

import dataclasses

from verdict.comparison.driver_engine import compare_drivers
from verdict.comparison.engine import compare
from verdict.descriptions.library import get_description
from verdict.drivers.driver_scanner import scan_drivers
from verdict.drivers.vendor_sources import DriverVersionSource, NoOpDriverVersionSource
from verdict.enrichment.cache import EnrichmentCache
from verdict.models import DriverVerdict, DriverVersionLookup, LatestVersionInfo, Verdict
from verdict.progress.reporter import DRIVER_STAGE_WEIGHTS, SOFTWARE_STAGE_WEIGHTS, ProgressReporter, null_reporter
from verdict.project_scanner.config import ProjectScannerConfig
from verdict.project_scanner.scanner import scan_projects
from verdict.scanner.system_scanner import scan_system
from verdict.sources.version_source import VersionSource
from verdict.sources.winget_source import WingetVersionSource
from verdict.verdict_logic import evaluate_all, evaluate_all_drivers


def run_full_scan(
    project_scanner_config: ProjectScannerConfig | None = None,
    version_source: VersionSource | None = None,
    progress: ProgressReporter | None = None,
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

    ``progress`` defaults to a no-op reporter (see progress/reporter.py)
    so every existing call site (including every test) keeps working
    unchanged. The UI layer supplies a real one wired to on_log/
    on_progress callbacks that update a terminal view and progress bar
    live, per direct user request to see per-item scan detail instead of
    a blank wait.
    """
    config = project_scanner_config or ProjectScannerConfig(folders=())
    source = version_source or WingetVersionSource()
    reporter = progress or null_reporter(SOFTWARE_STAGE_WEIGHTS)

    reporter.start_stage("Scanning installed software")
    installed_apps = scan_system()
    reporter.log(f"Found {len(installed_apps)} installed applications.")

    reporter.start_stage("Scanning project folders for version pins")
    project_pins = scan_projects(config)
    reporter.log(f"Found {len(project_pins)} version pin(s) across configured project folders.")

    winget_ids = [app.winget_id for app in installed_apps if app.winget_id]
    reporter.start_stage("Checking for available updates", total_items=len(winget_ids))
    version_lookups: dict[str, LatestVersionInfo] = {}
    for winget_id in winget_ids:
        if winget_id not in version_lookups:
            version_lookups[winget_id] = source.latest_version_for(winget_id)
        reporter.item(f"Checked {winget_id}")

    reporter.start_stage("Comparing versions", total_items=len(installed_apps))
    comparison_records = compare(installed_apps, project_pins, version_lookups)
    for record in comparison_records:
        reporter.item(f"Compared {record.name}")

    reporter.start_stage("Evaluating verdicts", total_items=len(comparison_records))
    verdicts = evaluate_all(comparison_records)
    for verdict in verdicts:
        reporter.item(f"{verdict.app_name}: {verdict.label}")

    reporter.start_stage("Looking up descriptions", total_items=len(verdicts))
    cache = EnrichmentCache.load()
    verdicts = [
        dataclasses.replace(
            verdict,
            description=get_description(
                app_name=verdict.app_name,
                winget_id=verdict.comparison.winget_id,
                cache=cache,
            ),
        )
        for verdict in verdicts
    ]
    cache.save()
    for verdict in verdicts:
        reporter.item(f"{verdict.app_name}: {verdict.description.source}")

    reporter.done()
    return verdicts


def run_single_app_scan(
    winget_id: str,
    project_scanner_config: ProjectScannerConfig | None = None,
    version_source: VersionSource | None = None,
) -> Verdict | None:
    """Re-verifies exactly one app's state, by winget_id, without
    re-running the full 200+-app pipeline. Built specifically for
    verdict/ui/act_view.py's post-update refresh (2026-08-08) — direct
    user feedback confirmed a full re-scan after confirming one real
    update was too slow/disruptive just to check on that single app.

    Still genuinely re-verifies rather than assuming the update
    succeeded (Trust Model: never trust a reported success blindly) —
    just scoped to the one app whose winget_id the caller already
    knows, instead of every installed app.

    scan_system() itself is fast (~2s on a real 233-app machine,
    confirmed via direct timing) — it's the per-app winget lookup loop
    in run_full_scan that dominates a full scan's runtime (dozens of
    individual `winget show` subprocess calls), and this function only
    performs exactly one such call.

    Returns None if no installed app with this winget_id is found
    (e.g. the app was fully uninstalled as part of the "update," an
    edge case worth surfacing explicitly rather than crashing) — the
    caller is expected to treat this as "nothing to show," not an
    error.
    """
    config = project_scanner_config or ProjectScannerConfig(folders=())
    source = version_source or WingetVersionSource()

    installed_apps = scan_system()
    matching_apps = [app for app in installed_apps if app.winget_id == winget_id]
    if not matching_apps:
        return None

    project_pins = scan_projects(config)
    version_lookups = {winget_id: source.latest_version_for(winget_id)}

    comparison_records = compare(matching_apps, project_pins, version_lookups)
    verdicts = evaluate_all(comparison_records)
    if not verdicts:
        return None

    cache = EnrichmentCache.load()
    verdict = dataclasses.replace(
        verdicts[0],
        description=get_description(
            app_name=verdicts[0].app_name,
            winget_id=winget_id,
            cache=cache,
        ),
    )
    cache.save()
    return verdict


def run_driver_scan(
    driver_version_source: DriverVersionSource | None = None,
    progress: ProgressReporter | None = None,
) -> list[DriverVerdict]:
    """Runs the Phase 2 driver pipeline end to end and returns a
    DriverVerdict per installed driver.

    ``driver_version_source`` defaults to NoOpDriverVersionSource — the
    only DriverVersionSource that ships in this pass (see
    DRIVER_SOURCING.md: shipping a live vendor scraper needs Security
    review at design time, not built opportunistically). Every driver
    will therefore surface as Dismissed with an honest "no version
    source available" reason today; a real per-vendor source is a
    drop-in replacement of this one argument later, no other code needs
    to change — same swappable-adapter shape as run_full_scan's
    VersionSource.

    ``progress`` — see run_full_scan's docstring; same default-to-no-op
    pattern.
    """
    source = driver_version_source or NoOpDriverVersionSource()
    reporter = progress or null_reporter(DRIVER_STAGE_WEIGHTS)

    reporter.start_stage("Scanning installed drivers")
    installed_drivers = scan_drivers()
    reporter.log(f"Found {len(installed_drivers)} installed drivers.")

    reporter.start_stage("Checking for available driver updates", total_items=len(installed_drivers))
    version_lookups: dict[str, DriverVersionLookup] = {}
    for driver in installed_drivers:
        version_lookups[driver.device_id] = source.latest_version_for(driver)
        reporter.item(f"Checked {driver.device_name}")

    reporter.start_stage("Comparing driver versions", total_items=len(installed_drivers))
    comparison_records = compare_drivers(installed_drivers, version_lookups)
    for record in comparison_records:
        reporter.item(f"Compared {record.device_name}")

    reporter.start_stage("Evaluating driver verdicts", total_items=len(comparison_records))
    verdicts = evaluate_all_drivers(comparison_records)
    for verdict in verdicts:
        reporter.item(f"{verdict.device_name}: {verdict.label}")

    reporter.done()
    return verdicts


# Built with assistance from Claude Code by Anthropic.
