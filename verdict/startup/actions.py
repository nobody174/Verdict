#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Data shapes for a startup-entry toggle action — UX_SPEC.md 5.

Parallel to, but deliberately not reusing, verdict/act/models.py's
UpdateAction/ActionResult: that module's ActionKind is a closed
Literal["software_update"] not designed for extension, and its fields
(winget_id, target_version) don't fit "disable this startup entry" at
all. This module follows the same *shape* (a single-item action, a
human-readable command_preview shown verbatim before confirmation, a
result type that can never be confused with success) since that shape
is sound, without importing types that don't apply here.

Unlike verdict/act/ (Phase 3, gated behind Security sign-off,
DryRunActionExecutor is the only executor that exists), Startup
Manager's executor is real from the start — UX_SPEC.md 5 explicitly
classifies disabling a startup entry as reversible/low-risk, not
needing the Phase 3 Act-phase gate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from verdict.models import StartupEntry


@dataclass(frozen=True, slots=True)
class StartupAction:
    """One proposed enable/disable action for a single StartupEntry —
    no bulk constructor exists anywhere in this module, enforcing
    per-item confirmation at the type level, same discipline as
    verdict.act.models.UpdateAction."""

    entry: StartupEntry
    new_enabled_state: bool
    command_preview: str
    """Human-readable summary of exactly what will change, shown
    verbatim in the confirmation UI — never hidden or summarized away."""


@dataclass(frozen=True, slots=True)
class StartupActionResult:
    action: StartupAction
    succeeded: bool
    error: str | None = None
    """Set when succeeded is False — an honest reason, never a silent
    failure. None when succeeded is True."""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def build_action(entry: StartupEntry, new_enabled_state: bool) -> StartupAction:
    """The one entry point for constructing a StartupAction — mirrors
    verdict.act.confirmation_flow.build_action_for_verdict's role as a
    single choke point, so a command_preview is never hand-assembled
    ad hoc at a UI call site."""
    verb = "Enable" if new_enabled_state else "Disable"
    return StartupAction(
        entry=entry,
        new_enabled_state=new_enabled_state,
        command_preview=f"{verb} startup entry '{entry.name}' ({entry.source})",
    )


# Built with assistance from Claude Code by Anthropic.
