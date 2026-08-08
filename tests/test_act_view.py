#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/ui/act_view.py — the confirmation dialog for the
Security-approved software write-path (PHASE3_WRITE_PATH_DESIGN.md
Section 9). Uses a lightweight fake Page (no real Flet session), same
pattern as test_startup_view.py — never touches a real winget call.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import flet as ft

import verdict.ui.act_view as act_view_module
from verdict.act.models import ActionResult
from verdict.models import ComparisonRecord, DescriptionResult, Verdict
from verdict.ui.act_view import is_update_offerable, request_update


class _FakePage:
    def __init__(self) -> None:
        self.dialogs_shown: list[ft.AlertDialog] = []
        self.update_calls = 0
        self.executor = None

    def update(self) -> None:
        self.update_calls += 1

    def show_dialog(self, dialog: ft.AlertDialog) -> None:
        self.dialogs_shown.append(dialog)

    def pop_dialog(self):
        return self.dialogs_shown.pop() if self.dialogs_shown else None

    def run_task(self, coro_fn) -> None:
        """Synchronously runs the async worker for test purposes —
        real Flet drives this via its own event loop; tests just need
        the coroutine to actually execute so behavior is observable."""
        import asyncio

        asyncio.run(coro_fn())


def _verdict(label: str = "Safe to Update", winget_id: str | None = "Vendor.App") -> Verdict:
    record = ComparisonRecord(
        name="Test App",
        installed_version="1.0.0",
        install_path=None,
        display_icon=None,
        winget_id=winget_id,
        latest_version="2.0.0",
        version_source_available=True,
        is_pinned=False,
        pin_matches=(),
        has_conflicting_pins=False,
        breaking_change_risk="low",
        update_delta="major",
    )
    return Verdict(
        app_name="Test App",
        label=label,  # type: ignore[arg-type]
        reason="A new major version is available.",
        description=DescriptionResult(text=None, source="unavailable"),
        comparison=record,
    )


def test_is_update_offerable_true_for_safe_to_update_with_winget_id() -> None:
    assert is_update_offerable(_verdict("Safe to Update")) is True


def test_is_update_offerable_true_for_proceed_with_caution() -> None:
    assert is_update_offerable(_verdict("Proceed with Caution")) is True


def test_is_update_offerable_false_for_hold() -> None:
    assert is_update_offerable(_verdict("Hold")) is False


def test_is_update_offerable_false_for_dismissed() -> None:
    assert is_update_offerable(_verdict("Dismissed")) is False


def test_is_update_offerable_false_with_no_winget_id() -> None:
    assert is_update_offerable(_verdict("Safe to Update", winget_id=None)) is False


def test_request_update_shows_confirmation_dialog_before_executing(monkeypatch) -> None:
    mock_execute = MagicMock(return_value=ActionResult(action=None, succeeded=True, is_simulated=False, exit_code=0, output="ok"))
    monkeypatch.setattr(act_view_module, "RealActionExecutor", lambda: MagicMock(execute=mock_execute))

    page = _FakePage()
    request_update(page, _verdict(), on_finished=lambda winget_id: None)

    assert len(page.dialogs_shown) == 1
    mock_execute.assert_not_called()


def test_confirm_button_starts_disabled_until_acknowledgment_checked(monkeypatch) -> None:
    """Regression test for a real gap found by the 2026-08-08 hardening
    gauntlet's Project Reviewer pass: PHASE3_WRITE_PATH_DESIGN.md
    Section 4's approved flow (the flow Section 9's Security sign-off
    references) specifies an explicit "I understand this will modify
    my system" checkbox — this was missing from the original build.
    Confirms the Confirm button starts disabled and only enables after
    the checkbox is checked."""
    mock_execute = MagicMock()
    monkeypatch.setattr(act_view_module, "RealActionExecutor", lambda: MagicMock(execute=mock_execute))

    page = _FakePage()
    request_update(page, _verdict(), on_finished=lambda winget_id: None)

    confirm_dialog = page.dialogs_shown[-1]
    confirm_button = confirm_dialog.actions[1]
    assert confirm_button.disabled is True

    # Find the checkbox in the dialog content and simulate checking it.
    checkbox = None

    def _find_checkbox(control):
        nonlocal checkbox
        if isinstance(control, ft.Checkbox):
            checkbox = control
            return
        for attr_name in ("controls", "content"):
            value = getattr(control, attr_name, None)
            if value is None:
                continue
            children = value if isinstance(value, list) else [value]
            for child in children:
                if isinstance(child, ft.Control):
                    _find_checkbox(child)

    _find_checkbox(confirm_dialog.content)
    assert checkbox is not None

    fake_event = type("Event", (), {"control": type("Control", (), {"value": True})()})()
    checkbox.on_change(fake_event)

    assert confirm_button.disabled is False


