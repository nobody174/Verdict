#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the winget Version Source Adapter.

Per the Trust Model (ARCHITECTURE.md 4), the adapter must never present a
guess with the same confidence as a verified result — these tests attack
every path that could silently produce a wrong "latest version" or
silently swallow a real failure as if it were a normal "not found".

Subprocess calls are mocked throughout: this suite must not depend on
network access, a live winget install, or any specific package existing
in the winget source at test time.
"""

from __future__ import annotations

import subprocess
from unittest.mock import patch

from verdict.sources.winget_source import WingetVersionSource, _parse_show_output

_SAMPLE_SHOW_OUTPUT = (
    "Found CCleaner 7 [Piriform.CCleaner]\n"
    "Version: 7.10.1464.1889\n"
    "Publisher: Piriform\n"
    "Publisher Url: https://www.ccleaner.com/\n"
    "Description: Some text that could contain the word Version: nested here.\n"
    "Release Notes:\n"
    "  Version: 6.0.0 mentioned in changelog text, must not be picked up.\n"
)


def _fake_completed(stdout: str, returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["winget"], returncode=returncode, stdout=stdout, stderr="")


def test_parses_version_from_real_show_output() -> None:
    assert _parse_show_output(_SAMPLE_SHOW_OUTPUT) == "7.10.1464.1889"


def test_does_not_pick_up_version_mentioned_in_release_notes() -> None:
    """The Release Notes body contains an indented 'Version:'-like line
    that must never be mistaken for the real top-level field — the parser
    only matches unindented 'Version:' lines, and the real one always
    appears first."""
    version = _parse_show_output(_SAMPLE_SHOW_OUTPUT)
    assert version != "6.0.0"


def test_available_result_for_successful_lookup() -> None:
    source = WingetVersionSource()
    with patch(
        "verdict.sources.winget_source._run_winget_show",
        return_value=_fake_completed(_SAMPLE_SHOW_OUTPUT),
    ):
        result = source.latest_version_for("Piriform.CCleaner")
    assert result.available is True
    assert result.latest_version == "7.10.1464.1889"
    assert result.source == "winget"
    assert result.winget_id == "Piriform.CCleaner"


def test_nonzero_returncode_is_unavailable_not_guessed() -> None:
    source = WingetVersionSource()
    with patch(
        "verdict.sources.winget_source._run_winget_show",
        return_value=_fake_completed("", returncode=1),
    ):
        result = source.latest_version_for("Some.NonexistentPackage")
    assert result.available is False
    assert result.latest_version is None


def test_not_found_marker_text_is_treated_as_unavailable() -> None:
    source = WingetVersionSource()
    with patch(
        "verdict.sources.winget_source._run_winget_show",
        return_value=_fake_completed("No package found matching input criteria.\n"),
    ):
        result = source.latest_version_for("Some.NonexistentPackage")
    assert result.available is False


def test_missing_winget_binary_fails_closed() -> None:
    source = WingetVersionSource()
    with patch(
        "verdict.sources.winget_source._run_winget_show",
        side_effect=FileNotFoundError,
    ):
        result = source.latest_version_for("Piriform.CCleaner")
    assert result.available is False
    assert result.latest_version is None


def test_timeout_fails_closed() -> None:
    source = WingetVersionSource()
    with patch(
        "verdict.sources.winget_source._run_winget_show",
        side_effect=subprocess.TimeoutExpired(cmd="winget", timeout=30),
    ):
        result = source.latest_version_for("Piriform.CCleaner")
    assert result.available is False


def test_synthetic_arp_id_is_rejected_without_calling_winget() -> None:
    """ARP\\-prefixed ids (see winget_scanner.py) are not real winget
    identities — passing one to `winget show` would be meaningless at
    best and could error in a confusing way. Must fail closed before
    ever shelling out."""
    source = WingetVersionSource()
    with patch("verdict.sources.winget_source._run_winget_show") as mock_run:
        result = source.latest_version_for("ARP\\Machine\\X64\\ABCDEF12345")
    mock_run.assert_not_called()
    assert result.available is False


def test_empty_id_is_rejected_without_calling_winget() -> None:
    source = WingetVersionSource()
    with patch("verdict.sources.winget_source._run_winget_show") as mock_run:
        result = source.latest_version_for("")
    mock_run.assert_not_called()
    assert result.available is False


def test_output_with_no_version_line_is_unavailable() -> None:
    source = WingetVersionSource()
    with patch(
        "verdict.sources.winget_source._run_winget_show",
        return_value=_fake_completed("Found Something [Some.Id]\nPublisher: X\n"),
    ):
        result = source.latest_version_for("Some.Id")
    assert result.available is False
    assert result.latest_version is None


def test_batch_lookup_deduplicates_ids() -> None:
    source = WingetVersionSource()
    with patch(
        "verdict.sources.winget_source._run_winget_show",
        return_value=_fake_completed(_SAMPLE_SHOW_OUTPUT),
    ) as mock_run:
        results = source.latest_versions_for(
            ["Piriform.CCleaner", "Piriform.CCleaner", "Piriform.CCleaner"]
        )
    assert mock_run.call_count == 1
    assert results["Piriform.CCleaner"].available is True


def test_batch_lookup_keeps_each_id_independent_on_mixed_results() -> None:
    def fake_show(winget_id: str) -> subprocess.CompletedProcess[str]:
        if winget_id == "Good.Id":
            return _fake_completed(_SAMPLE_SHOW_OUTPUT)
        return _fake_completed("No package found matching input criteria.\n")

    source = WingetVersionSource()
    with patch("verdict.sources.winget_source._run_winget_show", side_effect=fake_show):
        results = source.latest_versions_for(["Good.Id", "Bad.Id"])

    assert results["Good.Id"].available is True
    assert results["Bad.Id"].available is False


# Built with assistance from Claude Code by Anthropic.
