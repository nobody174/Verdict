#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/ui/theme_detection.py.

Same "exercise the real winreg boundary, don't mock it away" style as
test_startup_scanner.py/test_startup_executor.py — resolve_auto_theme
reads a real Windows-owned key
(HKCU\\...\\Themes\\Personalize\\AppsUseLightTheme), which this suite
reads for real rather than mocking, plus a genuinely nonexistent key
path to exercise the fail-closed branch for real rather than simulating
a missing key with a mock.
"""

from __future__ import annotations

import winreg

from verdict.ui.theme_detection import (
    _LIGHT_THEME_VALUE_NAME,
    _PERSONALIZE_KEY_PATH,
    resolve_auto_theme,
    resolve_theme_setting,
)


def test_resolve_auto_theme_matches_the_real_registry_value() -> None:
    """Reads the real key directly (same mechanism resolve_auto_theme
    itself uses) and asserts the function's result agrees — this is a
    genuine end-to-end check against this machine's real OS
    preference, not a hardcoded expectation, since the real value is
    whatever this machine's Personalization setting actually is."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE_KEY_PATH) as key:
            raw_value, _ = winreg.QueryValueEx(key, _LIGHT_THEME_VALUE_NAME)
        expected = "light" if raw_value == 1 else "dark"
    except OSError:
        expected = "dark"

    assert resolve_auto_theme() == expected


def test_resolve_auto_theme_fails_closed_to_dark_for_a_missing_key() -> None:
    """A genuinely nonexistent registry path, not a mock standing in
    for one — confirms the real OSError-from-winreg.OpenKey path
    degrades to the documented fail-closed default (dark), never
    raises, never silently defaults to the newer/less-exercised light
    palette."""
    import verdict.ui.theme_detection as theme_detection_module

    original_path = theme_detection_module._PERSONALIZE_KEY_PATH
    theme_detection_module._PERSONALIZE_KEY_PATH = (
        r"Software\Verdict\NonexistentPathForTesting\DoesNotExist"
    )
    try:
        assert resolve_auto_theme() == "dark"
    finally:
        theme_detection_module._PERSONALIZE_KEY_PATH = original_path


def test_resolve_theme_setting_passes_through_dark_and_light_unchanged() -> None:
    assert resolve_theme_setting("dark") == "dark"
    assert resolve_theme_setting("light") == "light"


def test_resolve_theme_setting_auto_delegates_to_resolve_auto_theme() -> None:
    assert resolve_theme_setting("auto") == resolve_auto_theme()


# Built with assistance from Claude Code by Anthropic.
