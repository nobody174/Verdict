#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for winget package manifest metadata
(UX_SPEC.md 4.1's online-lookup description tier).

Subprocess calls are mocked throughout — same discipline as
test_winget_source.py, this suite must not depend on network access, a
live winget install, or any specific package existing at test time.
Sample outputs below are taken from real `winget show` output captured
during manual verification for this feature (Piriform.CCleaner,
Discord.Discord), not synthetic guesses at winget's format.
"""

from __future__ import annotations

import subprocess
from unittest.mock import patch

from verdict.enrichment.winget_metadata import fetch_winget_metadata

_CCLEANER_SHOW_OUTPUT = (
    "Found CCleaner 7 [Piriform.CCleaner]\n"
    "Version: 7.10.1464.1889\n"
    "Publisher: Piriform\n"
    "Publisher Url: https://www.ccleaner.com/\n"
    "Publisher Support Url: https://support.ccleaner.com/\n"
    "Author: Gen Digital Inc.\n"
    "Moniker: ccleaner-free\n"
    "Description: Inject instant speed into your machine by freezing resource-hogging apps.\n"
    "Homepage: https://www.ccleaner.com/ccleaner\n"
    "License: Freeware\n"
    "Release Notes:\n"
    "  Some release notes text that could mention Description: nested here.\n"
)

_DISCORD_SHOW_OUTPUT_EMPTY_TAGS = (
    "Found Discord [Discord.Discord]\n"
    "Version: 1.0.9199\n"
    "Publisher: Discord Inc.\n"
    "Moniker: discord\n"
    "Description: Discord is the easiest way to talk over voice, video, and text.\n"
    "Tags:\n"
)

_TAGGED_SHOW_OUTPUT = (
    "Found Some App [Some.App]\n"
    "Version: 1.0\n"
    "Publisher: Some Publisher\n"
    "Tags: games, entertainment\n"
)

_GIT_SHOW_OUTPUT_MULTILINE_DESCRIPTION = (
    "Found Git [Git.Git]\n"
    "Version: 2.55.0.3\n"
    "Publisher: The Git Development Community\n"
    "Publisher Url: https://gitforwindows.org/\n"
    "Moniker: git\n"
    "Description:\n"
    "  Git is a free and open source distributed version control system designed to handle everything from small to very large projects with speed and efficiency.\n"
    "  Git for Windows focuses on offering a lightweight, native set of tools that bring the full feature set of the Git SCM to Windows while providing appropriate user interfaces for experienced Git users and novices alike.\n"
    "Homepage: https://gitforwindows.org/\n"
    "License: GPL-2.0\n"
)


def _fake_completed(stdout: str, returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["winget"], returncode=returncode, stdout=stdout, stderr="")


def test_parses_real_ccleaner_metadata() -> None:
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed(_CCLEANER_SHOW_OUTPUT),
    ):
        result = fetch_winget_metadata("Piriform.CCleaner")

    assert result is not None
    assert result.publisher == "Piriform"
    assert result.description == (
        "Inject instant speed into your machine by freezing resource-hogging apps."
    )
    assert result.moniker == "ccleaner-free"
    assert result.tags == ()


def test_empty_tags_field_parses_to_empty_tuple_not_none() -> None:
    """Confirmed real: winget's Tags: field is frequently present but
    empty (Discord.Discord had this exact shape during manual
    verification) — must parse to () (no signal), never crash on the
    blank value or produce a tuple containing an empty string."""
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed(_DISCORD_SHOW_OUTPUT_EMPTY_TAGS),
    ):
        result = fetch_winget_metadata("Discord.Discord")

    assert result is not None
    assert result.tags == ()
    assert result.description == "Discord is the easiest way to talk over voice, video, and text."


def test_populated_tags_are_split_and_trimmed() -> None:
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed(_TAGGED_SHOW_OUTPUT),
    ):
        result = fetch_winget_metadata("Some.App")

    assert result is not None
    assert result.tags == ("games", "entertainment")


def test_description_field_does_not_pick_up_release_notes_content() -> None:
    """Same 'only an unindented top-level field line counts' discipline
    as winget_source.py's Version: parsing — a Description:-like phrase
    buried in indented Release Notes text must not be mistaken for the
    real field."""
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed(_CCLEANER_SHOW_OUTPUT),
    ):
        result = fetch_winget_metadata("Piriform.CCleaner")

    assert result is not None
    assert "nested here" not in (result.description or "")


def test_blank_winget_id_returns_none() -> None:
    assert fetch_winget_metadata("") is None
    assert fetch_winget_metadata("   ") is None


def test_registry_only_synthetic_id_returns_none() -> None:
    """winget's synthetic 'ARP\\...' ids (registry-only matches with no
    real winget package behind them, per winget_scanner.py) are never
    valid `winget show` input — same fail-closed rule as
    WingetVersionSource.latest_version_for."""
    assert fetch_winget_metadata("ARP\\SomeRegistryOnlyId") is None


def test_no_package_found_returns_none() -> None:
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed("No package found matching input criteria.\n"),
    ):
        result = fetch_winget_metadata("Nonexistent.Package")

    assert result is None


def test_subprocess_timeout_returns_none_not_raises() -> None:
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        side_effect=subprocess.TimeoutExpired(cmd="winget", timeout=30),
    ):
        result = fetch_winget_metadata("Some.Id")

    assert result is None


def test_winget_not_installed_returns_none_not_raises() -> None:
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        side_effect=FileNotFoundError(),
    ):
        result = fetch_winget_metadata("Some.Id")

    assert result is None


def test_parses_multiline_description_that_wraps_onto_indented_continuation_lines() -> None:
    """Regression test for a real user-reported bug (2026-08-09): winget's
    own `winget show` output puts a long description on one or more
    INDENTED lines below a bare `Description:` header instead of inline
    after the colon — confirmed real via `winget show Git.Git` on a real
    machine. The original parser only handled the inline shape (which
    happened to be correct for every package sampled when this module
    was first written, e.g. Piriform.CCleaner's short description), so
    every package with a long description silently returned None,
    surfacing as an incorrect 'no description available' for real,
    installed, winget-tracked apps like Git, Godot Engine, Raspberry Pi
    Imager, GPU-Z, and others."""
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed(_GIT_SHOW_OUTPUT_MULTILINE_DESCRIPTION),
    ):
        result = fetch_winget_metadata("Git.Git")

    assert result is not None
    assert result.description == (
        "Git is a free and open source distributed version control system "
        "designed to handle everything from small to very large projects "
        "with speed and efficiency. Git for Windows focuses on offering a "
        "lightweight, native set of tools that bring the full feature set "
        "of the Git SCM to Windows while providing appropriate user "
        "interfaces for experienced Git users and novices alike."
    )
    assert result.publisher == "The Git Development Community"
    assert result.moniker == "git"


def test_multiline_description_stops_at_next_unindented_field() -> None:
    """The continuation-line scan must stop at the next real top-level
    field (Homepage:), never swallow unrelated fields into the
    description just because they happen to follow it."""
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed(_GIT_SHOW_OUTPUT_MULTILINE_DESCRIPTION),
    ):
        result = fetch_winget_metadata("Git.Git")

    assert result is not None
    assert "Homepage" not in result.description
    assert "GPL-2.0" not in result.description


def test_missing_description_field_is_none_not_empty_string() -> None:
    output = "Found App [Some.App]\nVersion: 1.0\nPublisher: Someone\n"
    with patch(
        "verdict.enrichment.winget_metadata.run_winget_show",
        return_value=_fake_completed(output),
    ):
        result = fetch_winget_metadata("Some.App")

    assert result is not None
    assert result.description is None


# Built with assistance from Claude Code by Anthropic.
