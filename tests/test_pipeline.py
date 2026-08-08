#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for the pipeline orchestration layer.

Mocks the I/O-performing components (scan_system, scan_projects) and
injects a fake VersionSource so this test never touches the real
registry or shells out to winget — it only verifies the wiring between
components is correct, which is this module's entire job (it has no
logic of its own to test beyond "does it call the right things with the
right data and pass results through correctly").

run_full_scan also now calls verdict.descriptions.library.get_description
per app (UX_SPEC.md 4.1's online-lookup tier) — every test below patches
that too, for the same "never touches the real registry or shells out to
winget" reason. A dedicated fixture (autouse for this module) stubs it to
an instant unavailable result unless a test overrides it, keeping every
other test's focus on what it was already testing rather than needing to
know about descriptions at all.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from verdict.models import DescriptionResult, DriverVersionLookup, InstalledApp, InstalledDriver, LatestVersionInfo
from verdict.pipeline import run_driver_scan, run_full_scan, run_single_app_scan
from verdict.project_scanner.config import ProjectScannerConfig

_NO_DESCRIPTION = DescriptionResult(text=None, source="unavailable")


@pytest.fixture(autouse=True)
def _stub_description_lookup():
    """Prevents every test in this module from shelling out to winget or
    touching %APPDATA%\\Verdict\\enrichment_cache.json for the
    description-lookup stage — see module docstring."""
    with patch("verdict.pipeline.get_description", return_value=_NO_DESCRIPTION), \
         patch("verdict.pipeline.EnrichmentCache.load"), \
         patch("verdict.pipeline.EnrichmentCache.save"):
        yield


class _FakeVersionSource:
    """A VersionSource stand-in that returns canned results without any
    subprocess call — proves run_full_scan() honors the swappable-source
    contract from ARCHITECTURE.md 3.3 rather than hardcoding winget."""

    def __init__(self, results: dict[str, LatestVersionInfo]) -> None:
        self._results = results

    def latest_version_for(self, winget_id: str) -> LatestVersionInfo:
        return self._results.get(
            winget_id,
            LatestVersionInfo(winget_id=winget_id, latest_version=None, available=False, source="fake"),
        )

    def latest_versions_for(self, winget_ids: list[str]) -> dict[str, LatestVersionInfo]:
        return {wid: self.latest_version_for(wid) for wid in winget_ids}


def _app(name: str, installed_version: str, winget_id: str | None) -> InstalledApp:
    return InstalledApp(
        name=name,
        installed_version=installed_version,
        install_path=None,
        display_icon=None,
        winget_id=winget_id,
        publisher=None,
        registry_hive="HKLM64",
    )


def test_run_full_scan_end_to_end_with_fakes() -> None:
    apps = [
        _app("CCleaner 7", "7.9.0", "Piriform.CCleaner"),
        _app("Obscure Tool", "1.0", None),
    ]
    fake_source = _FakeVersionSource(
        {
            "Piriform.CCleaner": LatestVersionInfo(
                winget_id="Piriform.CCleaner", latest_version="7.10.0", available=True, source="fake"
            )
        }
    )

    with patch("verdict.pipeline.scan_system", return_value=apps), \
         patch("verdict.pipeline.scan_projects", return_value=[]):
        verdicts = run_full_scan(version_source=fake_source)

    assert len(verdicts) == 2
    by_name = {v.app_name: v for v in verdicts}
    assert by_name["CCleaner 7"].label == "Safe to Update"
    assert by_name["Obscure Tool"].label == "Dismissed"
    assert "version source" in by_name["Obscure Tool"].reason.lower()


def test_run_single_app_scan_finds_and_verifies_the_matching_app() -> None:
    """Core behavior: re-verifies exactly one app by winget_id without
    touching any other installed app — built for act_view.py's
    post-update refresh (2026-08-08 user feedback: a full re-scan was
    too slow/disruptive just to confirm one update)."""
    apps = [
        _app("CCleaner 7", "7.10.0", "Piriform.CCleaner"),  # now updated
        _app("Some Other App", "1.0", "Other.App"),
    ]
    fake_source = _FakeVersionSource(
        {
            "Piriform.CCleaner": LatestVersionInfo(
                winget_id="Piriform.CCleaner", latest_version="7.10.0", available=True, source="fake"
            )
        }
    )

    with patch("verdict.pipeline.scan_system", return_value=apps), patch(
        "verdict.pipeline.scan_projects", return_value=[]
    ):
        verdict = run_single_app_scan("Piriform.CCleaner", version_source=fake_source)

    assert verdict is not None
    assert verdict.app_name == "CCleaner 7"
    assert verdict.label == "Dismissed"  # installed == latest now


def test_run_single_app_scan_returns_none_when_app_not_found() -> None:
    """Real edge case worth surfacing explicitly rather than crashing:
    the app could have been fully uninstalled as part of the update."""
    with patch("verdict.pipeline.scan_system", return_value=[]), patch(
        "verdict.pipeline.scan_projects", return_value=[]
    ):
        verdict = run_single_app_scan("Nonexistent.App")

    assert verdict is None


def test_run_single_app_scan_only_queries_the_one_winget_id() -> None:
    """Confirms this never scales with the number of installed apps —
    the whole point of this function vs. run_full_scan."""
    apps = [
        _app("Target App", "1.0", "Target.App"),
        _app("Other App 1", "1.0", "Other.App1"),
        _app("Other App 2", "1.0", "Other.App2"),
    ]

    class _CountingVersionSource:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def latest_version_for(self, winget_id: str) -> LatestVersionInfo:
            self.calls.append(winget_id)
            return LatestVersionInfo(winget_id=winget_id, latest_version=None, available=False, source="fake")

    counting_source = _CountingVersionSource()

    with patch("verdict.pipeline.scan_system", return_value=apps), patch(
        "verdict.pipeline.scan_projects", return_value=[]
    ):
        run_single_app_scan("Target.App", version_source=counting_source)

    assert counting_source.calls == ["Target.App"]


def test_run_full_scan_defaults_to_empty_project_config_not_none() -> None:
    """No config passed must not mean 'scan everything' — verifies the
    default is an empty explicit folder list, per the Security-mandated
    no-auto-discovery constraint."""
    with patch("verdict.pipeline.scan_system", return_value=[]) as mock_scan_system, \
         patch("verdict.pipeline.scan_projects", return_value=[]) as mock_scan_projects:
        run_full_scan(version_source=_FakeVersionSource({}))

    mock_scan_system.assert_called_once()
    called_config = mock_scan_projects.call_args[0][0]
    assert isinstance(called_config, ProjectScannerConfig)
    assert called_config.folders == ()


def test_run_full_scan_with_no_installed_apps_returns_empty() -> None:
    with patch("verdict.pipeline.scan_system", return_value=[]), \
         patch("verdict.pipeline.scan_projects", return_value=[]):
        verdicts = run_full_scan(version_source=_FakeVersionSource({}))
    assert verdicts == []


def test_run_full_scan_only_queries_version_source_for_apps_with_winget_id() -> None:
    """Apps with no winget_id must not generate a lookup call/entry —
    there's no identity to query with.

    Spies on latest_version_for (singular), not latest_versions_for
    (plural/batch) — pipeline.py calls the per-id method in a loop so it
    can report progress between each lookup (see progress/reporter.py),
    rather than the single batch call it used before that change."""
    apps = [_app("No Winget Match", "1.0", None)]
    fake_source = _FakeVersionSource({})

    with patch("verdict.pipeline.scan_system", return_value=apps), \
         patch("verdict.pipeline.scan_projects", return_value=[]), \
         patch.object(fake_source, "latest_version_for", wraps=fake_source.latest_version_for) as spy:
        run_full_scan(version_source=fake_source)

    spy.assert_not_called()


# ---------------------------------------------------------------------
# run_driver_scan (Phase 2)
# ---------------------------------------------------------------------


class _FakeDriverVersionSource:
    """Same swappable-adapter pattern as _FakeVersionSource above, for
    the driver domain — proves run_driver_scan() honors the
    DriverVersionSource protocol rather than hardcoding
    NoOpDriverVersionSource."""

    def __init__(self, results: dict[str, DriverVersionLookup]) -> None:
        self._results = results

    def latest_version_for(self, driver: InstalledDriver) -> DriverVersionLookup:
        return self._results.get(
            driver.device_id,
            DriverVersionLookup(device_id=driver.device_id, latest_version=None, available=False, source="fake"),
        )


def _driver(device_name: str, driver_version: str | None, device_id: str) -> InstalledDriver:
    return InstalledDriver(
        device_name=device_name,
        driver_version=driver_version,
        manufacturer="Vendor",
        device_id=device_id,
        driver_date=None,
        is_signed=True,
        vendor_hint="unknown",
    )


def test_run_driver_scan_end_to_end_with_fake_source() -> None:
    drivers = [
        _driver("GPU", "1.0.0", "DEV_A"),
        _driver("NIC", "2.0.0", "DEV_B"),
    ]
    fake_source = _FakeDriverVersionSource(
        {"DEV_A": DriverVersionLookup(device_id="DEV_A", latest_version="1.0.0", available=True, source="fake")}
    )

    with patch("verdict.pipeline.scan_drivers", return_value=drivers):
        verdicts = run_driver_scan(driver_version_source=fake_source)

    assert len(verdicts) == 2
    by_name = {v.device_name: v for v in verdicts}
    assert by_name["GPU"].label == "Dismissed"  # already up to date
    assert by_name["NIC"].label == "Dismissed"  # no lookup entry -> unavailable
    assert "version source" in by_name["NIC"].reason.lower()


def test_run_driver_scan_defaults_to_noop_source_when_none_given() -> None:
    """No source passed must still produce a real, honest result via
    NoOpDriverVersionSource — not crash, not fabricate data."""
    drivers = [_driver("GPU", "1.0.0", "DEV_A")]
    with patch("verdict.pipeline.scan_drivers", return_value=drivers):
        verdicts = run_driver_scan()

    assert len(verdicts) == 1
    assert verdicts[0].label == "Dismissed"
    assert verdicts[0].comparison.version_source_available is False


def test_run_driver_scan_with_no_drivers_returns_empty() -> None:
    with patch("verdict.pipeline.scan_drivers", return_value=[]):
        verdicts = run_driver_scan(driver_version_source=_FakeDriverVersionSource({}))
    assert verdicts == []


# Built with assistance from Claude Code by Anthropic.
