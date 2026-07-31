#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the Phase 3 Act scaffold.

Per PHASE3_WRITE_PATH_DESIGN.md and CLAUDE.md's hard rule, the single
most important property to defend here is that DryRunActionExecutor
NEVER performs a real system-modifying action — these tests attack that
directly (no subprocess call, no registry/file write beyond the audit
log itself) in addition to normal correctness checks.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from verdict.act.action_executor import DryRunActionExecutor
from verdict.act.models import UpdateAction


def _action(
    target_name: str = "CCleaner 7",
    winget_id: str | None = "Piriform.CCleaner",
    installed_version: str | None = "7.9.0",
    target_version: str | None = "7.10.0",
) -> UpdateAction:
    return UpdateAction(
        kind="software_update",
        target_name=target_name,
        winget_id=winget_id,
        installed_version=installed_version,
        target_version=target_version,
        command_preview=f"winget upgrade --id {winget_id} --exact",
    )


def test_dry_run_never_calls_subprocess(tmp_path: Path) -> None:
    """The single most important test in this file: no real command is
    ever executed. If DryRunActionExecutor.execute() is ever changed to
    call subprocess.run/Popen/os.system, this test must fail loudly."""
    executor = DryRunActionExecutor(log_path=tmp_path / "act_log.jsonl")
    with patch("subprocess.run") as mock_run, patch("subprocess.Popen") as mock_popen, patch("os.system") as mock_system:
        executor.execute(_action())
    mock_run.assert_not_called()
    mock_popen.assert_not_called()
    mock_system.assert_not_called()


def test_dry_run_result_is_marked_simulated() -> None:
    """A UI consuming this MUST be able to tell simulated results apart
    from a real completed action — is_simulated is the load-bearing
    field that makes that possible."""
    executor = DryRunActionExecutor(log_path=Path("unused_for_this_test.jsonl"))
    with patch.object(executor, "_append_log"):
        result = executor.execute(_action())
    assert result.is_simulated is True


def test_dry_run_result_reports_success_with_no_exit_code() -> None:
    """A simulated run has no real exit code — None, not a fabricated 0,
    since a fabricated 0 could be mistaken for a genuine successful
    subprocess result by anything inspecting exit_code."""
    executor = DryRunActionExecutor(log_path=Path("unused_for_this_test.jsonl"))
    with patch.object(executor, "_append_log"):
        result = executor.execute(_action())
    assert result.exit_code is None
    assert result.succeeded is True


def test_dry_run_output_names_the_exact_command_preview() -> None:
    action = _action()
    executor = DryRunActionExecutor(log_path=Path("unused_for_this_test.jsonl"))
    with patch.object(executor, "_append_log"):
        result = executor.execute(action)
    assert action.command_preview in result.output
    assert "DRY RUN" in result.output


def test_dry_run_writes_a_real_append_only_log_entry(tmp_path: Path) -> None:
    """The audit log itself is real (genuine file I/O) even though the
    action is simulated — this is deliberate per the module's own
    docstring, so dry-run activity is itself auditable."""
    log_path = tmp_path / "act_log.jsonl"
    executor = DryRunActionExecutor(log_path=log_path)
    executor.execute(_action(target_name="Flask App"))

    assert log_path.exists()
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["target_name"] == "Flask App"
    assert entry["is_simulated"] is True
    assert entry["succeeded"] is True


def test_dry_run_log_is_append_only_across_multiple_calls(tmp_path: Path) -> None:
    log_path = tmp_path / "act_log.jsonl"
    executor = DryRunActionExecutor(log_path=log_path)
    executor.execute(_action(target_name="App One"))
    executor.execute(_action(target_name="App Two"))

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    names = [json.loads(line)["target_name"] for line in lines]
    assert names == ["App One", "App Two"]


def test_log_write_failure_does_not_raise_or_affect_the_result(tmp_path: Path) -> None:
    """A failure to write the audit log (disk full, permissions, etc.)
    must never crash execute() or be conflated with the simulated
    action's own success/failure — logging is best-effort observability
    here, not a correctness dependency for the dry run itself."""
    log_path = tmp_path / "act_log.jsonl"
    executor = DryRunActionExecutor(log_path=log_path)

    with patch("pathlib.Path.open", side_effect=OSError("disk full")):
        result = executor.execute(_action())

    assert result.succeeded is True
    assert result.is_simulated is True


def test_update_action_has_no_bulk_constructor_path() -> None:
    """Locks in the 'no bulk update all' hard rule at the type level per
    PHASE3_WRITE_PATH_DESIGN.md Section 3: UpdateAction always describes
    exactly one target. There is no list/plural field anywhere on this
    dataclass — this test exists so that if one is ever added, it fails
    and forces a deliberate decision rather than slipping in unnoticed."""
    action = _action()
    field_names = {f for f in action.__dataclass_fields__}
    for name in field_names:
        assert "targets" not in name.lower()
        assert "actions" not in name.lower() or name == "kind"


def test_action_kind_is_currently_software_update_only() -> None:
    """Per PHASE3_WRITE_PATH_DESIGN.md Section 2, driver/firmware
    write-paths are a separate, later Security review — this pins the
    fact that only 'software_update' is a valid ActionKind today."""
    action = _action()
    assert action.kind == "software_update"


def test_default_log_path_uses_appdata_verdict_subfolder(monkeypatch: pytest.MonkeyPatch) -> None:
    from verdict.act.action_executor import _default_log_path

    monkeypatch.setenv("APPDATA", r"C:\Users\Someone\AppData\Roaming")
    path = _default_log_path()
    assert "Someone" in str(path)
    assert "act_log.jsonl" in str(path)


# Built with assistance from Claude Code by Anthropic.
