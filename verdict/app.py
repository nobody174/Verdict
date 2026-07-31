#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Top-level entry point — `python -m verdict.app` launches the desktop
app. Thin wrapper around verdict/ui/report_view.py's Flet launcher; kept
separate so the package has one obvious, stable entry point independent
of wherever the UI implementation currently lives.
"""

from __future__ import annotations

from verdict.ui.report_view import run

if __name__ == "__main__":
    run()

# Built with assistance from Claude Code by Anthropic.
