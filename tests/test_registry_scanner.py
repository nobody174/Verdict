#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA test locking in the driver-package exclusion behavior."""

from __future__ import annotations

from verdict.scanner.registry_scanner import scan_registry


def test_no_driver_package_entries_in_software_scan() -> None:
    """Driver install artifacts register under the same Uninstall key as
    real software by Windows convention, but are not user-facing software
    and belong to Phase 2's driver scanning, not here. Confirmed as real
    noise (~150 entries) on the test machine during manual QA."""
    apps = scan_registry()
    for app in apps:
        assert not app.name.startswith("Windows Driver Package")


def test_scan_returns_only_apps_with_display_names() -> None:
    apps = scan_registry()
    for app in apps:
        assert app.name


def test_display_icon_is_read_when_present() -> None:
    """DisplayIcon is a real, separate registry value from InstallLocation
    (confirmed during manual QA: Cyberpunk 2077's InstallLocation pointed
    to a folder that no longer existed on disk, while its DisplayIcon
    correctly pointed to a real, valid .ico file Steam had generated) —
    this locks in that scan_registry actually reads it into
    InstalledApp.display_icon rather than leaving it unpopulated. Doesn't
    assert a specific value (machine-dependent), just that the field is
    wired and at least one real app on a real dev machine has it set."""
    apps = scan_registry()
    assert any(app.display_icon for app in apps)


# Built with assistance from Claude Code by Anthropic.
