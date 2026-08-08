#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the Verdict Logic.

The single non-negotiable rule (CLAUDE.md, ARCHITECTURE.md 3.5): every
Verdict must carry a non-empty, plain-English reason. Several tests below
exist purely to lock that in across every code path, not just the happy
path. The rest attack rule-ordering edge cases — what happens when a pin
AND an update both apply, when the version source is missing AND there's
a pin, etc. — to make sure the "first match wins" ordering documented in
verdict_logic.py actually holds.
"""

from __future__ import annotations

import pytest

from verdict.models import ComparisonRecord, PinMatch
from verdict.verdict_logic import evaluate, evaluate_all


def _record(
    name: str = "Tool",
    installed_version: str | None = "1.0.0",
    winget_id: str | None = "Vendor.Tool",
    latest_version: str | None = None,
    version_source_available: bool = False,
    is_pinned: bool = False,
    pin_matches: tuple[PinMatch, ...] = (),
    has_conflicting_pins: bool = False,
    breaking_change_risk: str = "unknown",
    update_delta: str = "unknown",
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
        has_conflicting_pins=has_conflicting_pins,
        breaking_change_risk=breaking_change_risk,
        update_delta=update_delta,
    )


def _pin(constraint: str, manifest_kind: str = "requirements.txt", manifest_path: str = "C:/p/requirements.txt") -> PinMatch:
    return PinMatch(constraint=constraint, manifest_path=manifest_path, manifest_kind=manifest_kind)


# ---------------------------------------------------------------------
# The one non-negotiable rule: every verdict has a real reason.
# ---------------------------------------------------------------------

_ALL_SCENARIOS = [
    _record(is_pinned=True, pin_matches=(_pin("==1.0.0"),)),
    _record(version_source_available=False),
    _record(version_source_available=True, latest_version="1.0.0", update_delta="none"),
    _record(version_source_available=True, latest_version="9.9.9", update_delta="unknown"),
    _record(version_source_available=True, latest_version="2.0.0", update_delta="major", breaking_change_risk="high"),
    _record(version_source_available=True, latest_version="1.1.0", update_delta="minor", breaking_change_risk="medium"),
    _record(version_source_available=True, latest_version="1.0.1", update_delta="patch", breaking_change_risk="low"),
]


@pytest.mark.parametrize("record", _ALL_SCENARIOS)
def test_every_verdict_has_a_non_empty_reason(record: ComparisonRecord) -> None:
    verdict = evaluate(record)
    assert verdict.reason is not None
    assert verdict.reason.strip() != ""
    assert len(verdict.reason) > 10, "a real explanation, not a placeholder stub"


@pytest.mark.parametrize("record", _ALL_SCENARIOS)
def test_reason_mentions_the_app_name(record: ComparisonRecord) -> None:
    """A reason string that doesn't even name the app it's about isn't a
    real explanation — this would be a red flag for a copy-paste /
    templating bug."""
    verdict = evaluate(record)
    assert record.name in verdict.reason


# ---------------------------------------------------------------------
# Rule 1: pinned apps are always Hold, regardless of anything else.
# ---------------------------------------------------------------------


def test_pinned_app_is_held_even_with_an_available_safe_update() -> None:
    record = _record(
        is_pinned=True,
        pin_matches=(_pin("==1.0.0"),),
        version_source_available=True,
        latest_version="1.0.1",
        update_delta="patch",
        breaking_change_risk="low",
    )
    verdict = evaluate(record)
    assert verdict.label == "Hold"
    assert "1.0.0" in verdict.reason


def test_pinned_app_reason_names_the_manifest() -> None:
    record = _record(
        is_pinned=True,
        pin_matches=(_pin("==2.0.1", manifest_kind="requirements.txt", manifest_path="C:/proj/requirements.txt"),),
        version_source_available=True,
        latest_version="2.1.0",
        update_delta="minor",
        breaking_change_risk="medium",
    )
    verdict = evaluate(record)
    assert verdict.label == "Hold"
    assert "requirements.txt" in verdict.reason
    assert "C:/proj/requirements.txt" in verdict.reason


def test_conflicting_pins_reason_names_both_constraints() -> None:
    record = _record(
        is_pinned=True,
        has_conflicting_pins=True,
        pin_matches=(
            _pin("==2.20.0", manifest_kind="requirements.txt"),
            _pin("==2.31.0", manifest_kind="pyproject.toml"),
        ),
        version_source_available=True,
        latest_version="2.31.0",
        update_delta="minor",
        breaking_change_risk="medium",
    )
    verdict = evaluate(record)
    assert verdict.label == "Hold"
    assert "==2.20.0" in verdict.reason
    assert "==2.31.0" in verdict.reason
    assert "requirements.txt" in verdict.reason
    assert "pyproject.toml" in verdict.reason


# ---------------------------------------------------------------------
# Rule 2: no version source -> Dismissed, explicit "unknown" framing.
# ---------------------------------------------------------------------


def test_no_version_source_is_dismissed_not_silently_assumed_safe() -> None:
    """Per the Trust Model, an app winget doesn't track must never be
    presented with the same confidence as a verified 'Safe to Update' —
    Dismissed with an explicit reason is correct; 'Safe to Update' would
    be a Trust Model violation."""
    record = _record(version_source_available=False)
    verdict = evaluate(record)
    assert verdict.label == "Dismissed"
    assert verdict.label != "Safe to Update"
    assert "no version source" in verdict.reason.lower() or "not" in verdict.reason.lower()


def test_no_version_source_beats_no_pin_state() -> None:
    """An unpinned app with no version source is Dismissed (nothing to
    compare), not accidentally routed into the 'Safe to Update' path by
    falling through unhandled."""
    record = _record(is_pinned=False, version_source_available=False)
    verdict = evaluate(record)
    assert verdict.label == "Dismissed"


def test_no_version_source_wins_over_pin_status() -> None:
    """Regression test: an app that is BOTH pinned AND has no available
    version source must resolve to Dismissed, not Hold. An earlier draft
    of evaluate() checked the pin first, which meant a pinned app with no
    confirmed version data reported 'Hold: pinned to X' — a false claim
    of certainty about a comparison that was never actually made (there
    was no latest_version to compare against at all). No version source
    outranks pin status, since Hold implies 'we know there's an update
    to hold back,' which isn't true here."""
    record = _record(
        is_pinned=True,
        pin_matches=(_pin("==1.0.0"),),
        version_source_available=False,
        latest_version=None,
    )
    verdict = evaluate(record)
    assert verdict.label == "Dismissed"


# ---------------------------------------------------------------------
# Rule 3: installed == latest -> Dismissed.
# ---------------------------------------------------------------------


def test_up_to_date_app_is_dismissed() -> None:
    record = _record(
        version_source_available=True,
        installed_version="7.10.0",
        latest_version="7.10.0",
        update_delta="none",
        breaking_change_risk="low",
    )
    verdict = evaluate(record)
    assert verdict.label == "Dismissed"
    assert "7.10.0" in verdict.reason


# ---------------------------------------------------------------------
# Rule 4: update available, no pin.
# ---------------------------------------------------------------------


def test_patch_update_with_no_pin_is_safe_to_update() -> None:
    record = _record(
        version_source_available=True,
        installed_version="1.2.3",
        latest_version="1.2.4",
        update_delta="patch",
        breaking_change_risk="low",
    )
    verdict = evaluate(record)
    assert verdict.label == "Safe to Update"


def test_minor_update_with_no_pin_is_safe_to_update() -> None:
    record = _record(
        version_source_available=True,
        installed_version="1.2.3",
        latest_version="1.3.0",
        update_delta="minor",
        breaking_change_risk="medium",
    )
    verdict = evaluate(record)
    assert verdict.label == "Safe to Update"


def test_major_update_with_no_pin_is_proceed_with_caution() -> None:
    record = _record(
        version_source_available=True,
        installed_version="1.9.9",
        latest_version="2.0.0",
        update_delta="major",
        breaking_change_risk="high",
    )
    verdict = evaluate(record)
    assert verdict.label == "Proceed with Caution"
    assert "1.9.9" in verdict.reason
    assert "2.0.0" in verdict.reason


def test_unknown_delta_with_available_source_is_caution_not_safe() -> None:
    """A version source confirmed an update exists, but the delta size
    couldn't be classified (e.g. non-numeric version string) — this must
    not default to 'Safe to Update', since that would fabricate
    confidence the data doesn't support."""
    record = _record(
        version_source_available=True,
        installed_version="Rolling",
        latest_version="Latest",
        update_delta="unknown",
        breaking_change_risk="unknown",
    )
    verdict = evaluate(record)
    assert verdict.label == "Proceed with Caution"
    assert verdict.label != "Safe to Update"


