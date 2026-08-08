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


_MAX_WINGET_ID_LENGTH = 256
"""Real winget_id values confirmed via this project's own scan data
are short (the longest observed on a real 190-package machine was 85
characters, a verbose MSIX package identifier) — 256 is a generous
bound that comfortably fits every real shape seen, while still
rejecting an implausibly long string a malformed `winget list` row
could theoretically produce."""


_ALLOWED_WINGET_ID_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-\\+"
)
"""An ALLOWLIST, not a blocklist — deliberately switched from "reject
known-bad characters" (a real Devil's Advocate pass, 2026-08-08, found
this kept missing real dangerous characters one at a time: DEL, RTL
override, zero-width space, then non-breaking space and Unicode line
separators even after the first fix) to "accept only known-safe
characters," which can't have the same class of gap. Confirmed against
this project's own real winget scan data (190 real packages) that
every single real winget_id fits: plain alphanumerics, dots, dashes,
underscores, backslashes (MSIX-style ids), and a literal `+` (real,
confirmed examples: "Microsoft.VCRedist.2015+.x64",
"Notepad++.Notepad++" — an earlier draft of this allowlist omitted `+`
and would have wrongly rejected 3/190 real packages on this machine)."""


def _is_disallowed_character(ch: str) -> bool:
    """True for any character build_winget_upgrade_command_tokens
    should refuse to accept as part of a winget_id. See
    _ALLOWED_WINGET_ID_CHARACTERS's docstring for why this is an
    allowlist rather than an ever-expanding blocklist."""
    return ch not in _ALLOWED_WINGET_ID_CHARACTERS


class MalformedWingetIdError(ValueError):
    """Raised when a winget_id fails the sanity check in
    build_winget_upgrade_command_tokens — see that function's docstring
    for why this exists even though it's not a currently-exploitable
    injection path (winget_id always originates from local `winget
    list` output, never from network/attacker-controlled data —
    confirmed via a real Security Auditor pass, 2026-08-08 hardening
    gauntlet)."""


def build_winget_upgrade_command_tokens(winget_id: str) -> list[str]:
    """The single source of truth for the exact `winget upgrade`
    argv — used by BOTH confirmation_flow.py (to build the
    command_preview string the user sees and confirms) AND
    action_executor.py's RealActionExecutor (to build the real
    subprocess argv that actually runs).

    Extracted 2026-08-08 (hardening gauntlet, Project Reviewer
    finding): before this, the two call sites independently formatted
    the same command as separate f-strings, compared only after the
    fact via string equality — correct in practice (confirmed by
    tests), but a fragility-by-convention rather than a structural
    guarantee. Now there is exactly one place this command is ever
    assembled; "what the user confirmed" and "what actually runs" are
    the same Python list, not two independently-formatted strings that
    happen to agree.

    --disable-interactivity, --accept-package-agreements, and
    --accept-source-agreements are required for a real, unattended
    `winget upgrade` call — confirmed via `winget upgrade --help`
    during Phase 3 Security review (2026-08-08): without them, winget
    can block on an interactive license-agreement prompt, which is
    exactly the "hangs" failure mode the sign-off's explicit-timeout
    requirement exists to guard against.

    Rejects a winget_id containing control characters (\\n, \\r, DEL,
    or any other non-printable/control-adjacent character) or exceeding
    a sane length bound — added 2026-08-08 per a Security Auditor
    finding during the hardening gauntlet, then TIGHTENED the same day
    per a Devil's Advocate pass that tested the original version
    directly and found it incomplete against its own stated threat
    model: `ord(ch) < 32` alone accepted DEL (`\\x7F`, a real ASCII
    control character the check missed), Unicode format/control-
    adjacent characters (RTL override U+202E, zero-width space U+200B,
    line separator U+2028), and had no length bound at all — a real
    5-million-character string was accepted and would have been
    rendered into a fixed-width confirmation dialog, a genuine (if
    minor) DoS-shaped gap the original docstring claimed to guard
    against but didn't.

    subprocess.run is already called with a list argv and shell=False
    (confirmed by direct code reading, not assumed), so none of this
    was ever a real shell-injection path — winget_id originates from
    parsing this machine's own local `winget list` output
    (verdict/scanner/winget_scanner.py), not from network or user-typed
    input. But `_parse_table`'s fixed-column string slicing is
    explicitly documented as fragile against unusual real-world output
    shapes, so this defensive check exists as cheap insurance against a
    bizarrely-formatted winget row — worst case without it would only
    be winget itself failing to resolve a garbage id (winget validates
    ids against its own manifest index) or a visually broken dialog,
    never code execution, but rejecting it explicitly here is both
    cheaper and more honest than relying on that downstream behavior.
    """
    if len(winget_id) > _MAX_WINGET_ID_LENGTH:
        raise MalformedWingetIdError(
            f"winget_id is implausibly long ({len(winget_id)} chars, max "
            f"{_MAX_WINGET_ID_LENGTH}) and was rejected."
        )
    if any(_is_disallowed_character(ch) for ch in winget_id):
        raise MalformedWingetIdError(
            f"winget_id contains a disallowed character and was rejected: {winget_id!r}"
        )

    return [
        "winget",
        "upgrade",
        "--id",
        winget_id,
        "--exact",
        "--disable-interactivity",
        "--accept-package-agreements",
        "--accept-source-agreements",
    ]


# Built with assistance from Claude Code by Anthropic.
