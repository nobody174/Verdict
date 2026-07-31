#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for ProgressReporter.

Key behaviors to lock in: percentage never exceeds 100, a stage with no
item() calls still reaches its full weight when the next stage starts,
done() always lands on exactly 100 regardless of rounding across stages,
and an unknown stage name fails loudly rather than silently doing
nothing (a typo'd stage name should be a test failure, not a silently
stuck progress bar in production).
"""

from __future__ import annotations

import pytest

from verdict.progress.reporter import ProgressReporter

_WEIGHTS = {"Stage A": 40, "Stage B": 60}


def _reporter() -> tuple[ProgressReporter, list[str], list[int]]:
    logs: list[str] = []
    progress: list[int] = []
    reporter = ProgressReporter(
        stage_weights=_WEIGHTS,
        on_log=logs.append,
        on_progress=progress.append,
    )
    return reporter, logs, progress


class TestStartStage:
    def test_unknown_stage_name_raises(self) -> None:
        reporter, _, _ = _reporter()
        with pytest.raises(ValueError):
            reporter.start_stage("Not A Real Stage")

    def test_starting_a_stage_logs_its_name(self) -> None:
        reporter, logs, _ = _reporter()
        reporter.start_stage("Stage A")
        assert any("Stage A" in line for line in logs)


class TestItemProgress:
    def test_items_advance_progress_within_stage_weight(self) -> None:
        reporter, _, progress = _reporter()
        reporter.start_stage("Stage A", total_items=4)
        reporter.item("first")
        reporter.item("second")
        # 2 of 4 items in a 40-weight stage = 20% overall
        assert progress[-1] == 20

    def test_progress_never_exceeds_stage_weight_even_with_extra_items(self) -> None:
        """More item() calls than total_items were declared for must not
        push the stage's contribution past its own weight — caps rather
        than overshoots."""
        reporter, _, progress = _reporter()
        reporter.start_stage("Stage A", total_items=2)
        reporter.item("one")
        reporter.item("two")
        reporter.item("three — more than declared")
        assert progress[-1] <= 40

    def test_stage_with_no_total_items_does_not_advance_via_item_calls(self) -> None:
        """total_items=0 means 'no natural per-item count' — item() calls
        still log, but must not fabricate stage-internal progress."""
        reporter, _, progress = _reporter()
        reporter.start_stage("Stage A", total_items=0)
        before = progress[-1]
        reporter.item("something")
        assert progress[-1] == before


class TestStageTransitions:
    def test_incomplete_stage_still_reaches_full_weight_on_next_stage_start(self) -> None:
        """A stage that reports fewer item() calls than its declared
        total (e.g. it under-counted, or some items were skipped) must
        not permanently stall short of its slice — starting the next
        stage finalizes the previous one at full weight."""
        reporter, _, progress = _reporter()
        reporter.start_stage("Stage A", total_items=10)
        reporter.item("only one of ten")
        assert progress[-1] == 4  # 1/10 of 40

        reporter.start_stage("Stage B", total_items=1)
        # Stage A's full 40 weight must now be "banked" even though only
        # 1 of 10 items were ever reported.
        assert progress[-1] == 40

    def test_progress_is_monotonically_non_decreasing_across_a_full_run(self) -> None:
        reporter, _, progress = _reporter()
        reporter.start_stage("Stage A", total_items=2)
        reporter.item("a1")
        reporter.item("a2")
        reporter.start_stage("Stage B", total_items=2)
        reporter.item("b1")
        reporter.item("b2")
        reporter.done()

        assert progress == sorted(progress)


class TestDone:
    def test_done_always_reaches_exactly_100(self) -> None:
        """Stage weights that don't perfectly divide their item counts
        must not leave the bar short (e.g. at 99) — done() is the
        explicit guarantee of reaching 100."""
        reporter, _, progress = _reporter()
        reporter.start_stage("Stage A", total_items=3)
        reporter.item("a1")
        reporter.item("a2")
        reporter.item("a3")
        reporter.start_stage("Stage B", total_items=7)
        for i in range(7):
            reporter.item(f"b{i}")
        reporter.done()

        assert progress[-1] == 100

    def test_done_logs_a_completion_message(self) -> None:
        reporter, logs, _ = _reporter()
        reporter.start_stage("Stage A")
        reporter.done()
        assert any("done" in line.lower() for line in logs)


class TestNullReporterUsability:
    def test_null_reporter_callbacks_are_safe_to_call_with_no_listener(self) -> None:
        """Confirms the default no-op callbacks don't raise when no
        on_log/on_progress was supplied — this is what lets
        pipeline.py's call sites stay unconditional."""
        from verdict.progress.reporter import null_reporter

        reporter = null_reporter(_WEIGHTS)
        reporter.start_stage("Stage A", total_items=1)
        reporter.item("x")
        reporter.done()  # must not raise


# Built with assistance from Claude Code by Anthropic.
