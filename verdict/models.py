#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InstalledApp:
    """One application detected on the system by the System Scanner.

    Per ARCHITECTURE.md 3.1 — sourced from the Windows registry Uninstall
    keys, optionally cross-referenced with a matching winget package id.
    """

    name: str
    installed_version: str | None
    install_path: str | None
    winget_id: str | None
    publisher: str | None
    registry_hive: str
    """Which registry view this entry came from, e.g. 'HKLM64' or 'HKLM32'.
    Kept for debugging duplicate/conflicting entries across views."""


# Built with assistance from Claude Code by Anthropic.
