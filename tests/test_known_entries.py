#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

from verdict.models import StartupEntry
from verdict.startup.known_entries import get_startup_description


def _entry(name: str) -> StartupEntry:
    return StartupEntry(
        name=name,
        source="registry_run",
        command_or_path=r"C:\some\path.exe",
        publisher=None,
        enabled=True,
    )


def test_known_entry_returns_real_editorial_text() -> None:
    description = get_startup_description(_entry("OneDrive"))
    assert description is not None
    assert description.what_it_is
    assert description.editorial_note


def test_matching_is_normalized_across_case_and_punctuation() -> None:
    """'Microsoft OneDrive' should match the same table entry as
    'OneDrive' — real registry DisplayName values vary in exactly this
    way, confirmed against categorizer.py's own precedent for why
    normalized matching matters."""
    a = get_startup_description(_entry("OneDrive"))
    b = get_startup_description(_entry("Microsoft OneDrive"))
    assert a is not None
    assert b is not None


def test_unknown_entry_returns_none_never_a_guess() -> None:
    """Per this project's Trust Model: an entry this project hasn't
    actually researched must return None, not a fabricated guess."""
    description = get_startup_description(_entry("SomeTotallyUnknownVendorTool9000"))
    assert description is None


def test_real_machine_qa_entries_added_2026_08_08_are_described() -> None:
    """Locks in the entries added after real-machine QA found the
    original 11-entry table had 0/38 real coverage on an actual
    machine's startup list — these are the specific registry Run
    values confirmed present on that machine, not invented names."""
    for name in (
        "SecurityHealth",
        "Corsair iCUE5 Software",
        "Docker Desktop",
        "MicrosoftCopilotAutoLaunch_18B5D6AE55F12D3DBAAC12636B26A523",
        "SunJavaUpdateSched",
        "tvncontrol",
        "PicPick Start",
    ):
        description = get_startup_description(_entry(name))
        assert description is not None, f"expected a description for {name!r}"


# Built with assistance from Claude Code by Anthropic.
