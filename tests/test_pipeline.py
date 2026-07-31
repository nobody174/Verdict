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
"""

from __future__ import annotations

from unittest.mock import patch

from verdict.models import InstalledApp, LatestVersionInfo
from verdict.pipeline import run_full_scan
from verdict.project_scanner.config import ProjectScannerConfig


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
    there's no identity to query with."""
    apps = [_app("No Winget Match", "1.0", None)]
    fake_source = _FakeVersionSource({})

    with patch("verdict.pipeline.scan_system", return_value=apps), \
         patch("verdict.pipeline.scan_projects", return_value=[]), \
         patch.object(fake_source, "latest_versions_for", wraps=fake_source.latest_versions_for) as spy:
        run_full_scan(version_source=fake_source)

    spy.assert_called_once_with([])


# Built with assistance from Claude Code by Anthropic.
