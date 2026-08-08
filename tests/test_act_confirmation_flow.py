#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the Phase 3 confirmation flow.

Per TEAM.md's "no bulk update all" minimum bar, this attacks the one
thing that must never be possible: building an action for a verdict that
doesn't actually represent an available, unblocked update (Hold,
Dismissed), and confirms the command preview shown to a user is exactly
what would run — never hidden, never approximated.
"""

from __future__ import annotations

import pytest

from verdict.act.confirmation_flow import NotAnUpdateCandidateError, build_action_for_verdict
from verdict.models import ComparisonRecord, DescriptionResult, PinMatch, Verdict


def _record(
    name: str = "Some App",
    winget_id: str | None = "Vendor.App",
    installed_version: str | None = "1.0.0",
    latest_version: str | None = "1.1.0",
    version_source_available: bool = True,
    is_pinned: bool = False,
    pin_matches: tuple[PinMatch, ...] = (),
) -> ComparisonRecord:
    return ComparisonRecord(
        name=name,
        installed_version=installed_version,
        install_path=None,
        display_icon=None,
        winget_id=winget_id,
        latest_version=latest_version,
        version_source_available=version_source_available,
        is_pinned=is_pinned,
        pin_matches=pin_matches,
        has_conflicting_pins=False,
        breaking_change_risk="low",
        update_delta="minor",
    )


def _verdict(label: str, record: ComparisonRecord | None = None) -> Verdict:
    record = record or _record()
    return Verdict(
        app_name=record.name,
        label=label,
        reason="Some reason.",
        description=DescriptionResult(text=None, source="unavailable"),
        comparison=record,
    )


def test_safe_to_update_verdict_builds_a_valid_action() -> None:
    verdict = _verdict("Safe to Update")
    action = build_action_for_verdict(verdict)

    assert action.target_name == "Some App"
    assert action.winget_id == "Vendor.App"
    assert action.installed_version == "1.0.0"
    assert action.target_version == "1.1.0"
    assert action.kind == "software_update"


def test_proceed_with_caution_verdict_builds_a_valid_action() -> None:
    verdict = _verdict("Proceed with Caution")
    action = build_action_for_verdict(verdict)
    assert action.target_name == "Some App"


def test_command_preview_shows_the_exact_command_that_would_run() -> None:
    """Per PHASE3_WRITE_PATH_DESIGN.md Section 4, the confirmation dialog
    must show the exact command — never a summary, never hidden. Must
    include --disable-interactivity/--accept-*-agreements since those
    are required for the real executor's unattended call to actually
    work (confirmed via `winget upgrade --help`) — a preview omitting
    them would show the user something other than what really runs."""
    verdict = _verdict("Safe to Update")
    action = build_action_for_verdict(verdict)
    assert action.command_preview == (
        "winget upgrade --id Vendor.App --exact "
        "--disable-interactivity --accept-package-agreements --accept-source-agreements"
    )


def test_hold_verdict_raises_not_an_update_candidate() -> None:
    """A Hold verdict exists specifically to prevent an update from being
    offered — building an action for one would directly contradict the
    verdict just shown to the user. Must raise loudly, not silently
    no-op or build a bogus action."""
    record = _record(
        is_pinned=True,
        pin_matches=(PinMatch("==1.0.0", "/proj/requirements.txt", "requirements.txt"),),
    )
    verdict = _verdict("Hold", record)
    with pytest.raises(NotAnUpdateCandidateError):
        build_action_for_verdict(verdict)


def test_dismissed_verdict_raises_not_an_update_candidate() -> None:
    record = _record(version_source_available=False, latest_version=None)
    verdict = _verdict("Dismissed", record)
    with pytest.raises(NotAnUpdateCandidateError):
        build_action_for_verdict(verdict)


def test_missing_winget_id_raises_even_for_a_safe_to_update_label() -> None:
    """Defensive: a ComparisonRecord with no winget_id should never
    reach 'Safe to Update' in practice (Verdict Logic would have made it
    Dismissed), but this function must not assume that invariant holds
    upstream — it independently verifies there's a real command to run."""
    record = _record(winget_id=None)
    verdict = _verdict("Safe to Update", record)
    with pytest.raises(NotAnUpdateCandidateError):
        build_action_for_verdict(verdict)


def test_no_function_in_this_module_accepts_a_list_of_verdicts() -> None:
    """Enforces the 'no bulk update all' rule at the API surface: there
    must be no batch/bulk entry point anywhere in confirmation_flow.py
    that could route around per-item confirmation."""
    import inspect

    from verdict.act import confirmation_flow

    for name, func in inspect.getmembers(confirmation_flow, inspect.isfunction):
        if func.__module__ != confirmation_flow.__name__:
            continue
        signature = inspect.signature(func)
        for param in signature.parameters.values():
            annotation = str(param.annotation)
            assert "list" not in annotation.lower(), (
                f"{name} accepts a list-typed parameter ({param.name}: "
                f"{annotation}) — this would allow routing around the "
                f"no-bulk-update-all rule."
            )


# Built with assistance from Claude Code by Anthropic.
