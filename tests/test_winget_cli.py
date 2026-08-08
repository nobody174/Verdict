#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

import subprocess
from unittest.mock import MagicMock, patch

from verdict.sources.winget_cli import run_winget_show


def test_run_winget_show_suppresses_console_window() -> None:
    """Regression test for a real bug found via manual QA of the first
    packaged (--noconsole) build (2026-08-08): without
    creationflags=CREATE_NO_WINDOW, every winget call flashed a visible
    console window open/closed — winget show is called once per
    matched app during a scan (~70+ on a real test machine), so this
    made a real scan look like it was flickering the whole time it
    ran."""
    mock_result = MagicMock()
    with patch("subprocess.run", return_value=mock_result) as mock_run:
        run_winget_show("Piriform.CCleaner")

    _, kwargs = mock_run.call_args
    assert kwargs.get("creationflags") == subprocess.CREATE_NO_WINDOW


# Built with assistance from Claude Code by Anthropic.
