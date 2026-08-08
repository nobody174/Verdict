#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Per-item confirmation flow — Phase 3 scaffold, PHASE3_WRITE_PATH_DESIGN.md
Section 4 and TEAM.md's "no bulk update all" minimum bar.

build_action_for_verdict() takes exactly ONE Verdict and produces exactly
ONE UpdateAction. There is no function anywhere in this module (or
anywhere in verdict/act/) that accepts a list of Verdicts and produces
multiple actions — that is a deliberate enforcement of the no-bulk-update
rule at the API surface, not just a UI-layer convention that a future
caller could route around.

Pure logic, no I/O — same discipline as the Comparison Engine and
Verdict Logic. Turning a Verdict into an UpdateAction is a data mapping,
not an action; executing it is action_executor.py's job.
"""

from __future__ import annotations

from verdict.act.models import UpdateAction, build_winget_upgrade_command_tokens
from verdict.models import Verdict


class NotAnUpdateCandidateError(ValueError):
    """Raised when build_action_for_verdict() is asked to build an action
    for a Verdict that isn't actually offering an update — e.g. a
    Dismissed or Hold verdict. There is deliberately no action to build
    for those labels; per ARCHITECTURE.md/TEAM.md, a Hold verdict exists
    specifically to prevent an update from being offered at all, and a
    caller trying to build an action for one is a programming error to
    surface loudly, not something to silently no-op."""


def build_action_for_verdict(verdict: Verdict) -> UpdateAction:
    """Builds the single UpdateAction a confirmation dialog would show
    for one Verdict.

    Only "Safe to Update" and "Proceed with Caution" verdicts are valid
    input — both represent "an update exists and nothing is actively
    blocking it," which is the only state Phase 3's write-path should
    ever act on. "Hold" (pinned) and "Dismissed" (nothing to do / can't
    verify) both raise NotAnUpdateCandidateError, since building an
    action for either would contradict the verdict that was just shown
    to the user.
    """
    if verdict.label not in ("Safe to Update", "Proceed with Caution"):
        raise NotAnUpdateCandidateError(
            f"Cannot build an update action for a '{verdict.label}' verdict "
            f"on {verdict.app_name} — only 'Safe to Update' and 'Proceed "
            f"with Caution' verdicts represent an available, unblocked update."
        )

    record = verdict.comparison
    if not record.winget_id:
        raise NotAnUpdateCandidateError(
            f"Cannot build an update action for {verdict.app_name} — it has "
            f"no winget_id, so there is no known command to run."
        )

    # The confirmation dialog must show the REAL command that will run
    # (PHASE3_WRITE_PATH_DESIGN.md Section 4) — command_preview is built
    # from the SAME shared token list action_executor.py's
    # RealActionExecutor uses to build the real subprocess argv (see
    # build_winget_upgrade_command_tokens's docstring for why this was
    # extracted to one shared function, 2026-08-08 hardening gauntlet).
    command_preview = " ".join(build_winget_upgrade_command_tokens(record.winget_id))

    return UpdateAction(
        kind="software_update",
        target_name=verdict.app_name,
        winget_id=record.winget_id,
        installed_version=record.installed_version,
        target_version=record.latest_version,
        command_preview=command_preview,
    )


# Built with assistance from Claude Code by Anthropic.
