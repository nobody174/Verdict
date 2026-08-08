#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Shared `winget show` subprocess primitive.

Extracted from verdict/sources/winget_source.py (which originally owned
this call privately) so verdict/enrichment/winget_metadata.py can reuse
the exact same call rather than either duplicating it or importing
another module's underscore-prefixed "private" helper across a package
boundary — both callers parse different fields out of the same raw
`winget show` output (winget_source.py wants Version:, winget_metadata.py
wants Publisher:/Description:/Tags:/Moniker:), so the actual subprocess
call belongs here as the one shared primitive, not duplicated per caller.
"""

from __future__ import annotations

import subprocess
import sys

_NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
"""Suppresses the console window Windows otherwise briefly flashes for
every child process launch, even when the parent itself has no
console — confirmed a real, visible bug during manual QA of the first
packaged (--noconsole) build (2026-08-08): every winget call during a
scan (one per matched app, ~70+ on a real test machine) flashed a
console window open and closed, making the whole scan look like it was
rapidly flickering. Never a problem in `python -m verdict.app` dev
mode, since the dev console already exists and absorbs child output —
only visible once packaged with --noconsole, which is exactly why this
wasn't caught until the real packaged exe was smoke-tested by hand."""


def run_winget_show(winget_id: str) -> subprocess.CompletedProcess[str]:
    # winget's output (package descriptions, release notes) is frequently
    # not representable in the Windows console's default codepage
    # (cp1252) — real-world bug found via adversarial live testing on
    # this machine's actual installed-app list: subprocess.run(text=True)
    # uses locale.getpreferredencoding() by default, which crashed with
    # UnicodeDecodeError on a package whose release notes contained a
    # character outside cp1252. Forcing UTF-8 with errors="replace"
    # guarantees this call never raises on decode and never silently
    # returns None for stdout.
    return subprocess.run(
        [
            "winget", "show",
            "--id", winget_id,
            "--exact",
            "--disable-interactivity",
            "--accept-source-agreements",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
        creationflags=_NO_WINDOW_FLAGS,
    )


def looks_like_no_match(raw_output: str) -> bool:
    return "No package found" in raw_output or "No installed package found" in raw_output


# Built with assistance from Claude Code by Anthropic.
