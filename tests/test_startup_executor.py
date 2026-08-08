#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/startup/executor.py — RealStartupActionExecutor.

Registry toggling is exercised against a real, self-contained test key
under HKEY_CURRENT_USER\\Software\\VerdictTestTemp (never a real
startup-relevant key) — genuinely exercises the winreg read/rename/
delete round trip rather than mocking winreg entirely, since a mock
here could hide a real API-usage bug (this project has been burned by
exactly that class of mistake before — see CHANGELOG.md's win32
API-name bugs). Startup-folder toggling uses a real tmp_path file.
Task Scheduler toggling mocks win32com, since there's no safe
equivalent of "a throwaway real scheduled task" to use in a test.
"""

from __future__ import annotations

import json
import winreg
from unittest.mock import MagicMock, patch

import pytest

from verdict.models import StartupEntry
from verdict.startup.actions import build_action
from verdict.startup.executor import RealStartupActionExecutor

_TEST_KEY_PATH = r"Software\VerdictTestTemp"


@pytest.fixture
def registry_test_key():
    key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, _TEST_KEY_PATH)
    winreg.SetValueEx(key, "MyTestApp", 0, winreg.REG_SZ, r"C:\test\app.exe")
    key.Close()
    yield
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _TEST_KEY_PATH, 0, winreg.KEY_ALL_ACCESS) as key:
            index = 0
            names = []
            while True:
                try:
                    name, _, _ = winreg.EnumValue(key, index)
                except OSError:
                    break
                names.append(name)
                index += 1
            for name in names:
                winreg.DeleteValue(key, name)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _TEST_KEY_PATH)
    except FileNotFoundError:
        pass


def _registry_entry(enabled: bool = True, value_name: str = "MyTestApp") -> StartupEntry:
    return StartupEntry(
        name="MyTestApp",
        source="registry_run",
        command_or_path=r"C:\test\app.exe",
        publisher=None,
        enabled=enabled,
        registry_hive="HKCU",
        registry_key_path=f"{_TEST_KEY_PATH}\\{value_name}",
    )


def test_disable_renames_registry_value(registry_test_key, tmp_path) -> None:
    executor = RealStartupActionExecutor(log_path=tmp_path / "log.jsonl")
    action = build_action(_registry_entry(enabled=True), new_enabled_state=False)

    result = executor.execute(action)
    assert result.succeeded is True

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _TEST_KEY_PATH) as key:
        with pytest.raises(FileNotFoundError):
            winreg.QueryValueEx(key, "MyTestApp")
        value, _ = winreg.QueryValueEx(key, "MyTestApp__verdict_disabled")
        assert value == r"C:\test\app.exe"


def test_enable_reverses_a_disabled_registry_value(registry_test_key, tmp_path) -> None:
    executor = RealStartupActionExecutor(log_path=tmp_path / "log.jsonl")

    disable_action = build_action(_registry_entry(enabled=True), new_enabled_state=False)
    executor.execute(disable_action)

    disabled_entry = _registry_entry(enabled=False, value_name="MyTestApp__verdict_disabled")
    enable_action = build_action(disabled_entry, new_enabled_state=True)
    result = executor.execute(enable_action)
    assert result.succeeded is True

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _TEST_KEY_PATH) as key:
        value, _ = winreg.QueryValueEx(key, "MyTestApp")
        assert value == r"C:\test\app.exe"


def test_toggle_already_in_requested_state_is_a_no_op(registry_test_key, tmp_path) -> None:
    """Requesting 'enable' on an already-enabled entry must not raise or
    corrupt the value — it's a no-op, not an error."""
    executor = RealStartupActionExecutor(log_path=tmp_path / "log.jsonl")
    action = build_action(_registry_entry(enabled=True), new_enabled_state=True)

    result = executor.execute(action)
    assert result.succeeded is True

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _TEST_KEY_PATH) as key:
        value, _ = winreg.QueryValueEx(key, "MyTestApp")
        assert value == r"C:\test\app.exe"


def test_disable_startup_folder_entry_renames_file(tmp_path) -> None:
    shortcut = tmp_path / "MyApp.lnk"
    shortcut.write_text("", encoding="utf-8")

    entry = StartupEntry(
        name="MyApp",
        source="startup_folder",
        command_or_path=str(shortcut),
        publisher=None,
        enabled=True,
        file_path=str(shortcut),
    )
    executor = RealStartupActionExecutor(log_path=tmp_path / "log.jsonl")
    action = build_action(entry, new_enabled_state=False)

    result = executor.execute(action)
    assert result.succeeded is True
    assert not shortcut.exists()
    assert (tmp_path / "MyApp.lnk.disabled").exists()


def test_enable_startup_folder_entry_reverses_rename(tmp_path) -> None:
    disabled_shortcut = tmp_path / "MyApp.lnk.disabled"
    disabled_shortcut.write_text("", encoding="utf-8")

    entry = StartupEntry(
        name="MyApp",
        source="startup_folder",
        command_or_path=str(disabled_shortcut),
        publisher=None,
        enabled=False,
        file_path=str(disabled_shortcut),
    )
    executor = RealStartupActionExecutor(log_path=tmp_path / "log.jsonl")
    action = build_action(entry, new_enabled_state=True)

    result = executor.execute(action)
    assert result.succeeded is True
    assert (tmp_path / "MyApp.lnk").exists()
    assert not disabled_shortcut.exists()


def test_task_scheduler_toggle_sets_enabled_property(tmp_path) -> None:
    entry = StartupEntry(
        name="MyTask",
        source="task_scheduler",
        command_or_path=r"C:\test\task.exe",
        publisher=None,
        enabled=True,
        task_path=r"\MyTask",
    )
    executor = RealStartupActionExecutor(log_path=tmp_path / "log.jsonl")
    action = build_action(entry, new_enabled_state=False)

    mock_task = MagicMock()
    mock_folder = MagicMock()
    mock_folder.GetTask.return_value = mock_task
    mock_scheduler = MagicMock()
    mock_scheduler.GetFolder.return_value = mock_folder

    with patch("win32com.client.Dispatch", return_value=mock_scheduler):
        result = executor.execute(action)

    assert result.succeeded is True
    assert mock_task.Enabled is False


def test_missing_identity_fields_fail_closed_not_raise(tmp_path) -> None:
    """A registry entry with no registry_hive/registry_key_path set
    (shouldn't happen via the real scanner, but must never crash the
    UI if it somehow does) fails closed to a result with an error, not
    an unhandled exception."""
    entry = StartupEntry(
        name="Broken",
        source="registry_run",
        command_or_path="",
        publisher=None,
        enabled=True,
    )
    executor = RealStartupActionExecutor(log_path=tmp_path / "log.jsonl")
    action = build_action(entry, new_enabled_state=False)

    result = executor.execute(action)
    assert result.succeeded is False
    assert result.error is not None


def test_execution_appends_to_audit_log(tmp_path) -> None:
    log_path = tmp_path / "log.jsonl"
    entry = StartupEntry(
        name="Broken",
        source="registry_run",
        command_or_path="",
        publisher=None,
        enabled=True,
    )
    executor = RealStartupActionExecutor(log_path=log_path)
    executor.execute(build_action(entry, new_enabled_state=False))

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    logged = json.loads(lines[0])
    assert logged["entry_name"] == "Broken"
    assert logged["succeeded"] is False


# Built with assistance from Claude Code by Anthropic.
