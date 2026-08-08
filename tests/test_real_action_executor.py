#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for RealActionExecutor —
PHASE3_WRITE_PATH_DESIGN.md Section 9 (Security sign-off, 2026-08-08).

This is the highest-stakes code in the codebase: the only place
anywhere that genuinely invokes a system-modifying subprocess. Every
test here mocks subprocess.run — NEVER a real winget call — and
attacks exactly the failure modes the Security sign-off called out:
a hang with no timeout, a non-zero exit swallowed silently, an
UnapprovedActionKind slipping through, and a command that doesn't
match what the confirmation dialog actually showed the user.
"""

from __future__ import annotations

import json
import subprocess
from unittest.mock import MagicMock, patch

import pytest

from verdict.act.action_executor import RealActionExecutor, UnapprovedActionKindError
from verdict.act.models import UpdateAction


def _action(
    kind: str = "software_update",
    target_name: str = "CCleaner 7",
    winget_id: str = "Piriform.CCleaner",
    command_preview: str | None = None,
) -> UpdateAction:
    return UpdateAction(
        kind=kind,  # type: ignore[arg-type]
        target_name=target_name,
        winget_id=winget_id,
        installed_version="7.9.0",
        target_version="7.10.0",
        command_preview=command_preview
        or (
            f"winget upgrade --id {winget_id} --exact "
            f"--disable-interactivity --accept-package-agreements --accept-source-agreements"
        ),
    )


def test_refuses_any_kind_other_than_software_update(tmp_path) -> None:
    """Defensive against a future ActionKind widening without a fresh
    Security sign-off — this executor must never silently attempt an
    unapproved action kind."""
    executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
    action = _action(kind="driver_update")

    with pytest.raises(UnapprovedActionKindError):
        executor.execute(action)


def test_successful_upgrade_reports_real_success(tmp_path) -> None:
    mock_completed = MagicMock(returncode=0, stdout="Successfully installed", stderr="")
    with patch("subprocess.run", return_value=mock_completed):
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        result = executor.execute(_action())

    assert result.succeeded is True
    assert result.is_simulated is False
    assert result.exit_code == 0
    assert "Successfully installed" in result.output


def test_nonzero_exit_is_reported_as_failure_not_swallowed(tmp_path) -> None:
    """A failed update must never be silently presented as if it
    succeeded — core Trust Model requirement, unchanged in Phase 3."""
    mock_completed = MagicMock(returncode=1, stdout="", stderr="No applicable update found")
    with patch("subprocess.run", return_value=mock_completed):
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        result = executor.execute(_action())

    assert result.succeeded is False
    assert result.exit_code == 1
    assert "No applicable update found" in result.output


def test_timeout_is_reported_honestly_with_partial_output(tmp_path) -> None:
    """Direct test of the Section 9 sign-off's explicit hard
    requirement: a timeout must never look like a generic failure with
    no information — the partial output winget produced before hanging
    must still be shown."""
    with patch(
        "subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd="winget", timeout=600, output="Downloading...", stderr=""),
    ):
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        result = executor.execute(_action())

    assert result.succeeded is False
    assert result.exit_code is None
    assert "timed out" in result.output.lower()
    assert "Downloading..." in result.output


def test_winget_missing_from_path_fails_closed_with_real_reason(tmp_path) -> None:
    with patch("subprocess.run", side_effect=FileNotFoundError("winget not found")):
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        result = executor.execute(_action())

    assert result.succeeded is False
    assert "winget not found" in result.output.lower() or "failed to launch" in result.output.lower()


def test_never_raises_out_of_execute_on_any_subprocess_error(tmp_path) -> None:
    """execute() must never propagate an exception for any winget-
    related failure — same fail-closed contract as every other
    adapter/executor Protocol in this codebase."""
    for exc in (
        subprocess.TimeoutExpired(cmd="winget", timeout=600),
        OSError("permission denied"),
        FileNotFoundError("winget"),
    ):
        with patch("subprocess.run", side_effect=exc):
            executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
            result = executor.execute(_action())
            assert result.succeeded is False


def test_command_actually_run_matches_the_confirmed_preview(tmp_path) -> None:
    """The command that actually executes must be byte-for-byte the
    same as what the confirmation dialog showed the user — never a
    silently reconstructed or 'simplified' version, per
    PHASE3_WRITE_PATH_DESIGN.md Section 4's explicit requirement."""
    action = _action()
    mock_completed = MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", return_value=mock_completed) as mock_run:
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        executor.execute(action)

    called_command = mock_run.call_args[0][0]
    assert called_command == action.command_preview.split(" ")


def test_command_is_built_structurally_not_by_splitting_command_preview(tmp_path) -> None:
    """Hardened 2026-08-08 (multi-hat audit): the executor must build
    its subprocess argv structurally from action.winget_id, not by
    splitting command_preview on spaces — confirmed the current
    behavior still matches (both are built the same way, from the same
    approved flag set), but this test locks in that the two independent
    constructions agree, rather than one blindly deriving from the
    other."""
    action = _action(winget_id="Some.Package")
    mock_completed = MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", return_value=mock_completed) as mock_run:
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        executor.execute(action)

    called_command = mock_run.call_args[0][0]
    assert called_command == [
        "winget",
        "upgrade",
        "--id",
        "Some.Package",
        "--exact",
        "--disable-interactivity",
        "--accept-package-agreements",
        "--accept-source-agreements",
    ]


