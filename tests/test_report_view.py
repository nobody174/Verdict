#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for the Basic UI's read-only report view.

Per CLAUDE.md's hard rule and ARCHITECTURE.md section 5, Phase 1 has no
Act step — these tests exist primarily to lock in that the rendering
layer never grows an update-triggering control, in addition to normal
correctness checks (empty-state handling, labels reaching the rendered
tree). Flet Controls are plain Python objects here (no actual window/
browser is opened), so this is fast, headless unit testing.
"""

from __future__ import annotations

from unittest.mock import patch

import flet as ft
import pytest

from verdict.models import ComparisonRecord, DriverComparisonRecord, DriverVerdict, PinMatch, Verdict
from verdict.ui.report_view import _default_config_path, build_driver_report_view, build_report_view


@pytest.fixture(autouse=True)
def _no_live_registry_scan():
    """build_report_view now calls group_verdicts_by_category, which
    re-scans the registry to recover categorization signal (see
    category_grouping.py's module docstring). This module's own docstring
    promises these are fast, headless, no-real-I/O unit tests — this
    fixture keeps that true rather than letting it silently regress into
    tests that pass only by incidental coincidence with whatever happens
    to be installed on the machine running them. Returns no apps, so
    every verdict in these tests falls back to 'Uncategorized' —
    sufficient for what these tests actually check (label/reason/evidence
    text reaching the rendered tree), which is category-independent.
    """
    with patch("verdict.ui.category_grouping.scan_system", return_value=[]):
        yield


def _comparison(
    name: str,
    installed_version: str | None = "1.0.0",
    latest_version: str | None = "1.1.0",
    version_source_available: bool = True,
    pin_matches: tuple[PinMatch, ...] = (),
) -> ComparisonRecord:
    return ComparisonRecord(
        name=name,
        installed_version=installed_version,
        winget_id="Some.Id",
        latest_version=latest_version,
        version_source_available=version_source_available,
        is_pinned=bool(pin_matches),
        pin_matches=pin_matches,
        has_conflicting_pins=False,
        breaking_change_risk="low",
        update_delta="minor",
    )


def _verdict(
    label: str = "Safe to Update",
    name: str = "Tool",
    reason: str = "Some real reason here.",
    pin_matches: tuple[PinMatch, ...] = (),
) -> Verdict:
    return Verdict(
        app_name=name,
        label=label,
        reason=reason,
        comparison=_comparison(name, pin_matches=pin_matches),
    )


def _flatten_text(control: ft.Control) -> str:
    """Collects all rendered text content from a control tree, so tests
    can assert on what a user would actually see without depending on
    Flet's internal tree-walking API surface."""
    chunks: list[str] = []
    if isinstance(control, ft.Text) and control.value:
        chunks.append(control.value)

    for attr_name in ("controls", "content"):
        value = getattr(control, attr_name, None)
        if value is None:
            continue
        children = value if isinstance(value, list) else [value]
        for child in children:
            if isinstance(child, ft.Control):
                chunks.append(_flatten_text(child))

    return " ".join(chunks)


def test_empty_verdict_list_shows_explicit_empty_state_not_blank() -> None:
    """An empty list must render an explicit message, not a silently
    blank page — a blank screen could be misread as 'nothing needs your
    attention' when it may actually mean the scan found nothing at all
    (e.g. a permissions problem), which is a Trust Model violation if
    presented with the same visual confidence as a real all-clear."""
    view = build_report_view([])
    text = _flatten_text(view)
    assert "no installed applications" in text.lower()


def test_each_verdict_produces_a_visible_card_with_its_label_and_reason() -> None:
    pin = PinMatch(constraint="==2.28.0", manifest_path="C:/proj/requirements.txt", manifest_kind="requirements.txt")
    verdicts = [
        _verdict(label="Safe to Update", name="Flask App Runtime", reason="Patch update, no pin."),
        _verdict(label="Hold", name="Pinned Tool", reason="Pinned by requirements.txt.", pin_matches=(pin,)),
    ]
    view = build_report_view(verdicts)
    text = _flatten_text(view)

    assert "Flask App Runtime" in text
    assert "Safe to Update" in text
    assert "Patch update, no pin." in text
    assert "Pinned Tool" in text
    assert "Hold" in text
    assert "Pinned by requirements.txt." in text
    assert "C:/proj/requirements.txt" in text


def test_all_four_verdict_labels_render_without_error() -> None:
    labels = ["Safe to Update", "Proceed with Caution", "Hold", "Dismissed"]
    verdicts = [_verdict(label=label, name=f"App-{label}") for label in labels]
    view = build_report_view(verdicts)
    text = _flatten_text(view)
    for label in labels:
        assert label in text


def test_report_view_tree_contains_no_button_controls() -> None:
    """Locks in the Phase 1 hard rule (CLAUDE.md, ARCHITECTURE.md
    section 5): no update-triggering button exists anywhere in the
    rendered report. If a future change adds an ElevatedButton/IconButton/
    FilledButton to this tree, this test must be revisited deliberately —
    it should never pass by accident."""
    verdicts = [_verdict(label="Safe to Update")]
    view = build_report_view(verdicts)

    def _contains_button(control: ft.Control) -> bool:
        if isinstance(control, (ft.ElevatedButton, ft.IconButton, ft.FilledButton, ft.TextButton, ft.OutlinedButton)):
            return True
        for attr_name in ("controls", "content"):
            value = getattr(control, attr_name, None)
            if value is None:
                continue
            children = value if isinstance(value, list) else [value]
            for child in children:
                if isinstance(child, ft.Control) and _contains_button(child):
                    return True
        return False

    assert _contains_button(view) is False


def test_default_config_path_uses_appdata_verdict_subfolder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", r"C:\Users\Someone\AppData\Roaming")
    path = _default_config_path()
    assert str(path).endswith(r"Verdict\project_scanner_config.json") or str(path).endswith(
        "Verdict/project_scanner_config.json"
    )
    assert "Someone" in str(path)


# ---------------------------------------------------------------------
# Driver report view (Phase 2)
# ---------------------------------------------------------------------


def _driver_comparison(
    device_name: str,
    installed_version: str | None = "32.0.15.0",
    latest_version: str | None = None,
    version_source_available: bool = False,
    is_signed: bool | None = True,
    vendor_hint: str = "nvidia",
) -> DriverComparisonRecord:
    return DriverComparisonRecord(
        device_name=device_name,
        installed_version=installed_version,
        device_id="PCI\\VEN_10DE&DEV_2504",
        manufacturer="NVIDIA",
        vendor_hint=vendor_hint,
        latest_version=latest_version,
        version_source_available=version_source_available,
        is_signed=is_signed,
        breaking_change_risk="unknown",
        update_delta="unknown",
    )


def _driver_verdict(
    label: str = "Dismissed",
    device_name: str = "NVIDIA GeForce RTX 3060",
    reason: str = "No version source available for this driver yet.",
    is_signed: bool | None = True,
) -> DriverVerdict:
    return DriverVerdict(
        device_name=device_name,
        label=label,
        reason=reason,
        comparison=_driver_comparison(device_name, is_signed=is_signed),
    )


def test_empty_driver_list_shows_explicit_empty_state_not_blank() -> None:
    view = build_driver_report_view([])
    text = _flatten_text(view)
    assert "no drivers" in text.lower()


def test_driver_verdict_produces_a_visible_card_with_device_name_label_and_reason() -> None:
    verdicts = [
        _driver_verdict(
            label="Dismissed",
            device_name="NVIDIA GeForce RTX 3060",
            reason="No version source is available for this driver yet.",
        )
    ]
    view = build_driver_report_view(verdicts)
    text = _flatten_text(view)

    assert "NVIDIA GeForce RTX 3060" in text
    assert "Dismissed" in text
    assert "No version source is available for this driver yet." in text


def test_driver_card_shows_signing_status() -> None:
    """Signing status is a driver-specific risk signal with no software
    equivalent — must be visible in the rendered evidence, not just
    buried in the reason text."""
    signed = build_driver_report_view([_driver_verdict(is_signed=True)])
    unsigned = build_driver_report_view([_driver_verdict(is_signed=False)])
    unknown = build_driver_report_view([_driver_verdict(is_signed=None)])

    assert "Signed" in _flatten_text(signed)
    assert "Unsigned" in _flatten_text(unsigned)
    assert "unknown" in _flatten_text(unknown).lower()


def test_all_driver_verdict_labels_render_without_error() -> None:
    labels = ["Safe to Update", "Proceed with Caution", "Dismissed"]
    verdicts = [_driver_verdict(label=label, device_name=f"Device-{label}") for label in labels]
    view = build_driver_report_view(verdicts)
    text = _flatten_text(view)
    for label in labels:
        assert label in text


def test_driver_report_view_tree_contains_no_button_controls() -> None:
    """Same Phase 2 hard rule as the software report: no driver-install-
    triggering button exists anywhere in the rendered tree."""
    verdicts = [_driver_verdict()]
    view = build_driver_report_view(verdicts)

    def _contains_button(control: ft.Control) -> bool:
        if isinstance(control, (ft.ElevatedButton, ft.IconButton, ft.FilledButton, ft.TextButton, ft.OutlinedButton)):
            return True
        for attr_name in ("controls", "content"):
            value = getattr(control, attr_name, None)
            if value is None:
                continue
            children = value if isinstance(value, list) else [value]
            for child in children:
                if isinstance(child, ft.Control) and _contains_button(child):
                    return True
        return False

    assert _contains_button(view) is False


# Built with assistance from Claude Code by Anthropic.
