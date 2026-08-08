#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/act/models.py's build_winget_upgrade_command_tokens
— the single shared source of truth for the real winget upgrade
command (extracted 2026-08-08, hardening gauntlet Project Reviewer
finding), plus the control-character rejection added the same day per
a Security Auditor finding.
"""

from __future__ import annotations

import pytest

from verdict.act.models import MalformedWingetIdError, build_winget_upgrade_command_tokens


def test_builds_the_real_approved_command() -> None:
    tokens = build_winget_upgrade_command_tokens("Piriform.CCleaner")
    assert tokens == [
        "winget",
        "upgrade",
        "--id",
        "Piriform.CCleaner",
        "--exact",
        "--disable-interactivity",
        "--accept-package-agreements",
        "--accept-source-agreements",
    ]


def test_rejects_newline_in_winget_id() -> None:
    """Regression test for a real Security Auditor finding (2026-08-08
    hardening gauntlet): a bizarrely-formatted `winget list` row could
    theoretically produce a winget_id containing a stray newline —
    not an injection risk (subprocess.run uses a list argv, never
    shell=True), but rejected defensively regardless."""
    with pytest.raises(MalformedWingetIdError):
        build_winget_upgrade_command_tokens("Some.Package\nextra-line")


def test_rejects_carriage_return_in_winget_id() -> None:
    with pytest.raises(MalformedWingetIdError):
        build_winget_upgrade_command_tokens("Some.Package\rmalicious")


def test_rejects_other_control_characters() -> None:
    with pytest.raises(MalformedWingetIdError):
        build_winget_upgrade_command_tokens("Some.Package\x00null-byte")


def test_accepts_a_normal_winget_id_with_dots_and_dashes() -> None:
    """Real winget_id shapes confirmed via this project's own scan
    data — dots, dashes, and mixed case are all normal and must never
    be rejected."""
    tokens = build_winget_upgrade_command_tokens("Microsoft.VisualStudioCode")
    assert "Microsoft.VisualStudioCode" in tokens


def test_accepts_real_winget_ids_containing_a_plus_sign() -> None:
    """Real, confirmed cases from this project's own scan data
    (2026-08-08): "Microsoft.VCRedist.2015+.x64" and
    "Notepad++.Notepad++" both contain a literal '+' — an earlier draft
    of the allowlist (built during a hardening-gauntlet Devil's
    Advocate pass) omitted '+' and would have wrongly rejected these 2
    real packages before this was caught by testing against the real
    dataset."""
    build_winget_upgrade_command_tokens("Microsoft.VCRedist.2015+.x64")
    build_winget_upgrade_command_tokens("Notepad++.Notepad++")


def test_accepts_msix_style_ids_with_backslashes() -> None:
    """Real, confirmed shape from this project's own scan data — the
    longest real winget_id observed (85 chars) is an MSIX-style id
    using backslashes as a separator."""
    build_winget_upgrade_command_tokens(
        "MSIX\\MicrosoftCorporationII.WinAppRuntime.Main.1.5_5001.373.1736.0_x64__8wekyb3d8bbwe"
    )


def test_rejects_del_character() -> None:
    """Regression test for a real Devil's Advocate finding (2026-08-08
    hardening gauntlet): the original control-character check used
    `ord(ch) < 32`, which misses DEL (0x7F) — a real ASCII control
    character. The current allowlist-based approach can't have this
    class of gap, but this test locks in the specific case that was
    found missing."""
    with pytest.raises(MalformedWingetIdError):
        build_winget_upgrade_command_tokens("Some.Package\x7f")


def test_rejects_unicode_control_and_format_characters() -> None:
    """Regression tests for real Devil's Advocate findings: RTL
    override, zero-width space, non-breaking space, and Unicode line
    separator were all accepted by the original `ord(ch) < 32` check —
    none of these are legitimate winget_id characters."""
    for dangerous_char in ("‮", "​", " ", " "):
        with pytest.raises(MalformedWingetIdError):
            build_winget_upgrade_command_tokens(f"Some.Package{dangerous_char}")


def test_rejects_implausibly_long_winget_id() -> None:
    """Regression test for a real DoS-shaped gap found by a Devil's
    Advocate pass: the original check had no length bound at all — a
    5-million-character string was accepted and would have been
    rendered into a fixed-width confirmation dialog."""
    with pytest.raises(MalformedWingetIdError):
        build_winget_upgrade_command_tokens("A" * 5_000_000)


def test_accepts_the_longest_real_winget_id_length() -> None:
    """The length bound must not be so tight it rejects real data —
    the longest real winget_id confirmed on this project's own test
    machine is 85 characters; the bound (256) comfortably fits it."""
    build_winget_upgrade_command_tokens("A" * 85)


# Built with assistance from Claude Code by Anthropic.