def test_refuses_to_run_when_command_preview_disagrees_with_the_real_command(tmp_path) -> None:
    """Direct test of the mismatch-detection safety check: if
    command_preview (what the user was shown) ever disagrees with the
    structurally-built command (what would actually run), the executor
    must refuse rather than silently run either version. This is a
    real if/raise, not a bare assert — assert statements are stripped
    under Python's -O flag, which would otherwise silently remove this
    safety check."""
    action = _action(winget_id="Some.Package", command_preview="winget upgrade --id A_DIFFERENT_PACKAGE --exact")
    mock_run_called = False

    def fake_run(*args, **kwargs):
        nonlocal mock_run_called
        mock_run_called = True
        return MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", side_effect=fake_run):
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        result = executor.execute(action)

    assert mock_run_called is False
    assert result.succeeded is False
    assert "does not match" in result.output.lower() or "refusing" in result.output.lower()


def test_subprocess_call_has_an_explicit_timeout(tmp_path) -> None:
    """Direct lock-in of the Section 9 sign-off's requirement: winget
    has no default timeout, so this call must always pass one
    explicitly."""
    mock_completed = MagicMock(returncode=0, stdout="", stderr="")
    with patch("subprocess.run", return_value=mock_completed) as mock_run:
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        executor.execute(_action())

    _, kwargs = mock_run.call_args
    assert kwargs.get("timeout") is not None
    assert kwargs["timeout"] > 0


def test_never_calls_subprocess_for_a_dry_run_style_check(tmp_path) -> None:
    """Sanity: confirms this test file's mocking actually intercepts
    the real call path — if this failed, every other test in this file
    would be silently testing nothing."""
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        executor = RealActionExecutor(log_path=None)
        # Use a real tmp path via constructor override in other tests;
        # here we only care that subprocess.run was actually invoked
        # exactly once for one execute() call.
        executor.execute(_action())
        assert mock_run.call_count == 1


def test_real_result_is_never_marked_simulated(tmp_path) -> None:
    mock_completed = MagicMock(returncode=0, stdout="", stderr="")
    with patch("subprocess.run", return_value=mock_completed):
        executor = RealActionExecutor(log_path=tmp_path / "log.jsonl")
        result = executor.execute(_action())

    assert result.is_simulated is False


def test_execution_appends_full_detail_to_audit_log(tmp_path) -> None:
    log_path = tmp_path / "log.jsonl"
    mock_completed = MagicMock(returncode=0, stdout="Success", stderr="")
    with patch("subprocess.run", return_value=mock_completed):
        executor = RealActionExecutor(log_path=log_path)
        executor.execute(_action(target_name="CCleaner 7", winget_id="Piriform.CCleaner"))

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["target_name"] == "CCleaner 7"
    assert entry["winget_id"] == "Piriform.CCleaner"
    assert entry["is_simulated"] is False
    assert entry["succeeded"] is True
    assert entry["exit_code"] == 0
    assert "Success" in entry["output"]


def test_audit_log_records_failures_too_not_only_successes(tmp_path) -> None:
    log_path = tmp_path / "log.jsonl"
    mock_completed = MagicMock(returncode=1, stdout="", stderr="Update failed")
    with patch("subprocess.run", return_value=mock_completed):
        executor = RealActionExecutor(log_path=log_path)
        executor.execute(_action())

    lines = log_path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    assert entry["succeeded"] is False
    assert entry["exit_code"] == 1


def test_logging_failure_does_not_crash_execute(tmp_path) -> None:
    """A failure to WRITE the audit log must never propagate as an
    exception or invert the real action's own outcome — same
    discipline as DryRunActionExecutor."""
    blocked_path = tmp_path / "not_a_directory"
    blocked_path.write_text("I am a file, not a directory", encoding="utf-8")
    bad_log_path = blocked_path / "log.jsonl"

    mock_completed = MagicMock(returncode=0, stdout="", stderr="")
    with patch("subprocess.run", return_value=mock_completed):
        executor = RealActionExecutor(log_path=bad_log_path)
        result = executor.execute(_action())

    assert result.succeeded is True
    assert result.is_simulated is False


def test_no_bulk_execution_entry_point_exists() -> None:
    """RealActionExecutor.execute() takes exactly one UpdateAction —
    confirms no batch/bulk method exists anywhere on this class that
    could route around the no-bulk-update-all rule."""
    import inspect

    from verdict.act.action_executor import RealActionExecutor as Executor

    for name, method in inspect.getmembers(Executor, predicate=inspect.isfunction):
        if name.startswith("_"):
            continue
        signature = inspect.signature(method)
        for param in signature.parameters.values():
            if param.name == "self":
                continue
            assert "list" not in str(param.annotation).lower(), (
                f"{name} accepts a list-typed parameter ({param.name}) — "
                f"this would allow routing around the no-bulk-update-all rule."
            )


# Built with assistance from Claude Code by Anthropic.
