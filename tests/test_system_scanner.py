#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/scanner/system_scanner.py's winget-matching
tiers, built during the 2026-08-08 multi-hat audit's investigation
into why 70% of a real 233-app scan had no winget_id at all. Most of
that gap is genuine winget catalog coverage (games, hardware-vendor
components, Windows update KBs — winget simply has no listing), but
real research against the actual dataset found two narrow, safe
fallback-matching improvements — this file locks both in and,
critically, locks in the exact false-positive cases a broader "strip
any extra words" rule was found to produce on the real data, so a
future change can't accidentally reintroduce them.
"""

from __future__ import annotations

from verdict.scanner.system_scanner import (
    _build_winget_lookup,
    _match_winget_package,
    _strip_known_msi_subcomponent_suffix,
    _strip_trailing_version_arch,
)
from verdict.scanner.winget_scanner import WingetPackage


def _lookup(*names: str) -> dict:
    packages = [WingetPackage(name=n, winget_id=f"Id.{i}", installed_version=None) for i, n in enumerate(names)]
    return _build_winget_lookup(packages)


def test_exact_match_still_works_first() -> None:
    lookup = _lookup("7-Zip")
    match = _match_winget_package("7-Zip", lookup)
    assert match is not None
    assert match.name == "7-Zip"


def test_trailing_arch_and_version_stripped_matches_powershell() -> None:
    """Real case confirmed via an actual scan (2026-08-08 audit):
    registry 'PowerShell 7-x64' vs winget 'PowerShell'."""
    lookup = _lookup("PowerShell")
    match = _match_winget_package("PowerShell 7-x64", lookup)
    assert match is not None
    assert match.name == "PowerShell"


def test_msi_subcomponent_suffix_matches_umbrella_package() -> None:
    """Real case confirmed via an actual Python 3.12 MSI install
    (2026-08-08 audit): 9 separate registry sub-component entries for
    one winget-listed umbrella package."""
    lookup = _lookup("Python 3.12.10 (64-bit)")
    for subcomponent in (
        "Python 3.12.10 Executables (64-bit)",
        "Python 3.12.10 Documentation (64-bit)",
        "Python 3.12.10 Test Suite (64-bit)",
        "Python 3.12.10 Core Interpreter (64-bit)",
        "Python 3.12.10 Standard Library (64-bit)",
        "Python 3.12.10 Development Libraries (64-bit)",
        "Python 3.12.10 pip Bootstrap (64-bit)",
        "Python 3.12.10 Add to Path (64-bit)",
        "Python 3.12.10 Tcl/Tk Support (64-bit)",
    ):
        match = _match_winget_package(subcomponent, lookup)
        assert match is not None, f"expected a match for {subcomponent!r}"
        assert match.name == "Python 3.12.10 (64-bit)"


def test_webview2_runtime_never_matches_microsoft_edge() -> None:
    """Direct regression test for a real, confirmed dangerous false
    positive: a broader 'strip any extra trailing words' rule was
    tested against this project's real dataset and incorrectly matched
    'Microsoft Edge WebView2 Runtime' to 'Microsoft Edge' — a
    genuinely different product. The allowlist-based approach that
    replaced that rule must never produce this match."""
    lookup = _lookup("Microsoft Edge")
    match = _match_winget_package("Microsoft Edge WebView2 Runtime", lookup)
    assert match is None


def test_prerequisites_package_never_matches_the_main_launcher() -> None:
    """Same class of real, confirmed false positive: 'Epic Games
    Launcher Prerequisites (x64)' incorrectly matched 'Epic Games
    Launcher' under a broader prefix rule — a redistributable bundle
    is not the launcher itself."""
    lookup = _lookup("Epic Games Launcher")
    match = _match_winget_package("Epic Games Launcher Prerequisites (x64)", lookup)
    assert match is None


def test_unrelated_apps_never_match() -> None:
    lookup = _lookup("CCleaner")
    assert _match_winget_package("Totally Unrelated App", lookup) is None


def test_strip_trailing_version_arch_only_strips_bare_tokens() -> None:
    assert _strip_trailing_version_arch("powershell 7 x64") == "powershell"
    assert _strip_trailing_version_arch("powershell") == "powershell"
    # Must not strip a digit that's part of a real product name token
    # boundary already handled by _normalize — this function only ever
    # removes a fully-standalone trailing digit/arch token.
    assert _strip_trailing_version_arch("python 3") == "python"


def test_strip_known_msi_subcomponent_suffix_is_an_exact_allowlist() -> None:
    assert _strip_known_msi_subcomponent_suffix("python 3 12 10 executables") == "python 3 12 10"
    # A suffix word NOT on the allowlist must never be stripped.
    assert _strip_known_msi_subcomponent_suffix("microsoft edge webview2 runtime") == "microsoft edge webview2 runtime"


# Built with assistance from Claude Code by Anthropic.
