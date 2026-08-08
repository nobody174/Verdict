#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the winget table parser.

These lock in the false-match bug found during manual QA on a real
machine: winget list emits synthetic "ARP\\Machine\\X64\\<hash>" ids for
registry-only entries (notably driver packages) it has no real manifest
for. Treating those as genuine winget matches produced confidently wrong
output — Windows Driver Package entries appeared "matched" to winget with
a hash as their id. This must never regress silently.
"""

from __future__ import annotations

import subprocess
from unittest.mock import MagicMock, patch

from verdict.scanner.winget_scanner import _parse_table, _run_winget_list

_SAMPLE_TABLE = (
    "Name                        Id                            Version         Available  Source\n"
    "-----------------------------------------------------------------------------------------------\n"
    "CCleaner 7                  Piriform.CCleaner             7.9.1432.1847              winget\n"
    "Windows Driver Package - X   ARP\\Machine\\X64\\ABCDEF12345   10/28/2019                 \n"
    "CPUID CPU-Z 2.20            CPUID.CPU-Z                   2.20                       winget\n"
)


def test_real_winget_packages_are_parsed() -> None:
    packages = _parse_table(_SAMPLE_TABLE)
    ids = {p.winget_id for p in packages}
    assert "Piriform.CCleaner" in ids
    assert "CPUID.CPU-Z" in ids


def test_arp_synthetic_ids_are_excluded() -> None:
    """ARP\\-prefixed ids are not real winget package identities and must
    never appear in scan_winget()'s output — see module docstring."""
    packages = _parse_table(_SAMPLE_TABLE)
    for pkg in packages:
        assert not pkg.winget_id.startswith("ARP\\")
    assert len(packages) == 2


def test_empty_output_returns_empty_list() -> None:
    assert _parse_table("") == []


def test_output_with_no_header_returns_empty_list() -> None:
    """If winget's output format changes and the header row can't be
    found, we must fail closed (empty list = 'no winget data') rather
    than mis-parsing garbage as package entries."""
    assert _parse_table("Some unexpected error text\nwinget is broken") == []


def test_run_winget_list_suppresses_console_window() -> None:
    """Regression test for a real bug found via manual QA of the first
    packaged (--noconsole) build (2026-08-08): without
    creationflags=CREATE_NO_WINDOW, every winget call flashed a visible
    console window open/closed, making a real scan look like it was
    flickering the whole time it ran."""
    mock_result = MagicMock(stdout="")
    with patch("subprocess.run", return_value=mock_result) as mock_run:
        _run_winget_list()

    _, kwargs = mock_run.call_args
    assert kwargs.get("creationflags") == subprocess.CREATE_NO_WINDOW


# Built with assistance from Claude Code by Anthropic.
