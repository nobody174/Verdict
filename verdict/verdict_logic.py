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

from verdict.models import ComparisonRecord, Verdict, VerdictLabel

__all__ = ["Verdict", "VerdictLabel", "evaluate", "evaluate_all"]
"""Verdict/VerdictLabel are canonically defined in verdict/models.py
(alongside ComparisonRecord, which every Verdict carries a reference to
for UI drill-down) — re-exported here so `from verdict.verdict_logic
import Verdict` keeps working without callers needing to know the type
lives in models.py."""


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
      1. Pinned by a project              -> Hold (pins always win — a
         project depending on this version is a harder constraint than
         "no known reason not to update").
      2. No version source available      -> Dismissed ("no version
         source available" state per the Trust Model, ARCHITECTURE.md 4 —
         this is an absence of information, not a positive verdict, but
         it's surfaced as Dismissed so it doesn't clutter an "action
         needed" view; the reason string makes the absence explicit).
      3. Installed == latest (no update)  -> Dismissed (nothing to do).
      4. Update available, no pin:
         - major delta or unknown risk    -> Proceed with Caution
         - patch/minor delta, known risk  -> Safe to Update

    Every branch attaches ``comparison=record`` so the UI can show
    supporting detail (installed/latest versions, pin manifest paths)
    alongside the verdict without a second lookup.
    """
    if record.is_pinned:
        return Verdict(
            app_name=record.name, label="Hold", reason=_pin_reason(record), comparison=record
        )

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
            comparison=record,
        )

    if record.update_delta == "none":
        return Verdict(
            app_name=record.name,
            label="Dismissed",
            reason=f"{record.name} is already on the latest known version ({record.installed_version}).",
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
        comparison=record,
    )


def evaluate_all(records: list[ComparisonRecord]) -> list[Verdict]:
    """Convenience batch wrapper — evaluates every record independently.
    No cross-record logic exists in Phase 1 (each app's verdict depends
    only on its own ComparisonRecord)."""
    return [evaluate(record) for record in records]


# Built with assistance from Claude Code by Anthropic.
