#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Data shapes for the Phase 3 Act scaffold — see PHASE3_WRITE_PATH_DESIGN.md.

These mirror the shape a real executor would need, per that document's
Section 6, so the confirmation-flow and logging code can be built and
tested against a real interface today, with a live executor swapped in
later without changing any other module — same principle as
VersionSource/DriverVersionSource elsewhere in this codebase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

ActionKind = Literal["software_update"]
"""Only 'software_update' exists in this pass. 'driver_update' and
'firmware_update' are deliberately not modeled yet — per
PHASE3_WRITE_PATH_DESIGN.md Section 2, those are a separate, later
Security review, not something to scaffold ahead of that decision."""


@dataclass(frozen=True, slots=True)
class UpdateAction:
    """One proposed write-path action, always originating from a single
    Verdict — there is no bulk/multi-item constructor anywhere in this
    module, enforcing the "no bulk update all" hard rule at the type
    level, not just as a UI convention.
    """

    kind: ActionKind
    target_name: str
    """The app or driver name this action would affect, e.g. 'CCleaner 7'."""
    winget_id: str | None
    """The winget package id this action would upgrade, for
    kind='software_update'. Always present for the only ActionKind that
    currently exists."""
    installed_version: str | None
    target_version: str | None
    command_preview: str
    """The exact command line that would run in a real executor, shown
    verbatim in the confirmation dialog per PHASE3_WRITE_PATH_DESIGN.md
    Section 4 — e.g. 'winget upgrade --id Piriform.CCleaner --exact'.
    Never hidden from the user."""


@dataclass(frozen=True, slots=True)
class ActionResult:
    """Result of executing (or, in this pass, simulating) an UpdateAction.

    Shape is deliberately identical to what a real executor's result
    would look like — success/failure must never be ambiguous, per the
    Trust Model applied to the Act phase: a failed or simulated action
    must never be presented as if it genuinely succeeded.
    """

    action: UpdateAction
    succeeded: bool
    is_simulated: bool
    """True for every result produced by DryRunActionExecutor. A UI
    consuming this MUST show is_simulated results distinctly — e.g. a
    'Simulated only — no changes were made' banner — never blend them
    visually with a real completed action."""
    exit_code: int | None
    output: str
    """Human-readable detail — for the dry-run executor, a description
    of what would have run; for a real executor, the actual subprocess
    output."""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# Built with assistance from Claude Code by Anthropic.
