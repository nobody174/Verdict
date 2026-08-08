#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Verdict Logic — ARCHITECTURE.md 3.5.

Maps a ComparisonRecord (verdict/comparison/engine.py's pure-logic output)
to one of four labels: Safe to Update / Proceed with Caution / Hold /
Dismissed. Rules-based for Phase 1 — no ML/inference.

Every verdict MUST carry a plain-English reason string. This is the
single non-negotiable rule of this module and of the product promise
("technical advisor, not blind updater") — CLAUDE.md and ARCHITECTURE.md
3.5 both call this out explicitly. A Verdict with an empty/missing reason
is a bug, not a stylistic gap; several tests below exist purely to lock
that in.

This module is pure logic, no I/O — same boundary discipline as the
Comparison Engine (ARCHITECTURE.md 3.4), for the same reason: it must be
exhaustively testable without mocking subprocess/filesystem calls.
"""

from __future__ import annotations

from verdict.models import (
    ComparisonRecord,
    DescriptionResult,
    DriverComparisonRecord,
    DriverVerdict,
    Verdict,
    VerdictLabel,
)

__all__ = [
    "Verdict",
    "VerdictLabel",
    "evaluate",
    "evaluate_all",
    "evaluate_driver",
    "evaluate_all_drivers",
]
"""Verdict/VerdictLabel are canonically defined in verdict/models.py
(alongside ComparisonRecord, which every Verdict carries a reference to
for UI drill-down) — re-exported here so `from verdict.verdict_logic
import Verdict` keeps working without callers needing to know the type
lives in models.py."""

_NO_DESCRIPTION_YET = DescriptionResult(text=None, source="unavailable")
"""Every Verdict built here gets this placeholder — resolving a real
description is I/O (a winget lookup, cached), which this module must
never perform per its own pure-logic contract (module docstring).
pipeline.py's run_full_scan replaces it with a real DescriptionResult
via dataclasses.replace() in a separate stage after evaluate_all."""


def _pin_reason(record: ComparisonRecord) -> str:
    """Builds the plain-English explanation for a pinned app. Names every
    pinning manifest — when pins conflict across projects, the reason
    says so explicitly rather than picking one and going quiet about the
    other (ARCHITECTURE.md 4's conflicting-pins QA case)."""
    if record.has_conflicting_pins:
        descriptions = ", ".join(
            f"{match.constraint} ({match.manifest_kind})" for match in record.pin_matches
        )
        return (
            f"Multiple projects pin {record.name} to different versions: "
            f"{descriptions}. Resolve the conflict in your project files before updating."
        )

    match = record.pin_matches[0]
    return (
        f"{record.name} is pinned to {match.constraint} by "
        f"{match.manifest_kind} ({match.manifest_path})."
    )


def evaluate(record: ComparisonRecord) -> Verdict:
    """Produces a Verdict for one ComparisonRecord.

    Rule order (first match wins), per ARCHITECTURE.md 3.5:
      1. No version source available      -> Dismissed ("can't verify"
         state per the Trust Model, ARCHITECTURE.md 4). This wins over
         EVERY other signal, including pin status — an app can be both
         unpinned-status-irrelevant and version-unverifiable, and
         claiming Hold in that case would wrongly imply we know there's
         something to hold back, when really we know nothing at all.
         (Regression note: an earlier draft of this function checked the
         pin first, which meant a pinned app with no version source
         reported "Hold: pinned to X" — a false claim of certainty about
         a version we never actually confirmed. Fixed by checking
         version-source availability first; see
         test_no_version_source_wins_over_pin_status.)
      2. Pinned by a project               -> Hold (pins always win over
         a "safe"-looking delta — a project depending on this version is
         a harder constraint than "no known reason not to update").
      3. Installed == latest (no update)  -> Dismissed (nothing to do).
      4. Update available, no pin:
         - unknown delta (source available, size unclassifiable)
                                           -> Proceed with Caution
         - major delta or high risk       -> Proceed with Caution
         - patch/minor delta, known risk  -> Safe to Update

    Every branch attaches ``comparison=record`` so the UI can show
    supporting detail (installed/latest versions, pin manifest paths)
    alongside the verdict without a second lookup.
    """
    if not record.version_source_available:
        return Verdict(
            app_name=record.name,
            label="Dismissed",
            reason=(
                f"No version source is available for {record.name} "
                "(it isn't tracked by winget, or the lookup couldn't be "
                "completed) — there's nothing to compare against, so no "
                "recommendation can be made."
            ),
            description=_NO_DESCRIPTION_YET,
            comparison=record,
        )

    if record.update_delta == "none":
        return Verdict(
            app_name=record.name,
            label="Dismissed",
            reason=f"{record.name} is already on the latest known version ({record.installed_version}).",
            description=_NO_DESCRIPTION_YET,
            comparison=record,
        )

    if record.is_pinned:
        return Verdict(
            app_name=record.name,
            label="Hold",
            reason=_pin_reason(record),
            description=_NO_DESCRIPTION_YET,
            comparison=record,
        )

    if record.update_delta == "unknown":
        # A version source is available (checked above) but the delta
        # couldn't be classified — e.g. a non-numeric version string.
        # Per the Trust Model this must not be silently treated as safe.
        return Verdict(
            app_name=record.name,
            label="Proceed with Caution",
            reason=(
                f"{record.name} has an update available ({record.installed_version} -> "
                f"{record.latest_version}), but the size of the change couldn't be "
                "determined automatically — review the release notes before updating."
            ),
            description=_NO_DESCRIPTION_YET,
            comparison=record,
        )

    if record.update_delta == "major" or record.breaking_change_risk == "high":
        return Verdict(
            app_name=record.name,
            label="Proceed with Caution",
            reason=(
                f"{record.name} has a major update available ({record.installed_version} -> "
                f"{record.latest_version}). Major version jumps can include breaking changes — "
                "review the release notes before updating."
            ),
            description=_NO_DESCRIPTION_YET,
            comparison=record,
        )

    # patch/minor delta, no pin, low/known risk.
    return Verdict(
        app_name=record.name,
        label="Safe to Update",
        reason=(
            f"{record.name} has a {record.update_delta} update available "
            f"({record.installed_version} -> {record.latest_version}) with no project "
            "pinning it to the current version and no known breaking-change risk."
        ),
        description=_NO_DESCRIPTION_YET,
        comparison=record,
    )


def evaluate_all(records: list[ComparisonRecord]) -> list[Verdict]:
    """Convenience batch wrapper — evaluates every record independently.
    No cross-record logic exists in Phase 1 (each app's verdict depends
    only on its own ComparisonRecord)."""
    return [evaluate(record) for record in records]


def evaluate_driver(record: DriverComparisonRecord) -> DriverVerdict:
    """Produces a DriverVerdict for one DriverComparisonRecord — Phase 2.

    Rule order (first match wins), deliberately simpler than evaluate()'s
    software rules since drivers have no Project Scanner pin concept:
      1. No version source available -> Dismissed. Currently this is
         EVERY driver's outcome, since only NoOpDriverVersionSource ships
         (see DRIVER_SOURCING.md) — that's the honest Phase 2 state, not
         a bug: no driver record can claim "Safe to Update" or "Hold"
         with zero real version data behind it. The reason string names
         this explicitly rather than presenting a generic "Dismissed"
         indistinguishable from "you're already up to date."
      2. Installed == latest -> Dismissed (nothing to do).
      3. Update available:
         - major delta, unknown delta, or breaking_change_risk == 'high'
           -> Proceed with Caution. Drivers get an extra caution note
           when is_signed is False or unknown, since an unsigned/
           unverifiable driver carries its own risk independent of
           version-delta size — a signed patch-level update and an
           unsigned patch-level update are not equally "safe."
         - otherwise (patch/minor, signed, non-high risk) -> Safe to
           Update.

    Every branch attaches ``comparison=record`` so the UI can show
    supporting detail, same pattern as evaluate().
    """
    if not record.version_source_available:
        return DriverVerdict(
            device_name=record.device_name,
            label="Dismissed",
            reason=(
                f"No version source is available for {record.device_name} "
                "(no vendor-native driver source is wired up yet — see "
                "DRIVER_SOURCING.md) — there's nothing to compare against, "
                "so no recommendation can be made."
            ),
            comparison=record,
        )

    if record.update_delta == "none":
        return DriverVerdict(
            device_name=record.device_name,
            label="Dismissed",
            reason=f"{record.device_name} is already on the latest known driver version ({record.installed_version}).",
            comparison=record,
        )

    signing_note = ""
    if record.is_signed is False:
        signing_note = " This driver is unsigned, which is an additional risk independent of the version change."
    elif record.is_signed is None:
        signing_note = " This driver's signing status couldn't be determined."

    if record.update_delta == "unknown":
        return DriverVerdict(
            device_name=record.device_name,
            label="Proceed with Caution",
            reason=(
                f"{record.device_name} has an update available ({record.installed_version} -> "
                f"{record.latest_version}), but the size of the change couldn't be "
                f"determined automatically — review before updating.{signing_note}"
            ),
            comparison=record,
        )

    if record.update_delta == "major" or record.breaking_change_risk == "high":
        return DriverVerdict(
            device_name=record.device_name,
            label="Proceed with Caution",
            reason=(
                f"{record.device_name} has a major driver update available "
                f"({record.installed_version} -> {record.latest_version}). Major driver "
                f"version jumps can affect device stability — review before "
                f"updating.{signing_note}"
            ),
            comparison=record,
        )

    if signing_note:
        # A driver whose signing status isn't a confirmed True still
        # doesn't get waved through as "Safe" even for a small delta —
        # unsigned/unknown-signing drivers are a distinct risk category
        # the version-delta heuristic alone doesn't capture.
        return DriverVerdict(
            device_name=record.device_name,
            label="Proceed with Caution",
            reason=(
                f"{record.device_name} has a {record.update_delta} driver update available "
                f"({record.installed_version} -> {record.latest_version}).{signing_note}"
            ),
            comparison=record,
        )

    return DriverVerdict(
        device_name=record.device_name,
        label="Safe to Update",
        reason=(
            f"{record.device_name} has a {record.update_delta} driver update available "
            f"({record.installed_version} -> {record.latest_version}), signed, with no "
            "known breaking-change risk."
        ),
        comparison=record,
    )


def evaluate_all_drivers(records: list[DriverComparisonRecord]) -> list[DriverVerdict]:
    """Convenience batch wrapper for the driver domain — same no-cross-
    record-logic contract as evaluate_all()."""
    return [evaluate_driver(record) for record in records]


# Built with assistance from Claude Code by Anthropic.
