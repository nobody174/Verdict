#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for report category grouping.

Key behaviors to lock in: fixed UX_SPEC.md 1 display order, empty
categories omitted (not shown as an empty section), and a verdict whose
app can't be matched back to a scanned InstalledApp falls back to
'Uncategorized' rather than being silently dropped from the report.
"""

from __future__ import annotations

from unittest.mock import patch

from verdict.models import (
    ComparisonRecord,
    DescriptionResult,
    DriverComparisonRecord,
    DriverVerdict,
    InstalledApp,
    Verdict,
)
from verdict.ui.category_grouping import group_driver_verdicts_by_category, group_verdicts_by_category


def _app(name: str, *, publisher: str | None = None, install_path: str | None = None) -> InstalledApp:
    return InstalledApp(
        name=name,
        installed_version="1.0",
        install_path=install_path,
        display_icon=None,
        winget_id=None,
        publisher=publisher,
        registry_hive="HKLM64",
    )


def _record(name: str) -> ComparisonRecord:
    return ComparisonRecord(
        name=name,
        installed_version="1.0",
        install_path=None,
        display_icon=None,
        winget_id=None,
        latest_version=None,
        version_source_available=False,
        is_pinned=False,
        pin_matches=(),
        has_conflicting_pins=False,
        breaking_change_risk="unknown",
        update_delta="unknown",
    )


def _verdict(name: str) -> Verdict:
    return Verdict(
        app_name=name,
        label="Dismissed",
        reason="test",
        description=DescriptionResult(text=None, source="unavailable"),
        comparison=_record(name),
    )


def _driver_record(device_name: str, manufacturer: str | None = None) -> DriverComparisonRecord:
    return DriverComparisonRecord(
        device_name=device_name,
        device_id="TEST\\0000",
        manufacturer=manufacturer,
        vendor_hint="unknown",
        installed_version="1.0",
        latest_version=None,
        version_source_available=False,
        is_signed=None,
        breaking_change_risk="unknown",
        update_delta="unknown",
    )


def _driver_verdict(device_name: str, manufacturer: str | None = None) -> DriverVerdict:
    return DriverVerdict(
        device_name=device_name,
        label="Dismissed",
        reason="test",
        comparison=_driver_record(device_name, manufacturer),
    )


class TestGroupVerdictsByCategory:
    def test_verdicts_grouped_by_matched_app_category(self) -> None:
        verdicts = [_verdict("CCleaner 7"), _verdict("PyCharm")]
        scanned_apps = [
            _app("CCleaner 7", publisher="Piriform Software Ltd"),
            _app("PyCharm", publisher="JetBrains s.r.o."),
        ]
        with patch("verdict.ui.category_grouping.scan_system", return_value=scanned_apps):
            grouped = group_verdicts_by_category(verdicts)

        assert [v.app_name for v in grouped["Utilities"]] == ["CCleaner 7"]
        assert [v.app_name for v in grouped["Development Tools"]] == ["PyCharm"]

    def test_empty_categories_are_omitted_not_shown_empty(self) -> None:
        verdicts = [_verdict("CCleaner 7")]
        scanned_apps = [_app("CCleaner 7", publisher="Piriform Software Ltd")]
        with patch("verdict.ui.category_grouping.scan_system", return_value=scanned_apps):
            grouped = group_verdicts_by_category(verdicts)

        assert "Games" not in grouped
        assert "Utilities" in grouped

    def test_unmatched_verdict_falls_back_to_uncategorized(self) -> None:
        """A verdict whose app_name has no matching scanned InstalledApp
        (scans could theoretically diverge between calls) must still
        appear in the report, not vanish silently."""
        verdicts = [_verdict("Ghost App")]
        with patch("verdict.ui.category_grouping.scan_system", return_value=[]):
            grouped = group_verdicts_by_category(verdicts)

        assert [v.app_name for v in grouped["Uncategorized"]] == ["Ghost App"]

    def test_matching_is_case_and_whitespace_insensitive(self) -> None:
        verdicts = [_verdict("  CCleaner 7  ")]
        scanned_apps = [_app("ccleaner 7", publisher="Piriform Software Ltd")]
        with patch("verdict.ui.category_grouping.scan_system", return_value=scanned_apps):
            grouped = group_verdicts_by_category(verdicts)

        assert "Utilities" in grouped

    def test_output_order_follows_fixed_category_order(self) -> None:
        """dict iteration order in Python 3.7+ is insertion order — this
        confirms categories that DO appear come out in UX_SPEC.md 1's
        fixed order, not scan/discovery order."""
        verdicts = [_verdict("LibreOffice"), _verdict("PyCharm")]
        scanned_apps = [
            _app("LibreOffice", publisher="The Document Foundation"),
            _app("PyCharm", publisher="JetBrains s.r.o."),
        ]
        with patch("verdict.ui.category_grouping.scan_system", return_value=scanned_apps):
            grouped = group_verdicts_by_category(verdicts)

        assert list(grouped.keys()) == ["Development Tools", "Productivity"]

    def test_system_components_sorts_before_productivity_and_after_utilities(self) -> None:
        """Locks in UX_SPEC.md 1's updated fixed order (System Components
        added 2026-08-07, between Utilities and Productivity)."""
        verdicts = [_verdict("LibreOffice"), _verdict("NVIDIA App"), _verdict("CCleaner 7")]
        scanned_apps = [
            _app("LibreOffice", publisher="The Document Foundation"),
            _app("NVIDIA App", publisher="NVIDIA Corporation"),
            _app("CCleaner 7", publisher="Piriform Software Ltd"),
        ]
        with patch("verdict.ui.category_grouping.scan_system", return_value=scanned_apps):
            grouped = group_verdicts_by_category(verdicts)

        assert list(grouped.keys()) == ["Utilities", "System Components", "Productivity"]


class TestGroupDriverVerdictsByCategory:
    def test_drivers_grouped_by_hardware_class(self) -> None:
        verdicts = [
            _driver_verdict("NVIDIA GeForce RTX 3060", "NVIDIA"),
            _driver_verdict("Realtek PCIe 2.5GbE Family Controller", "Realtek"),
        ]
        grouped = group_driver_verdicts_by_category(verdicts)

        assert [v.device_name for v in grouped["Display"]] == ["NVIDIA GeForce RTX 3060"]
        assert [v.device_name for v in grouped["Network"]] == ["Realtek PCIe 2.5GbE Family Controller"]

    def test_empty_categories_are_omitted(self) -> None:
        verdicts = [_driver_verdict("NVIDIA GeForce RTX 3060", "NVIDIA")]
        grouped = group_driver_verdicts_by_category(verdicts)

        assert "Audio" not in grouped
        assert "Display" in grouped

    def test_no_live_wmi_query_needed_for_driver_grouping(self) -> None:
        """Unlike software grouping, this must NOT call scan_drivers() —
        DriverComparisonRecord already carries everything
        categorize_driver needs, so no re-scan should occur."""
        with patch("verdict.drivers.driver_scanner.scan_drivers") as mock_scan:
            group_driver_verdicts_by_category([_driver_verdict("NVIDIA GeForce RTX 3060", "NVIDIA")])
            mock_scan.assert_not_called()

    def test_unrecognized_driver_lands_in_other(self) -> None:
        verdicts = [_driver_verdict("XVDD SCSI Miniport")]
        grouped = group_driver_verdicts_by_category(verdicts)

        assert [v.device_name for v in grouped["Other"]] == ["XVDD SCSI Miniport"]


# Built with assistance from Claude Code by Anthropic.
