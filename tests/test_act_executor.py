#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for DryRunActionExecutor.

Per PHASE3_WRITE_PATH_DESIGN.md, this executor must NEVER perform a real
system-modifying action — these tests attack that boundary directly by
asserting no subprocess/install-shaped call happens, that every result
is explicitly marked simulated, and that audit logging failures don't
propagate as if the (simulated) action itself failed.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from verdict.act.action_executor import DryRunActionExecutor
from verdict.act.models import UpdateAction


def _action(target_name: str = "CCleaner 7", winget_id: str = "Piriform.CCleaner") -> UpdateAction:
    return UpdateAction(
        kind="software_update",
        target_name=target_name,
        winget_id=winget_id,
        installed_version="7.9.0",
        target_version="7.10.0",
        command_preview=f"winget upgrade --id {winget_id} --exact",
    )


def test_dry_run_never_calls_subprocess(tmp_path: Path) -> None:
    """Core safety guarantee: the dry-run executor must never shell out
    to anything at all, regardless of what the action describes."""
    with patch("subprocess.run") as mock_run:
        executor = DryRunActionExecutor(log_path=tmp_path / "act_log.jsonl")
        executor.execute(_action())
        mock_run.assert_not_called()


def test_dry_run_result_is_marked_simulated(tmp_path: Path) -> None:
    executor = DryRunActionExecutor(log_path=tmp_path / "act_log.jsonl")
    result = executor.execute(_action())

    assert result.is_simulated is True
    assert result.succeeded is True
    assert "DRY RUN" in result.output
    assert "No changes were made" in result.output


def test_dry_run_never_reports_real_success_without_simulated_flag(tmp_path: Path) -> None:
    """A UI must be able to tell simulated results apart from a real
    executor's results purely from is_simulated — this locks that field
    in as always True for this executor, never accidentally omitted."""
    executor = DryRunActionExecutor(log_path=tmp_path / "act_log.jsonl")
    for _ in range(5):
        result = executor.execute(_action())
        assert result.is_simulated is True


def test_dry_run_writes_an_append_only_audit_log_entry(tmp_path: Path) -> None:
    log_path = tmp_path / "act_log.jsonl"
    executor = DryRunActionExecutor(log_path=log_path)
    executor.execute(_action(target_name="CCleaner 7", winget_id="Piriform.CCleaner"))

    assert log_path.exists()
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["target_name"] == "CCleaner 7"
    assert entry["winget_id"] == "Piriform.CCleaner"
    assert entry["is_simulated"] is True
    assert entry["command_preview"] == "winget upgrade --id Piriform.CCleaner --exact"


def test_dry_run_log_is_append_only_across_multiple_actions(tmp_path: Path) -> None:
    """Confirms prior entries survive a second execute() call — an
    append-only audit trail, not an overwritten single-entry file."""
    log_path = tmp_path / "act_log.jsonl"
    executor = DryRunActionExecutor(log_path=log_path)
    executor.execute(_action(target_name="AppOne"))
    executor.execute(_action(target_name="AppTwo"))

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    names = [json.loads(line)["target_name"] for line in lines]
    assert names == ["AppOne", "AppTwo"]


def test_dry_run_creates_parent_directory_if_missing(tmp_path: Path) -> None:
    log_path = tmp_path / "nested" / "dir" / "act_log.jsonl"
    executor = DryRunActionExecutor(log_path=log_path)
    executor.execute(_action())
    assert log_path.exists()


def test_dry_run_logging_failure_does_not_crash_execute(tmp_path: Path) -> None:
    """A failure to WRITE the audit log (e.g. disk full, permission
    denied) must never propagate as an exception or a false 'action
    failed' result — logging is best-effort observability, not a
    correctness dependency for a dry run that changes nothing anyway."""
    # Point the log path at a location that can't be created (a file
    # component in the middle of the path, not a directory).
    blocked_path = tmp_path / "not_a_directory"
    blocked_path.write_text("I am a file, not a directory", encoding="utf-8")
    bad_log_path = blocked_path / "act_log.jsonl"

    executor = DryRunActionExecutor(log_path=bad_log_path)
    result = executor.execute(_action())

    # The (simulated) action itself still "succeeds" — logging failure
    # is orthogonal to whether the dry run completed.
    assert result.succeeded is True
    assert result.is_simulated is True


# Built with assistance from Claude Code by Anthropic.
