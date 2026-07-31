#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Version Source Adapters — ARCHITECTURE.md 3.3.

A Version Source answers exactly one question: "what is the latest
available version of this thing?" Phase 1 ships one implementation
(winget). The VersionSource protocol exists so the Comparison Engine can
consume any source uniformly, and so a future vendor-specific source
(e.g. for apps winget doesn't track) can be added without touching the
Comparison Engine's contract.
"""

from __future__ import annotations

# Built with assistance from Claude Code by Anthropic.
