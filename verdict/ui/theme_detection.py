#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Resolves the "auto" Theme setting against the real Windows OS theme
preference, per UX_SPEC.md 4 item 2.

Reads HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\
Themes\\Personalize's AppsUseLightTheme DWORD — the same key Windows'
own Settings app writes when a user picks Light/Dark under
Personalization > Colors, confirmed live on this project's own dev
machine (2026-08-09) via `Get-ItemProperty` before this module was
written, not assumed from documentation alone. Uses winreg, the same
HKCU-read mechanism already used throughout this codebase (registry_
scanner.py, startup/scanner.py) rather than a new dependency.

Read once per resolution call, not polled/watched live — if a user
changes their OS theme while Verdict is already open, Verdict's "auto"
resolution won't change until the next resolve_auto_theme() call (app
restart, or the user re-saving Settings). This is a deliberate, honest
scope limit for a first pass, not a bug: a live registry-change watcher
is real additional complexity (a background thread or a Windows message
hook) that wasn't asked for and isn't needed for "auto" to work
correctly on every normal launch.
"""

from __future__ import annotations

import winreg

from verdict.settings.app_settings import Theme
from verdict.ui.theme import ResolvedTheme

_PERSONALIZE_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
_LIGHT_THEME_VALUE_NAME = "AppsUseLightTheme"


def resolve_theme_setting(setting: Theme) -> ResolvedTheme:
    """Turns a persisted Theme setting ("dark" | "light" | "auto") into
    the concrete ResolvedTheme theme.set_active_theme() needs — the one
    place "auto" actually gets resolved against the OS, so both app
    startup and a Settings save call the exact same logic rather than
    each re-implementing the `if setting == "auto": ...` branch
    separately and risking the two drifting apart."""
    if setting == "auto":
        return resolve_auto_theme()
    return setting


def resolve_auto_theme() -> ResolvedTheme:
    """Returns "light" if Windows' own AppsUseLightTheme preference is
    set to 1, otherwise "dark" — including on ANY failure to read the
    key (missing key/value on an unusual Windows configuration,
    permission issue, or any other OSError), per this project's
    fail-closed discipline (ARCHITECTURE.md 4): an unreadable OS
    preference must never crash Settings or silently pick an arbitrary
    default presented with false confidence, it must fail closed to the
    one palette this project has always shipped and validated visually
    end-to-end (dark), never fail closed to the newer, less-exercised
    light palette.
    """
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE_KEY_PATH) as key:
            value, _ = winreg.QueryValueEx(key, _LIGHT_THEME_VALUE_NAME)
    except OSError:
        return "dark"

    return "light" if value == 1 else "dark"


# Built with assistance from Claude Code by Anthropic.
