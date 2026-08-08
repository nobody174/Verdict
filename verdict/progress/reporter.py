#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Live scan progress reporting — a terminal-style log plus a 0-100%
overall progress bar, per direct user request to see per-item detail
while a scan runs instead of a blank wait.

Design: a ProgressReporter is a thin, dependency-free callback wrapper
passed into pipeline.py's run_full_scan/run_driver_scan and down into
each stage. Each stage owns one fixed percentage "slice" of the overall
bar (STAGE_WEIGHTS below) — chosen over true per-item timing-based
percentages because most stages have no reliable way to estimate their
own duration in advance, and a fixed-weight approximation is honest
about being an approximation rather than pretending false precision.

This module has NO Flet dependency — it's pure orchestration/data, so
the same pipeline code stays testable headlessly (per the existing
convention of scanners/comparison/verdict_logic being pure or
I/O-only-not-UI). The UI layer (report_view.py) supplies the actual
on_log/on_progress callbacks that update the terminal view and progress
bar; this module only ever calls them, never renders anything itself.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

# Fixed stage weights for the software (Phase 1) pipeline. Sums to 100.
# Winget lookups get the largest share since it's genuinely the slowest
# stage in practice (one subprocess call per matched app, confirmed via
# manual testing on this project's real ~70-matched-app machine) — the
# other stages are comparatively fast local operations.
SOFTWARE_STAGE_WEIGHTS: dict[str, int] = {
    "Scanning installed software": 10,
    "Scanning project folders for version pins": 5,
    "Checking for available updates": 45,
    "Comparing versions": 5,
    "Evaluating verdicts": 5,
    # Added for the online description-lookup tier (UX_SPEC.md 4.1,
    # verdict/descriptions/library.py) — a per-app winget lookup similar
    # in cost/shape to "Checking for available updates" above, so given
    # a comparably real share of the bar rather than a token weight that
    # would make the bar jump unrealistically fast through real,
    # measurable per-app subprocess latency.
    "Looking up descriptions": 30,
}

# Driver (Phase 2) pipeline. No live version source ships yet
# (DRIVER_SOURCING.md — NoOpDriverVersionSource only), so that stage gets
# a smaller weight than its software equivalent; most of the real time is
# the WMI hardware enumeration itself.
DRIVER_STAGE_WEIGHTS: dict[str, int] = {
    "Scanning installed drivers": 50,
    "Checking for available driver updates": 20,
    "Comparing driver versions": 15,
    "Evaluating driver verdicts": 15,
}


@dataclass
class ProgressReporter:
    """Passed through the pipeline; each stage calls start_stage() once,
    then item()/log() any number of times per unit of work, then the
    reporter automatically caps that stage's contribution at its full
    weight when the next stage starts (or when done() is called for the
    last stage) — so a stage that reports fewer item() calls than
    expected still correctly reaches its full percentage slice rather
    than stalling short of it.
    """

    stage_weights: dict[str, int]
    on_log: Callable[[str], None] = field(default=lambda _: None)
    on_progress: Callable[[int], None] = field(default=lambda _: None)

    _completed_weight: int = field(default=0, init=False)
    _current_stage: str | None = field(default=None, init=False)
    _current_stage_weight: int = field(default=0, init=False)
    _current_stage_total_items: int = field(default=0, init=False)
    _current_stage_items_done: int = field(default=0, init=False)

    def start_stage(self, stage_name: str, total_items: int = 0) -> None:
        """Begins a new stage. total_items=0 means this stage has no
        natural per-item count (e.g. a single WMI query) — its bar
        contribution jumps straight to full weight on done_stage() rather
        than animating through item() calls."""
        self._finalize_current_stage()
        if stage_name not in self.stage_weights:
            raise ValueError(f"Unknown stage {stage_name!r} — not in stage_weights")
        self._current_stage = stage_name
        self._current_stage_weight = self.stage_weights[stage_name]
        self._current_stage_total_items = total_items
        self._current_stage_items_done = 0
        self.on_log(f"{stage_name}...")
        self._emit_progress()

    def item(self, description: str) -> None:
        """Reports one unit of work done within the current stage — per
        direct user request, this is per-item detail (one log line per
        app/driver checked), not a stage-level summary line."""
        self.on_log(f"  {description}")
        if self._current_stage_total_items > 0:
            self._current_stage_items_done = min(
                self._current_stage_items_done + 1, self._current_stage_total_items
            )
            self._emit_progress()

    def log(self, message: str) -> None:
        """A log line that isn't tied to per-item progress (e.g. a stage
        summary like 'Found 233 installed apps')."""
        self.on_log(message)

    def done(self) -> None:
        """Call once after the final stage completes — ensures the bar
        reaches exactly 100%, not 99% from accumulated rounding across
        stage weights that don't perfectly divide their item counts."""
        self._finalize_current_stage()
        self.on_progress(100)
        self.on_log("Done.")

    def _finalize_current_stage(self) -> None:
        if self._current_stage is not None:
            self._completed_weight += self._current_stage_weight
        self._current_stage = None

    def _emit_progress(self) -> None:
        stage_fraction = (
            self._current_stage_items_done / self._current_stage_total_items
            if self._current_stage_total_items > 0
            else 0.0
        )
        current_contribution = int(self._current_stage_weight * stage_fraction)
        overall = min(self._completed_weight + current_contribution, 100)
        self.on_progress(overall)


def null_reporter(stage_weights: dict[str, int]) -> ProgressReporter:
    """A reporter whose callbacks do nothing — for callers (tests, the
    original synchronous pipeline calls) that don't want live progress
    plumbing. Keeps start_stage/item/log/done call sites unconditional
    in pipeline.py rather than littering it with 'if reporter is not
    None' checks at every step."""
    return ProgressReporter(stage_weights=stage_weights)


# Built with assistance from Claude Code by Anthropic.
