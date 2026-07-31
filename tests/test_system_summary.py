#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the 'This Computer' summary.

The core contract this module makes: one failing query source degrades
only that field to None, never crashes the whole summary and never
fabricates a value. These tests exercise that contract directly via
_safe(), plus the OS edition display-name mapping's honesty behavior for
codes it doesn't recognize.
"""

from __future__ import annotations

from verdict.system_info.summary import _EDITION_DISPLAY_NAMES, _safe


class TestSafe:
    def test_returns_function_result_on_success(self) -> None:
        assert _safe(lambda: 42) == 42

    def test_returns_none_on_any_exception(self) -> None:
        def boom():
            raise RuntimeError("simulated WMI/psutil failure")

        assert _safe(boom) is None

    def test_returns_none_on_unexpected_exception_type(self) -> None:
        """The broad except is deliberate — this proves an exception type
        no one anticipated (not just the 'expected' COM errors) still
        degrades to None instead of propagating and crashing the whole
        summary."""

        def boom():
            raise KeyError("something totally unexpected")

        assert _safe(boom) is None


class TestEditionDisplayNames:
    def test_known_core_edition_maps_to_home(self) -> None:
        """Confirmed on real hardware: platform.win32_edition() returns
        'Core' for what every Windows UI calls 'Home'."""
        assert _EDITION_DISPLAY_NAMES["Core"] == "Home"

    def test_unmapped_edition_code_is_not_silently_dropped(self) -> None:
        """An edition code not in the map must be handled by callers as
        'show it as-is', not discarded — this test documents that the map
        is intentionally incomplete and callers must .get() with a
        fallback to the raw value, never assume every real-world edition
        code is covered."""
        unmapped_code = "SomeFutureWindowsEditionCode"
        assert unmapped_code not in _EDITION_DISPLAY_NAMES


# Built with assistance from Claude Code by Anthropic.
