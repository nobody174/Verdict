#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/ui/startup_view.py. Uses a lightweight fake Page
(no real Flet session) plus monkeypatching scan_startup_entries/
RealStartupActionExecutor so these tests never touch the real registry/
filesystem/Task Scheduler — same "no real I/O in the UI test layer"
discipline as test_settings_view.py.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import flet as ft

import verdict.ui.startup_view as startup_view_module
from verdict.models import StartupEntry
from verdict.startup.actions import StartupActionResult, build_action
from verdict.ui.startup_view import StartupManagerView


class _FakePage:
    def __init__(self) -> None:
        self.overlay: list[ft.Control] = []
        self.dialogs_shown: list[ft.AlertDialog] = []
        self.update_calls = 0

    def update(self) -> None:
        self.update_calls += 1

    def show_dialog(self, dialog: ft.AlertDialog) -> None:
        self.dialogs_shown.append(dialog)

    def pop_dialog(self):
        return self.dialogs_shown.pop() if self.dialogs_shown else None


def _entry(name: str = "MyApp", enabled: bool = True) -> StartupEntry:
    return StartupEntry(
        name=name,
        source="registry_run",
        command_or_path=r"C:\test\app.exe",
        publisher=None,
        enabled=enabled,
        registry_hive="HKCU",
        registry_key_path=r"Software\Test\MyApp",
    )


def _flatten_text(control: ft.Control) -> str:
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


def test_empty_scan_shows_explicit_message(monkeypatch) -> None:
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [])
    view = StartupManagerView(_FakePage())
    text = _flatten_text(view.control)
    assert "no startup entries" in text.lower()


def test_entries_are_rendered(monkeypatch) -> None:
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [_entry("MyApp")])
    view = StartupManagerView(_FakePage())
    text = _flatten_text(view.control)
    assert "MyApp" in text


def test_unknown_entry_shows_honest_fallback(monkeypatch) -> None:
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [_entry("TotallyUnknownApp")])
    view = StartupManagerView(_FakePage())
    text = _flatten_text(view.control)
    assert "no information available" in text.lower()


def test_toggle_shows_confirmation_dialog_before_executing(monkeypatch) -> None:
    entry = _entry("MyApp", enabled=True)
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [entry])

    mock_execute = MagicMock(return_value=StartupActionResult(action=build_action(entry, False), succeeded=True))
    monkeypatch.setattr(
        startup_view_module,
        "RealStartupActionExecutor",
        lambda: MagicMock(execute=mock_execute),
    )

    page = _FakePage()
    view = StartupManagerView(page)
    view._on_toggle_requested(entry, False)

    assert len(page.dialogs_shown) == 1
    mock_execute.assert_not_called()  # confirmation shown, not yet confirmed


def test_confirming_calls_executor_and_reloads(monkeypatch) -> None:
    entry = _entry("MyApp", enabled=True)
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [entry])

    mock_execute = MagicMock(return_value=StartupActionResult(action=build_action(entry, False), succeeded=True))
    monkeypatch.setattr(
        startup_view_module,
        "RealStartupActionExecutor",
        lambda: MagicMock(execute=mock_execute),
    )

    page = _FakePage()
    view = StartupManagerView(page)
    view._on_toggle_requested(entry, False)

    dialog = page.dialogs_shown[-1]
    confirm_button = dialog.actions[1]
    confirm_button.on_click(None)

    mock_execute.assert_called_once()


def test_cancelling_never_calls_executor(monkeypatch) -> None:
    entry = _entry("MyApp", enabled=True)
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [entry])

    mock_execute = MagicMock()
    monkeypatch.setattr(
        startup_view_module,
        "RealStartupActionExecutor",
        lambda: MagicMock(execute=mock_execute),
    )

    page = _FakePage()
    view = StartupManagerView(page)
    view._on_toggle_requested(entry, False)

    dialog = page.dialogs_shown[-1]
    cancel_button = dialog.actions[0]
    cancel_button.on_click(None)

    mock_execute.assert_not_called()


def test_failed_toggle_shows_an_honest_error_dialog(monkeypatch) -> None:
    """Regression test for a real bug found via manual QA (2026-08-08):
    a failed toggle — confirmed via a real test against this machine's
    actual HKLM startup entries to be "[WinError 5] Access is denied"
    for entries needing admin elevation — was previously swallowed
    entirely. The switch just reverted with zero explanation, making a
    real permission failure look indistinguishable from "nothing
    happened." Confirms the real error text reaches the UI, never a
    generic message."""
    entry = _entry("MyApp", enabled=True)
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [entry])

    mock_execute = MagicMock(
        return_value=StartupActionResult(
            action=build_action(entry, False),
            succeeded=False,
            error="[WinError 5] Access is denied",
        )
    )
    monkeypatch.setattr(
        startup_view_module,
        "RealStartupActionExecutor",
        lambda: MagicMock(execute=mock_execute),
    )

    page = _FakePage()
    view = StartupManagerView(page)
    view._on_toggle_requested(entry, False)

    confirm_dialog = page.dialogs_shown[-1]
    confirm_dialog.actions[1].on_click(None)  # Confirm

    mock_execute.assert_called_once()
    assert len(page.dialogs_shown) == 1  # failure dialog shown after confirm dialog pops
    failure_dialog = page.dialogs_shown[-1]
    failure_text = _flatten_text(failure_dialog.content)
    assert "Access is denied" in failure_text


def test_successful_toggle_shows_no_error_dialog(monkeypatch) -> None:
    entry = _entry("MyApp", enabled=True)
    monkeypatch.setattr(startup_view_module, "scan_startup_entries", lambda: [entry])

    mock_execute = MagicMock(
        return_value=StartupActionResult(action=build_action(entry, False), succeeded=True)
    )
    monkeypatch.setattr(
        startup_view_module,
        "RealStartupActionExecutor",
        lambda: MagicMock(execute=mock_execute),
    )

    page = _FakePage()
    view = StartupManagerView(page)
    view._on_toggle_requested(entry, False)

    confirm_dialog = page.dialogs_shown[-1]
    confirm_dialog.actions[1].on_click(None)

    assert len(page.dialogs_shown) == 0


# Built with assistance from Claude Code by Anthropic.
