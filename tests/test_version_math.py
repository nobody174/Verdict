#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for version_math.compare_versions.

Attacks malformed/non-semver version strings, since real Windows
installers frequently use 4-component versions, textual suffixes, or
non-numeric versions entirely — this function must fail closed to
'unknown' rather than fabricate a delta it can't support.
"""

from __future__ import annotations

from verdict.comparison.version_math import compare_versions


def test_no_change_when_versions_equal() -> None:
    assert compare_versions("2.31.0", "2.31.0") == "none"


def test_patch_delta() -> None:
    assert compare_versions("2.31.0", "2.31.5") == "patch"


def test_minor_delta() -> None:
    assert compare_versions("2.31.0", "2.35.0") == "minor"


def test_major_delta() -> None:
    assert compare_versions("2.31.0", "3.0.0") == "major"


def test_four_component_windows_style_versions() -> None:
    """Real-world case from this project: CCleaner-style 4-component
    versions (e.g. '7.9.1432.1847')."""
    assert compare_versions("7.9.1432.1847", "7.10.1464.1889") == "minor"
    assert compare_versions("7.9.1432.1847", "8.0.0.0") == "major"


def test_installed_ahead_of_latest_is_none_not_negative() -> None:
    """Installed newer than 'latest' (stale source, pre-release build,
    etc.) must report 'none' — there is no update available, and this
    must not be misreported as some kind of downgrade delta."""
    assert compare_versions("3.0.0", "2.31.0") == "none"


def test_missing_installed_is_unknown() -> None:
    assert compare_versions(None, "2.31.0") == "unknown"


def test_missing_latest_is_unknown() -> None:
    assert compare_versions("2.31.0", None) == "unknown"


def test_both_missing_is_unknown() -> None:
    assert compare_versions(None, None) == "unknown"


def test_non_numeric_version_is_unknown() -> None:
    assert compare_versions("latest", "2.31.0") == "unknown"
    assert compare_versions("2.31.0", "unknown") == "unknown"


def test_empty_string_version_is_unknown() -> None:
    assert compare_versions("", "2.31.0") == "unknown"
    assert compare_versions("2.31.0", "") == "unknown"


def test_prerelease_suffix_is_tolerated_not_rejected() -> None:
    """A trailing non-numeric suffix (beta/rc/build metadata) should not
    make the whole comparison fail closed — the leading numeric portion
    is still meaningful."""
    assert compare_versions("2.31.0-beta", "2.31.0") == "none"
    assert compare_versions("2.31.0", "2.32.0-rc1") == "minor"


def test_arch_suffix_in_parentheses_is_ignored() -> None:
    assert compare_versions("25.01 (x64 edition)", "25.02 (x64 edition)") == "minor"


def test_mismatched_component_length_compares_correctly() -> None:
    """A 2-component version compared against a 4-component one must be
    padded, not misparsed or treated as automatically different."""
    assert compare_versions("1.2", "1.2.0.0") == "none"
    assert compare_versions("1.2", "1.2.0.1") == "patch"


# Built with assistance from Claude Code by Anthropic.