def test_high_risk_forces_caution_even_if_delta_says_patch() -> None:
    """Defensive test: breaking_change_risk is treated as authoritative
    alongside update_delta — a record claiming a non-major delta but a
    'high' risk should still not be waved through as safe. ('medium' risk
    alone does not force caution — that's the expected outcome for an
    ordinary minor bump, see test_minor_update_with_no_pin_is_safe_to_update.)
    """
    record = _record(
        version_source_available=True,
        installed_version="1.0.0",
        latest_version="1.0.1",
        update_delta="patch",
        breaking_change_risk="high",
    )
    verdict = evaluate(record)
    assert verdict.label == "Proceed with Caution"


# ---------------------------------------------------------------------
# evaluate_all batching
# ---------------------------------------------------------------------


def test_evaluate_all_processes_each_record_independently() -> None:
    records = [
        _record(
            name="AppA",
            is_pinned=True,
            pin_matches=(_pin("==1.0.0"),),
            version_source_available=True,
            latest_version="1.0.1",
            update_delta="patch",
            breaking_change_risk="low",
        ),
        _record(
            name="AppB",
            version_source_available=True,
            installed_version="1.0.0",
            latest_version="1.0.0",
            update_delta="none",
        ),
    ]
    verdicts = evaluate_all(records)
    by_name = {v.app_name: v for v in verdicts}

    assert by_name["AppA"].label == "Hold"
    assert by_name["AppB"].label == "Dismissed"


def test_evaluate_all_empty_input_returns_empty_output() -> None:
    assert evaluate_all([]) == []


# Built with assistance from Claude Code by Anthropic.