def test_confirming_runs_the_real_executor(monkeypatch) -> None:
    mock_execute = MagicMock(return_value=ActionResult(action=None, succeeded=True, is_simulated=False, exit_code=0, output="ok"))
    monkeypatch.setattr(act_view_module, "RealActionExecutor", lambda: MagicMock(execute=mock_execute))

    page = _FakePage()
    finished = MagicMock()
    request_update(page, _verdict(), on_finished=finished)

    confirm_dialog = page.dialogs_shown[-1]
    confirm_button = confirm_dialog.actions[1]
    confirm_button.on_click(None)

    mock_execute.assert_called_once()


def test_cancelling_never_calls_the_executor(monkeypatch) -> None:
    mock_execute = MagicMock()
    monkeypatch.setattr(act_view_module, "RealActionExecutor", lambda: MagicMock(execute=mock_execute))

    page = _FakePage()
    finished = MagicMock()
    request_update(page, _verdict(), on_finished=finished)

    confirm_dialog = page.dialogs_shown[-1]
    cancel_button = confirm_dialog.actions[0]
    cancel_button.on_click(None)

    mock_execute.assert_not_called()
    finished.assert_called_once_with(None)  # cancelled: nothing was actually attempted


def test_on_finished_receives_the_real_winget_id_after_a_completed_update(monkeypatch) -> None:
    """Regression/feature test (2026-08-08 feedback): on_finished must
    receive the app's winget_id when a real update was attempted, so
    the caller can re-verify just that one app
    (verdict.pipeline.run_single_app_scan) instead of re-running the
    entire scan — the original full-rescan behavior was reported as
    too slow/disruptive."""
    mock_execute = MagicMock(return_value=ActionResult(action=None, succeeded=True, is_simulated=False, exit_code=0, output="ok"))
    monkeypatch.setattr(act_view_module, "RealActionExecutor", lambda: MagicMock(execute=mock_execute))

    page = _FakePage()
    finished = MagicMock()
    request_update(page, _verdict(winget_id="Vendor.App"), on_finished=finished)

    confirm_dialog = page.dialogs_shown[-1]
    confirm_dialog.actions[1].on_click(None)  # confirm -> runs the (mocked) executor

    # Result dialog should now be showing; closing it triggers on_finished.
    result_dialog = page.dialogs_shown[-1]
    close_button = result_dialog.actions[0]
    close_button.on_click(None)

    finished.assert_called_once_with("Vendor.App")


def test_on_finished_receives_winget_id_even_on_a_failed_update(monkeypatch) -> None:
    """A failed attempt can still have changed something worth
    re-checking (e.g. a partial install) — winget_id is passed
    regardless of succeeded/failed, only omitted entirely on a
    cancellation where nothing ran at all."""
    mock_execute = MagicMock(return_value=ActionResult(action=None, succeeded=False, is_simulated=False, exit_code=1, output="failed"))
    monkeypatch.setattr(act_view_module, "RealActionExecutor", lambda: MagicMock(execute=mock_execute))

    page = _FakePage()
    finished = MagicMock()
    request_update(page, _verdict(winget_id="Vendor.App"), on_finished=finished)

    page.dialogs_shown[-1].actions[1].on_click(None)  # confirm
    page.dialogs_shown[-1].actions[0].on_click(None)  # close result dialog

    finished.assert_called_once_with("Vendor.App")


def test_request_update_never_offered_for_hold_fails_closed(monkeypatch) -> None:
    """Defensive path: even if request_update were somehow called for a
    non-offerable verdict (report_view.py should never do this, since
    it checks is_update_offerable first), it must fail closed to
    calling on_finished rather than raising or showing a broken
    dialog."""
    mock_execute = MagicMock()
    monkeypatch.setattr(act_view_module, "RealActionExecutor", lambda: MagicMock(execute=mock_execute))

    page = _FakePage()
    finished = MagicMock()
    request_update(page, _verdict("Hold"), on_finished=finished)

    mock_execute.assert_not_called()
    finished.assert_called_once_with(None)
    assert page.dialogs_shown == []


# Built with assistance from Claude Code by Anthropic.
