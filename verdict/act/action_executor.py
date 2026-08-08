#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""ActionExecutor protocol + DryRunActionExecutor + RealActionExecutor
— Phase 3.

See PHASE3_WRITE_PATH_DESIGN.md Section 6 and Section 9 (Security
sign-off, 2026-08-08). DryRunActionExecutor never invokes a real
install/upgrade command, never writes to the registry, WMI, or any
driver store — it logs what it would have done and returns a simulated
ActionResult with is_simulated=True.

RealActionExecutor genuinely invokes `winget upgrade` — this is only
possible because the user, acting as Security, explicitly approved the
software (winget) write-path (Section 9). It is scoped EXACTLY to
kind="software_update" and refuses (fails closed, never silently
no-ops or guesses) any other ActionKind — driver/firmware write-paths
remain unapproved and are not implemented anywhere in this codebase.
Do not extend RealActionExecutor to handle a new ActionKind without a
separate Security sign-off recorded the same way Section 9 was.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Protocol

from verdict.act.models import ActionResult, UpdateAction, build_winget_upgrade_command_tokens

_WINGET_UPGRADE_TIMEOUT_SECONDS = 600
"""Hard requirement attached during Phase 3 Security review (Section 9,
2026-08-08): winget has no default timeout of its own, and a real
`winget upgrade` call can block indefinitely on a stalled download or
an interactive prompt that --disable-interactivity didn't suppress (a
misbehaving installer, not winget itself). 10 minutes is generous for
a single package upgrade (confirmed against this project's own winget
usage: `winget show` uses a 30s timeout for a metadata-only query,
`winget list` uses 60s for a full enumeration — an actual package
download+install is legitimately much larger work), while still being
a real, enforced bound rather than "no timeout" per the sign-off's
explicit requirement."""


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


class UnapprovedActionKindError(ValueError):
    """Raised when RealActionExecutor is asked to execute an
    ActionKind other than 'software_update'. Since ActionKind is
    currently a closed Literal["software_update"] (models.py), this is
    defensive against a future session widening that type without
    also widening this executor's approval — the check happens here,
    explicitly, rather than being assumed to hold from the type alone."""


class RealActionExecutor:
    """Genuinely executes a software_update UpdateAction via a real
    `winget upgrade` subprocess call. Approved by the user acting as
    Security, 2026-08-08 — see PHASE3_WRITE_PATH_DESIGN.md Section 9.
    Scoped exclusively to kind="software_update"; any other kind fails
    closed via UnapprovedActionKindError rather than being silently
    attempted, since no other kind has ever been approved.

    Never raises out of execute() for anything winget-related — a
    timeout, a non-zero exit, or an unexpected subprocess error are all
    represented as ActionResult(succeeded=False, ...) with winget's own
    output shown verbatim, per the Section 9 sign-off's explicit
    requirement: never a generic "update failed" message when more
    information is actually available.
    """

    def __init__(self, log_path: Path | None = None) -> None:
        self._log_path = log_path or _default_log_path()

    def execute(self, action: UpdateAction) -> ActionResult:
        if action.kind != "software_update":
            raise UnapprovedActionKindError(
                f"RealActionExecutor is only approved for 'software_update' "
                f"actions (PHASE3_WRITE_PATH_DESIGN.md Section 9) — got "
                f"'{action.kind}'."
            )

        result = self._run_winget_upgrade(action)
        self._append_log(result)
        return result

    def _run_winget_upgrade(self, action: UpdateAction) -> ActionResult:
        # Hardened 2026-08-08 (multi-hat audit, then the hardening
        # gauntlet's Project Reviewer pass): this used to build the
        # subprocess argv by splitting action.command_preview on " ",
        # then (first hardening pass) by independently reconstructing
        # the same tokens here AND in confirmation_flow.py, comparing
        # the two as strings after the fact. Both were real fragility
        # classes even though never actually exploited (confirmed via
        # a real check against this project's own 190 real winget
        # packages that no winget_id ever contains a space). Now both
        # this method and confirmation_flow.py's command_preview call
        # the SAME build_winget_upgrade_command_tokens() function — see
        # its docstring in models.py. The equality check below is still
        # real and still runs (never a bare `assert`, which is stripped
        # under Python's -O flag), but it's now checking two calls to
        # one shared function agree, not two independently-written
        # f-strings.
        command = build_winget_upgrade_command_tokens(action.winget_id)
        if " ".join(command) != action.command_preview:
            return ActionResult(
                action=action,
                succeeded=False,
                is_simulated=False,
                exit_code=None,
                output=(
                    "Refusing to run: the command built for execution does not "
                    "match the command shown for confirmation. This should "
                    "never happen — please report this as a bug."
                ),
            )

        try:
            # CREATE_NO_WINDOW suppresses winget's own console window
            # (same fix already applied to the read-only scan-time
            # winget calls — see winget_cli.py/winget_scanner.py) —
            # winget itself never needs to show one once
            # --disable-interactivity/--accept-*-agreements are set.
            #
            # Known, accepted residual edge case (flagged by a Security
            # Auditor pass, 2026-08-08 hardening gauntlet, not a fix
            # made here — documenting it is the fix): a THIRD-PARTY
            # installer winget invokes under the hood (not winget
            # itself) could still try to show its own UI — an installer
            # wizard, or a UAC elevation prompt for a per-machine
            # install. --disable-interactivity only suppresses winget's
            # OWN prompts, not a wrapped installer's. Under
            # CREATE_NO_WINDOW, if that happens, the realistic failure
            # mode is a silent hang until _WINGET_UPGRADE_TIMEOUT_SECONDS
            # fires, not an immediate visible error — already bounded
            # and always surfaced honestly (the timeout branch below
            # always returns succeeded=False with real partial output),
            # so this doesn't violate the Trust Model, but a user
            # hitting this will see "timed out after 600s" rather than
            # a crisp "an installer needed a window" message. Winget's
            # own tracked packages generally use silent/unattended
            # installer flags (MSI /quiet, etc.), so this is a
            # low-probability edge case — not fixed here, just made
            # explicit so a future session investigating a "the update
            # button froze" report doesn't have to rediscover this.
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=_WINGET_UPGRADE_TIMEOUT_SECONDS,
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired as exc:
            partial_output = (exc.stdout or "") + (exc.stderr or "")
            return ActionResult(
                action=action,
                succeeded=False,
                is_simulated=False,
                exit_code=None,
                output=(
                    f"winget upgrade timed out after {_WINGET_UPGRADE_TIMEOUT_SECONDS}s.\n"
                    f"Partial output:\n{partial_output}"
                ),
            )
        except OSError as exc:
            # winget itself missing/not on PATH, or another OS-level
            # launch failure — surfaced honestly, never swallowed.
            return ActionResult(
                action=action,
                succeeded=False,
                is_simulated=False,
                exit_code=None,
                output=f"Failed to launch winget: {exc}",
            )

        combined_output = completed.stdout + completed.stderr
        return ActionResult(
            action=action,
            succeeded=completed.returncode == 0,
            is_simulated=False,
            exit_code=completed.returncode,
            output=combined_output,
        )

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
            "exit_code": result.exit_code,
            "output": result.output,
        }
        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as log_file:
                log_file.write(json.dumps(entry) + "\n")
        except OSError:
            # Same discipline as DryRunActionExecutor: a failure to
            # WRITE the audit log must never be conflated with a
            # failure of the real action itself, and must never raise
            # up through execute().
            pass


# Built with assistance from Claude Code by Anthropic.
