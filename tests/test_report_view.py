#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for the Basic UI's report view.

Per CLAUDE.md's hard rule and ARCHITECTURE.md section 5, Phase 1/2
still have no Act step — but as of PHASE3_WRITE_PATH_DESIGN.md Section
9 (2026-08-08), a software verdict card CAN render a real "Review
update" button, only when the caller explicitly opts in by supplying
both page and on_action_finished to build_report_view. These tests
lock in both halves of that contract: the default (no-page) call shape
still renders zero buttons, and the opted-in shape renders a button
only for genuinely offerable verdicts. Flet Controls are plain Python
objects here (no actual window/browser is opened), so this is fast,
headless unit testing.
"""

from __future__ import annotations

from unittest.mock import patch

import flet as ft
import pytest

from verdict.models import ComparisonRecord, DescriptionResult, DriverComparisonRecord, DriverVerdict, PinMatch, Verdict
from verdict.ui.report_view import _app_icon, _default_config_path, build_driver_report_view, build_report_view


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
        install_path=None,
        display_icon=None,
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
        description=DescriptionResult(text=None, source="unavailable"),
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


def _contains_button(control: ft.Control) -> bool:
    if isinstance(
        control, (ft.ElevatedButton, ft.IconButton, ft.FilledButton, ft.TextButton, ft.OutlinedButton, ft.Button)
    ):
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


def test_report_view_without_a_page_never_renders_a_button() -> None:
    """build_report_view(verdicts) with no page/on_action_finished
    (the pre-Phase-3 call shape, still used wherever a live page isn't
    available) must render exactly the old read-only report — no
    button anywhere, regardless of verdict label. This is what
    protected Phase 1/2's 'no Act step' guarantee before Phase 3's
    software write-path was approved (PHASE3_WRITE_PATH_DESIGN.md
    Section 9, 2026-08-08), and still must hold for any caller that
    doesn't explicitly opt in by supplying both page and
    on_action_finished."""
    verdicts = [_verdict(label="Safe to Update")]
    view = build_report_view(verdicts)
    assert _contains_button(view) is False


def test_offerable_verdict_gets_a_review_update_button_when_wired(monkeypatch) -> None:
    """Per PHASE3_WRITE_PATH_DESIGN.md Section 9's approval: once page
    and on_action_finished are supplied (real app usage, see
    report_view.py's main()), a Safe to Update verdict with a real
    winget_id must render a real button — this is the one place in the
    whole app where that's true, and it must actually be true, not
    just claimed by a docstring."""
    verdicts = [_verdict(label="Safe to Update")]
    fake_page = object()
    view = build_report_view(verdicts, page=fake_page, on_action_finished=lambda: None)
    assert _contains_button(view) is True


def test_hold_verdict_never_gets_a_button_even_when_wired(monkeypatch) -> None:
    """A Hold verdict exists specifically to prevent an update from
    being offered — wiring page/on_action_finished must not cause a
    button to appear for a verdict is_update_offerable correctly
    excludes."""
    verdicts = [_verdict(label="Hold")]
    fake_page = object()
    view = build_report_view(verdicts, page=fake_page, on_action_finished=lambda: None)
    assert _contains_button(view) is False


def _find_expansion_tiles(control: ft.Control) -> list[ft.ExpansionTile]:
    found: list[ft.ExpansionTile] = []
    if isinstance(control, ft.ExpansionTile):
        found.append(control)
    for attr_name in ("controls", "content"):
        value = getattr(control, attr_name, None)
        if value is None:
            continue
        children = value if isinstance(value, list) else [value]
        for child in children:
            if isinstance(child, ft.Control):
                found.extend(_find_expansion_tiles(child))
    return found


def test_category_section_with_an_actionable_verdict_auto_expands() -> None:
    """Regression/feature test for the 2026-08-08 audit's UX Reduction
    Designer finding: once Dismissed verdicts are hidden by default,
    remaining sections are small — a section containing at least one
    actionable (non-Dismissed) verdict should auto-expand, removing an
    extra click for what's now the common case."""
    verdicts = [_verdict(label="Safe to Update", name="NeedsAttention")]
    view = build_report_view(verdicts)
    tiles = _find_expansion_tiles(view)
    assert len(tiles) == 1
    assert tiles[0].expanded is True


def test_category_section_with_only_dismissed_verdicts_stays_collapsed() -> None:
    verdicts = [_verdict(label="Dismissed", name="AllGood")]
    view = build_report_view(verdicts)
    tiles = _find_expansion_tiles(view)
    assert len(tiles) == 1
    assert tiles[0].expanded is False


def test_mixed_category_with_one_actionable_verdict_still_expands() -> None:
    """A section is judged actionable if ANY verdict in it needs
    attention — a mostly-Dismissed category shouldn't stay collapsed
    and hide the one real item worth looking at."""
    verdicts = [
        _verdict(label="Dismissed", name="AllGood1"),
        _verdict(label="Dismissed", name="AllGood2"),
        _verdict(label="Proceed with Caution", name="WorthAGlance"),
    ]
    view = build_report_view(verdicts)
    tiles = _find_expansion_tiles(view)
    assert len(tiles) == 1
    assert tiles[0].expanded is True


def test_app_icon_falls_back_to_generic_icon_when_no_path_resolved() -> None:
    """No install_path -> get_icon_path returns None -> the generic
    ft.Icons.APPS fallback control renders, never a blank slot."""
    with patch("verdict.ui.report_view.get_icon_path", return_value=None):
        icon = _app_icon(None, None, None)
    assert isinstance(icon, ft.Icon)


def test_app_icon_constructs_a_real_ft_image_when_a_path_is_resolved(tmp_path) -> None:
    """Exercises the actual ft.Image(...) construction with a resolved
    icon path — this is the branch a real scan hits once an app's icon
    is successfully extracted. Regression test for a real bug found by
    manual QA: this line originally used `fit=ft.ImageFit.CONTAIN`, which
    doesn't exist in this pinned Flet version (the real attribute is
    `ft.BoxFit`) — every ComparisonRecord.install_path in this test
    file's other fixtures is None, so no other test ever actually
    constructed ft.Image and none of them caught it. The bug crashed the
    background scan-worker thread mid-render (visible in logs as
    'AttributeError: module flet has no attribute ImageFit'), which is
    why the app appeared to hang/go blank when a scan reached a card with
    a resolvable icon, rather than raising anywhere the user could see.
    """
    fake_icon_path = str(tmp_path / "fake_icon.png")
    with patch("verdict.ui.report_view.get_icon_path", return_value=fake_icon_path):
        icon = _app_icon("C:/some/install/path", None, "Some App")
    assert isinstance(icon, ft.Image)
    assert icon.src == fake_icon_path
    assert icon.fit == ft.BoxFit.CONTAIN


def test_app_icon_passes_is_game_through_to_get_icon_path() -> None:
    """Regression/feature test (2026-08-08 audit): a "Games"-category
    card must set is_game=True on the get_icon_path call so the
    SteamGridDB name-based lookup tier can even be attempted for
    non-Steam-path games — confirms the wiring, not the lookup itself
    (that's tested in test_icon_extractor.py/test_steamgriddb.py)."""
    with patch("verdict.ui.report_view.get_icon_path", return_value=None) as mock_get_icon:
        _app_icon("C:/some/path", None, "Some Game", is_game=True)

    _, kwargs = mock_get_icon.call_args
    assert kwargs.get("is_game") is True


def test_app_icon_defaults_is_game_to_false() -> None:
    with patch("verdict.ui.report_view.get_icon_path", return_value=None) as mock_get_icon:
        _app_icon("C:/some/path", None, "Some App")

    _, kwargs = mock_get_icon.call_args
    assert kwargs.get("is_game") is False


def test_description_row_shows_explicit_unavailable_message_not_blank() -> None:
    """UX_SPEC.md 4.1 (2026-08-07 revision): winget doesn't track every
    app, so an unavailable description is now a real, expected outcome —
    must still render an honest line, never a blank gap in the card."""
    from verdict.ui.report_view import _description_row

    row = _description_row(DescriptionResult(text=None, source="unavailable"))
    text = _flatten_text(row)
    assert "no description available" in text.lower()


def test_description_row_shows_text_and_source_label_for_winget() -> None:
    from verdict.ui.report_view import _description_row

    row = _description_row(DescriptionResult(text="A real vendor description.", source="winget"))
    text = _flatten_text(row)
    assert "A real vendor description." in text
    assert "via winget" in text


def test_verdict_card_includes_description_row() -> None:
    verdict = _verdict(label="Safe to Update")
    verdict = Verdict(
        app_name=verdict.app_name,
        label=verdict.label,
        reason=verdict.reason,
        description=DescriptionResult(text="Cleans junk files.", source="winget"),
        comparison=verdict.comparison,
    )
    view = build_report_view([verdict])
    text = _flatten_text(view)
    assert "Cleans junk files." in text
    assert "via winget" in text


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
    vendor_hint: str = "nvidia",
    version_source_available: bool = False,
) -> DriverVerdict:
    return DriverVerdict(
        device_name=device_name,
        label=label,
        reason=reason,
        comparison=_driver_comparison(
            device_name,
            is_signed=is_signed,
            vendor_hint=vendor_hint,
            version_source_available=version_source_available,
        ),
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


def test_no_version_source_reads_as_a_known_gap_not_a_flaky_check() -> None:
    """Regression test for real user feedback (2026-08-08): the old
    'Latest: couldn't verify' copy read as if Verdict attempted a live
    lookup and it failed — the honest state (DRIVER_SOURCING.md) is
    that no vendor-native source is wired up for ANY driver yet, a
    permanent, already-tracked Phase 2 state, not a transient failure."""
    view = build_driver_report_view([_driver_verdict(version_source_available=False)])
    text = _flatten_text(view)
    assert "couldn't verify" not in text.lower()


def test_unknown_vendor_hint_reads_as_not_tracked_not_unidentified() -> None:
    """Regression test for the same feedback: 'Vendor: unknown' read as
    a failure to identify hardware — the honest meaning is narrower
    (not one of the 5 vendor families this project has a driver-
    sourcing design for), made explicit in the copy."""
    view = build_driver_report_view([_driver_verdict(vendor_hint="unknown")])
    text = _flatten_text(view)
    assert "not a vendor Verdict tracks yet" in text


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
