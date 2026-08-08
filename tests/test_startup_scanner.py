#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/startup/scanner.py. The registry-Run and
Task-Scheduler sources are exercised against the REAL system, same
style as tests/test_registry_scanner.py — this project's existing
scanner tests don't mock winreg, they assert structural properties
that hold regardless of the specific machine. The startup-folder
source is tested against a real tmp_path folder (fully controllable,
no reason to touch the real Startup folder in a test).
"""

from __future__ import annotations

from unittest.mock import patch

from verdict.startup.scanner import (
    STARTUP_FOLDER_DISABLED_SUFFIX,
    _scan_startup_folder,
    scan_startup_entries,
)


def test_scan_returns_a_list_without_raising() -> None:
    """Core safety guarantee: scanning must never raise, regardless of
    what's actually configured on this machine."""
    entries = scan_startup_entries()
    assert isinstance(entries, list)


def test_every_entry_has_a_non_empty_name() -> None:
    entries = scan_startup_entries()
    for entry in entries:
        assert entry.name


def test_task_scheduler_source_never_raises_when_com_unavailable() -> None:
    """Confirms the 'one source's failure never blocks the others'
    contract: if win32com raises at Dispatch time, scan_startup_entries
    must still return the other two sources' results, not crash."""
    with patch("win32com.client.Dispatch", side_effect=RuntimeError("COM unavailable")):
        entries = scan_startup_entries()
    assert isinstance(entries, list)


def test_startup_folder_scan_finds_lnk_and_exe_files(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("PROGRAMDATA", raising=False)

    startup_dir = tmp_path / r"Microsoft\Windows\Start Menu\Programs\Startup"
    startup_dir.mkdir(parents=True)
    (startup_dir / "MyApp.lnk").write_text("", encoding="utf-8")
    (startup_dir / "OtherApp.exe").write_text("", encoding="utf-8")
    (startup_dir / "ignored.txt").write_text("", encoding="utf-8")

    entries = _scan_startup_folder()
    names = {e.name for e in entries}
    assert "MyApp" in names
    assert "OtherApp" in names
    assert not any("ignored" in n for n in names)


def test_startup_folder_scan_reports_disabled_entries(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("PROGRAMDATA", raising=False)

    startup_dir = tmp_path / r"Microsoft\Windows\Start Menu\Programs\Startup"
    startup_dir.mkdir(parents=True)
    (startup_dir / f"MyApp.lnk{STARTUP_FOLDER_DISABLED_SUFFIX}").write_text("", encoding="utf-8")

    entries = _scan_startup_folder()
    assert len(entries) == 1
    assert entries[0].name == "MyApp"
    assert entries[0].enabled is False


def test_startup_folder_scan_handles_missing_folder_gracefully(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "does_not_exist"))
    monkeypatch.delenv("PROGRAMDATA", raising=False)

    entries = _scan_startup_folder()
    assert entries == []


# Built with assistance from Claude Code by Anthropic.
