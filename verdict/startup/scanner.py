#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Enumerates Windows startup-sequence entries — UX_SPEC.md 5.

Three independent sources, merged into one list: Registry Run/RunOnce
keys, the Startup folder (per-user and all-users), and Task Scheduler
tasks with a boot/logon trigger. Each source function fails closed
independently — one source's failure (e.g. Task Scheduler's COM API
unavailable in a test environment) never blocks the other two, same
"skip rather than abort the whole scan" discipline as
verdict/scanner/registry_scanner.py.

Task Scheduler enumeration is filtered to boot/logon-triggered tasks
specifically — this is a *startup* manager, not a general Task
Scheduler browser, so time-based/event-based tasks are deliberately
excluded even though they're technically enumerable via the same COM
call.
"""

from __future__ import annotations

import os
import winreg
from pathlib import Path

from verdict.models import StartupEntry

_RUN_KEYS: tuple[tuple[int, str, str, str], ...] = (
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "HKLM64", "registry_run"),
    (
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run",
        "HKLM32",
        "registry_run",
    ),
    (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "HKCU", "registry_run"),
    (
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
        "HKLM64",
        "registry_run_once",
    ),
    (
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\RunOnce",
        "HKLM32",
        "registry_run_once",
    ),
    (
        winreg.HKEY_CURRENT_USER,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
        "HKCU",
        "registry_run_once",
    ),
)
"""Six hive/key combinations (Run + RunOnce, x HKLM64/HKLM32/HKCU) —
same dual-view rationale as registry_scanner.py's _UNINSTALL_KEYS
(some entries only register under WOW6432Node)."""

DISABLED_VALUE_SUFFIX = "__verdict_disabled"
"""Marks a Run/RunOnce value as disabled by renaming it rather than
deleting it — see executor.py. Scanning must recognize this suffix so
a disabled entry still shows up (as disabled), not silently vanish
from the list."""

STARTUP_FOLDER_DISABLED_SUFFIX = ".disabled"


def _scan_registry_run_keys() -> list[StartupEntry]:
    entries: list[StartupEntry] = []

    for hive, subkey_path, hive_label, source in _RUN_KEYS:
        try:
            key = winreg.OpenKey(hive, subkey_path)
        except FileNotFoundError:
            continue

        with key:
            index = 0
            while True:
                try:
                    value_name, value_data, _ = winreg.EnumValue(key, index)
                except OSError:
                    break
                index += 1

                enabled = True
                display_name = value_name
                if value_name.endswith(DISABLED_VALUE_SUFFIX):
                    enabled = False
                    display_name = value_name[: -len(DISABLED_VALUE_SUFFIX)]

                entries.append(
                    StartupEntry(
                        name=display_name,
                        source=source,  # type: ignore[arg-type]
                        command_or_path=str(value_data) if value_data else "",
                        publisher=None,
                        enabled=enabled,
                        registry_hive=hive_label,
                        registry_key_path=f"{subkey_path}\\{value_name}",
                    )
                )

    return entries


def _startup_folder_paths() -> list[Path]:
    """Per-user and all-users Startup folders — resolved via
    environment variables rather than SHGetFolderPath, since both
    locations have stable, well-known %-variable paths on every
    supported Windows version and this avoids an extra win32 call for
    something this predictable."""
    paths: list[Path] = []

    appdata = os.environ.get("APPDATA")
    if appdata:
        paths.append(Path(appdata) / r"Microsoft\Windows\Start Menu\Programs\Startup")

    program_data = os.environ.get("PROGRAMDATA")
    if program_data:
        paths.append(Path(program_data) / r"Microsoft\Windows\Start Menu\Programs\Startup")

    return paths


def _scan_startup_folder() -> list[StartupEntry]:
    entries: list[StartupEntry] = []

    for folder in _startup_folder_paths():
        try:
            if not folder.is_dir():
                continue
            children = list(folder.iterdir())
        except OSError:
            continue

        for child in children:
            try:
                if not child.is_file():
                    continue
            except OSError:
                continue

            enabled = True
            effective_name = child.name
            if effective_name.lower().endswith(STARTUP_FOLDER_DISABLED_SUFFIX):
                enabled = False
                effective_name = effective_name[: -len(STARTUP_FOLDER_DISABLED_SUFFIX)]

            effective_suffix = Path(effective_name).suffix.lower()
            if effective_suffix not in (".lnk", ".exe"):
                continue

            display_name = Path(effective_name).stem

            entries.append(
                StartupEntry(
                    name=display_name,
                    source="startup_folder",
                    command_or_path=str(child),
                    publisher=None,
                    enabled=enabled,
                    file_path=str(child),
                )
            )

    return entries


_STARTUP_TRIGGER_TYPES = frozenset({8, 9})
"""TASK_TRIGGER_BOOT = 8, TASK_TRIGGER_LOGON = 9 (Task Scheduler COM
constants) — the two trigger kinds that make a task genuinely
'startup-triggered'. Every other trigger type (time, event, idle, etc.)
is out of scope: this is a startup manager, not a general Task
Scheduler browser."""


def _scan_task_scheduler_startup_tasks() -> list[StartupEntry]:
    """Uses win32com's Schedule.Service COM object (pywin32 is already
    a project dependency — no new dependency added here). Fails closed
    to an empty list on any COM error (service unavailable, access
    denied, malformed task) — same "one source's failure never blocks
    the others" contract as the registry/folder scanners above.
    """
    entries: list[StartupEntry] = []

    try:
        import win32com.client

        scheduler = win32com.client.Dispatch("Schedule.Service")
        scheduler.Connect()
        root_folder = scheduler.GetFolder("\\")
    except Exception:
        return entries

    try:
        entries.extend(_collect_tasks_from_folder(root_folder))
    except Exception:
        return entries

    return entries


def _collect_tasks_from_folder(folder) -> list[StartupEntry]:
    entries: list[StartupEntry] = []

    try:
        tasks = folder.GetTasks(0)
    except Exception:
        tasks = []

    for task in tasks:
        try:
            entry = _startup_entry_from_task(task)
        except Exception:
            continue
        if entry is not None:
            entries.append(entry)

    try:
        subfolders = folder.GetFolders(0)
    except Exception:
        subfolders = []

    for subfolder in subfolders:
        entries.extend(_collect_tasks_from_folder(subfolder))

    return entries


def _startup_entry_from_task(task) -> StartupEntry | None:
    definition = task.Definition
    triggers = definition.Triggers

    has_startup_trigger = False
    for i in range(1, triggers.Count + 1):
        trigger = triggers.Item(i)
        if trigger.Type in _STARTUP_TRIGGER_TYPES:
            has_startup_trigger = True
            break

    if not has_startup_trigger:
        return None

    actions = definition.Actions
    command = ""
    if actions.Count >= 1:
        first_action = actions.Item(1)
        command = getattr(first_action, "Path", "") or ""

    return StartupEntry(
        name=task.Name,
        source="task_scheduler",
        command_or_path=command,
        publisher=None,
        enabled=bool(task.Enabled),
        task_path=task.Path,
    )


def scan_startup_entries() -> list[StartupEntry]:
    """Enumerates all known startup-sequence entries across all three
    sources. Never raises — each source function fails closed to an
    empty contribution rather than aborting the whole scan."""
    entries: list[StartupEntry] = []
    entries.extend(_scan_registry_run_keys())
    entries.extend(_scan_startup_folder())
    entries.extend(_scan_task_scheduler_startup_tasks())
    return entries


# Built with assistance from Claude Code by Anthropic.
