#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Reads installed applications from the Windows registry Uninstall keys.

Per ARCHITECTURE.md 3.1, both the 64-bit and 32-bit registry views must be
checked — some applications (e.g. CPU-Z, confirmed during manual testing
earlier in this project) only register under WOW6432Node. Missing either
view produces false negatives, not just noise.
"""

from __future__ import annotations

import winreg

from verdict.models import InstalledApp

_UNINSTALL_KEYS: tuple[tuple[int, str, str], ...] = (
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "HKLM64"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", "HKLM32"),
    (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "HKCU"),
)


def _read_value(key: winreg.HKEYType, name: str) -> str | None:
    try:
        value, _ = winreg.QueryValueEx(key, name)
        return str(value) if value else None
    except FileNotFoundError:
        return None


def scan_registry() -> list[InstalledApp]:
    """Enumerate installed applications across all known Uninstall key locations.

    Entries with no DisplayName are skipped — these are typically hotfixes,
    patches, or shared components not meaningful to a user-facing scan.
    """
    apps: list[InstalledApp] = []

    for hive, subkey_path, hive_label in _UNINSTALL_KEYS:
        try:
            parent_key = winreg.OpenKey(hive, subkey_path)
        except FileNotFoundError:
            continue

        with parent_key:
            index = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(parent_key, index)
                except OSError:
                    break
                index += 1

                try:
                    with winreg.OpenKey(parent_key, subkey_name) as entry_key:
                        display_name = _read_value(entry_key, "DisplayName")
                        if not display_name:
                            continue

                        # "Windows Driver Package - ..." entries are driver
                        # install artifacts that happen to register under the
                        # same Uninstall key by Windows convention. They are
                        # not user-facing software and belong to Phase 2's
                        # driver scanning (PnP/WMI), not the software scan.
                        # Confirmed as real noise during manual QA testing —
                        # ~150 of these appeared on a single test machine.
                        if display_name.startswith("Windows Driver Package"):
                            continue

                        apps.append(
                            InstalledApp(
                                name=display_name,
                                installed_version=_read_value(entry_key, "DisplayVersion"),
                                install_path=_read_value(entry_key, "InstallLocation"),
                                display_icon=_read_value(entry_key, "DisplayIcon"),
                                winget_id=None,
                                publisher=_read_value(entry_key, "Publisher"),
                                registry_hive=hive_label,
                            )
                        )
                except OSError:
                    # Key vanished between enumeration and open (uninstalled
                    # mid-scan), or access denied on a specific entry. Skip
                    # rather than abort the whole scan.
                    continue

    return apps


# Built with assistance from Claude Code by Anthropic.
