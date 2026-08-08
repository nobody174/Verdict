#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Executes a StartupAction — the one place in verdict/startup/ that
actually writes anything. UX_SPEC.md 5 classifies this as reversible/
low-risk (Task Manager already exposes the same action with zero
explanation), so unlike verdict/act/ this executor is real, not a
dry-run scaffold awaiting Security sign-off.

Reversibility is the core design constraint for every source type:
- Registry Run/RunOnce: never deletes the value. Disabling renames it
  with a suffix marker (scanner.py's DISABLED_VALUE_SUFFIX) so
  re-enabling is a clean rename-back, not a "hope you remember the
  original command line" situation — mirrors the convention tools like
  Autoruns use rather than inventing a new one.
- Startup folder: renames the shortcut/exe with a .disabled suffix
  rather than deleting it, same reversibility principle.
- Task Scheduler: uses the task's own first-class Enabled property —
  Task Scheduler already has a real disabled state, no need to invent
  a marker convention for it.

Every execution appends to its own append-only JSON-Lines audit log
(%APPDATA%\\Verdict\\startup_action_log.jsonl), same format discipline
as verdict/act/action_executor.py's DryRunActionExecutor, but logging a
genuinely-performed action here, not a simulated one.
"""

from __future__ import annotations

import json
import os
import winreg
from pathlib import Path
from typing import Protocol

from verdict.startup.actions import StartupAction, StartupActionResult
from verdict.startup.scanner import DISABLED_VALUE_SUFFIX, STARTUP_FOLDER_DISABLED_SUFFIX


class StartupActionExecutor(Protocol):
    def execute(self, action: StartupAction) -> StartupActionResult:
        ...


def _default_log_path() -> Path:
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "startup_action_log.jsonl"


class RealStartupActionExecutor:
    """The only executor for Startup Manager — genuinely toggles the
    underlying registry value, file, or scheduled task. Never raises:
    every failure mode is represented as
    StartupActionResult(succeeded=False, error=...), same fail-closed
    contract as every other adapter/executor Protocol in this codebase.
    """

    def __init__(self, log_path: Path | None = None) -> None:
        self._log_path = log_path or _default_log_path()

    def execute(self, action: StartupAction) -> StartupActionResult:
        try:
            if action.entry.source in ("registry_run", "registry_run_once"):
                self._toggle_registry_entry(action)
            elif action.entry.source == "startup_folder":
                self._toggle_startup_folder_entry(action)
            elif action.entry.source == "task_scheduler":
                self._toggle_task_scheduler_entry(action)
            else:
                result = StartupActionResult(
                    action=action, succeeded=False, error=f"Unknown source: {action.entry.source}"
                )
                self._append_log(result)
                return result
        except Exception as exc:
            result = StartupActionResult(action=action, succeeded=False, error=str(exc))
            self._append_log(result)
            return result

        result = StartupActionResult(action=action, succeeded=True)
        self._append_log(result)
        return result

    def _toggle_registry_entry(self, action: StartupAction) -> None:
        entry = action.entry
        if entry.registry_hive is None or entry.registry_key_path is None:
            raise ValueError("Registry entry missing hive/key_path identity")

        hive = {"HKLM64": winreg.HKEY_LOCAL_MACHINE, "HKLM32": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}[
            entry.registry_hive
        ]
        subkey_path, _, current_value_name = entry.registry_key_path.rpartition("\\")

        access = winreg.KEY_WOW64_32KEY | winreg.KEY_ALL_ACCESS if entry.registry_hive == "HKLM32" else winreg.KEY_ALL_ACCESS
        with winreg.OpenKey(hive, subkey_path, 0, access) as key:
            value_data, value_type = winreg.QueryValueEx(key, current_value_name)

            if action.new_enabled_state and current_value_name.endswith(DISABLED_VALUE_SUFFIX):
                new_name = current_value_name[: -len(DISABLED_VALUE_SUFFIX)]
            elif not action.new_enabled_state and not current_value_name.endswith(DISABLED_VALUE_SUFFIX):
                new_name = current_value_name + DISABLED_VALUE_SUFFIX
            else:
                return  # already in the requested state

            winreg.SetValueEx(key, new_name, 0, value_type, value_data)
            winreg.DeleteValue(key, current_value_name)

    def _toggle_startup_folder_entry(self, action: StartupAction) -> None:
        entry = action.entry
        if entry.file_path is None:
            raise ValueError("Startup folder entry missing file_path identity")

        path = Path(entry.file_path)
        is_currently_disabled = path.name.lower().endswith(STARTUP_FOLDER_DISABLED_SUFFIX)

        if action.new_enabled_state and is_currently_disabled:
            new_path = path.with_name(path.stem)
        elif not action.new_enabled_state and not is_currently_disabled:
            new_path = path.with_name(path.name + STARTUP_FOLDER_DISABLED_SUFFIX)
        else:
            return  # already in the requested state

        path.rename(new_path)

    def _toggle_task_scheduler_entry(self, action: StartupAction) -> None:
        entry = action.entry
        if entry.task_path is None:
            raise ValueError("Task Scheduler entry missing task_path identity")

        import win32com.client

        scheduler = win32com.client.Dispatch("Schedule.Service")
        scheduler.Connect()

        folder_path, _, task_name = entry.task_path.rpartition("\\")
        folder = scheduler.GetFolder(folder_path or "\\")
        task = folder.GetTask(task_name)
        task.Enabled = action.new_enabled_state

    def _append_log(self, result: StartupActionResult) -> None:
        entry_data = {
            "timestamp": result.timestamp.isoformat(),
            "entry_name": result.action.entry.name,
            "source": result.action.entry.source,
            "new_enabled_state": result.action.new_enabled_state,
            "command_preview": result.action.command_preview,
            "succeeded": result.succeeded,
            "error": result.error,
        }
        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as log_file:
                log_file.write(json.dumps(entry_data) + "\n")
        except OSError:
            # A failure to WRITE the audit log must never be conflated
            # with a failure of the toggle action itself, and must
            # never raise up through execute() — same discipline as
            # verdict.act.action_executor.DryRunActionExecutor.
            pass


# Built with assistance from Claude Code by Anthropic.
