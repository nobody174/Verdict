#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""ActionExecutor protocol + DryRunActionExecutor — Phase 3 scaffold.

See PHASE3_WRITE_PATH_DESIGN.md Section 6. DryRunActionExecutor is the
ONLY executor in this codebase. It never invokes a real install/upgrade
command, never writes to the registry, WMI, or any driver store — it
logs what it would have done to an append-only local log file and
returns a simulated ActionResult with is_simulated=True.

This module exists so the rest of the Act-phase scaffolding (the
confirmation flow, the audit log format) can be built and tested for
real today, against a real interface, without the one step
(RealActionExecutor) that requires explicit Security sign-off per
TEAM.md's Decision Rights. Building RealActionExecutor is out of scope
until PHASE3_WRITE_PATH_DESIGN.md is approved by the user acting as
Security — do not add one casually because it seems like the natural
next step.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Protocol

from verdict.act.models import ActionResult, UpdateAction


class ActionExecutor(Protocol):
    """Executes (or simulates) one UpdateAction. Real or simulated,
    implementations must never raise — a failure is represented as
    ``ActionResult(succeeded=False, ...)``, same fail-closed contract as
    every other adapter protocol in this codebase (VersionSource,
    DriverVersionSource), so callers have one uniform way to handle
    "this didn't work" regardless of cause.
    """

    def execute(self, action: UpdateAction) -> ActionResult:
        ...


def _default_log_path() -> Path:
    """Where the Act-phase audit log is written — same
    %APPDATA%\\Verdict convention as the Project Scanner's persisted
    config (verdict/ui/report_view.py's _default_config_path), so all of
    Verdict's local state lives under one folder."""
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "act_log.jsonl"


class DryRunActionExecutor:
    """Simulates executing an UpdateAction. Never performs a real
    system-modifying action — see module docstring.

    Every call is logged to an append-only JSON-Lines file (one JSON
    object per line, so a corrupted/interrupted write can never corrupt
    prior entries) — this is real behavior, not simulated: the log file
    genuinely exists on disk and genuinely records what was "run" in
    dry-run mode, so a user or Security reviewer can audit dry-run
    activity for real, and it doubles as a rehearsal of the same
    append-only logging a real executor would need per
    PHASE3_WRITE_PATH_DESIGN.md Section 3's audit-logging requirement.
    """

    def __init__(self, log_path: Path | None = None) -> None:
        self._log_path = log_path or _default_log_path()

    def execute(self, action: UpdateAction) -> ActionResult:
        result = ActionResult(
            action=action,
            succeeded=True,
            is_simulated=True,
            exit_code=None,
            output=(
                f"[DRY RUN] Would have executed: {action.command_preview}\n"
                f"[DRY RUN] No changes were made to this system."
            ),
        )
        self._append_log(result)
        return result

    def _append_log(self, result: ActionResult) -> None:
        entry = {
            "timestamp": result.timestamp.isoformat(),
            "kind": result.action.kind,
            "target_name": result.action.target_name,
            "winget_id": result.action.winget_id,
            "installed_version": result.action.installed_version,
            "target_version": result.action.target_version,
            "command_preview": result.action.command_preview,
            "is_simulated": result.is_simulated,
            "succeeded": result.succeeded,
        }
        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as log_file:
                log_file.write(json.dumps(entry) + "\n")
        except OSError:
            # A failure to WRITE the audit log must never be conflated
            # with a failure of the (simulated) action itself, and must
            # never raise up through execute() — logging is best-effort
            # observability, not a correctness dependency for the dry
            # run. A real executor would need a stronger guarantee here
            # (see PHASE3_WRITE_PATH_DESIGN.md Section 3); that's a
            # design question for the approved real implementation, not
            # this scaffold.
            pass


# Built with assistance from Claude Code by Anthropic.
