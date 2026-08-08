#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the Comparison Engine.

Per TEAM.md, this is the component most likely to produce a "confidently
wrong" result if it lies about certainty. Every test here either confirms
a correct comparison or confirms that an uncertain input produces an
honest 'unknown'/False output rather than a guess — per the Trust Model
(ARCHITECTURE.md 4).

This module is pure logic — tests build InstalledApp/DependencyPin/
LatestVersionInfo objects by hand rather than touching any real scanner
or subprocess, matching the "no I/O" contract in comparison_engine.py's
own docstring.
"""

from __future__ import annotations

from verdict.comparison.engine import compare
from verdict.models import DependencyPin, InstalledApp, LatestVersionInfo


def _app(
    name: str,
    installed_version: str | None,
    winget_id: str | None = None,
) -> InstalledApp:
    return InstalledApp(
        name=name,
        installed_version=installed_version,
        install_path=None,
        display_icon=None,
        winget_id=winget_id,
        publisher=None,
        registry_hive="HKLM64",
    )


def _pin(dependency_name: str, constraint: str, manifest_kind: str = "requirements.txt") -> DependencyPin:
    return DependencyPin(
        dependency_name=dependency_name,
        constraint=constraint,
        manifest_path=f"C:/projects/demo/{manifest_kind}",
        manifest_kind=manifest_kind,
    )


def _available(winget_id: str, latest_version: str) -> LatestVersionInfo:
    return LatestVersionInfo(winget_id=winget_id, latest_version=latest_version, available=True, source="winget")


def test_no_apps_returns_no_records() -> None:
    assert compare([], [], {}) == []


def test_app_with_no_winget_id_has_no_version_source() -> None:
    """Per ARCHITECTURE.md 4: an app winget doesn't track must be
    explicit about having no version source, never silently dropped or
    treated as up to date."""
    apps = [_app("Obscure Legacy Tool", "1.0", winget_id=None)]
    records = compare(apps, [], {})

    assert len(records) == 1
    record = records[0]
    assert record.version_source_available is False
    assert record.latest_version is None
    assert record.update_delta == "unknown"
    assert record.breaking_change_risk == "unknown"


def test_app_with_winget_id_but_missing_from_lookup_map_is_unavailable() -> None:
    """A winget_id present on the app but absent from version_lookups
    (e.g. the caller never queried it, or the query silently failed
    upstream) must still resolve to unavailable, not crash or assume."""
    apps = [_app("CCleaner 7", "7.9.0", winget_id="Piriform.CCleaner")]
    records = compare(apps, [], {})  # empty lookups

    assert records[0].version_source_available is False
    assert records[0].latest_version is None


def test_unavailable_lookup_result_is_respected() -> None:
    apps = [_app("CCleaner 7", "7.9.0", winget_id="Piriform.CCleaner")]
    lookups = {
        "Piriform.CCleaner": LatestVersionInfo(
            winget_id="Piriform.CCleaner", latest_version=None, available=False, source="winget"
        )
    }
    records = compare(apps, [], lookups)

    assert records[0].version_source_available is False
    assert records[0].latest_version is None
    assert records[0].update_delta == "unknown"


def test_up_to_date_app_produces_none_delta() -> None:
    apps = [_app("CCleaner 7", "7.10.0", winget_id="Piriform.CCleaner")]
    lookups = {"Piriform.CCleaner": _available("Piriform.CCleaner", "7.10.0")}
    records = compare(apps, [], lookups)

    assert records[0].update_delta == "none"
    assert records[0].breaking_change_risk == "low"


def test_patch_delta_detected() -> None:
    apps = [_app("Tool", "1.2.3", winget_id="Vendor.Tool")]
    lookups = {"Vendor.Tool": _available("Vendor.Tool", "1.2.4")}
    records = compare(apps, [], lookups)
    assert records[0].update_delta == "patch"
    assert records[0].breaking_change_risk == "low"


def test_minor_delta_detected() -> None:
    apps = [_app("Tool", "1.2.3", winget_id="Vendor.Tool")]
    lookups = {"Vendor.Tool": _available("Vendor.Tool", "1.3.0")}
    records = compare(apps, [], lookups)
    assert records[0].update_delta == "minor"
    assert records[0].breaking_change_risk == "medium"


def test_major_delta_detected_and_flagged_high_risk() -> None:
    apps = [_app("Tool", "1.9.9", winget_id="Vendor.Tool")]
    lookups = {"Vendor.Tool": _available("Vendor.Tool", "2.0.0")}
    records = compare(apps, [], lookups)
    assert records[0].update_delta == "major"
    assert records[0].breaking_change_risk == "high"


def test_installed_version_missing_yields_unknown_delta() -> None:
    apps = [_app("Weird App", None, winget_id="Vendor.Weird")]
    lookups = {"Vendor.Weird": _available("Vendor.Weird", "2.0.0")}
    records = compare(apps, [], lookups)
    assert records[0].update_delta == "unknown"
    assert records[0].breaking_change_risk == "unknown"


def test_non_numeric_version_string_yields_unknown_not_a_guess() -> None:
    """A version string like 'Rolling' or 'N/A' has no numeric structure
    to compare — must not be silently treated as any particular delta."""
    apps = [_app("Weird App", "Rolling", winget_id="Vendor.Weird")]
    lookups = {"Vendor.Weird": _available("Vendor.Weird", "Latest")}
    records = compare(apps, [], lookups)
    assert records[0].update_delta == "unknown"


def test_latest_reported_older_than_installed_is_none_not_a_downgrade_claim() -> None:
    """If winget's 'latest' data is somehow behind the installed version
    (stale cache, weird versioning scheme, or the user is on a
    pre-release build), the engine must not claim a downgrade is
    'available'. It reports 'none' — factually accurate ("no newer
    version was found") — rather than 'unknown', which would imply the
    comparison itself couldn't be made when it actually could. Either
    reading avoids the dangerous claim (a phantom "update available"),
    which is what the Trust Model actually forbids; 'none' was chosen
    because it doesn't discard information the comparison legitimately
    has."""
    apps = [_app("Tool", "5.0.0", winget_id="Vendor.Tool")]
    lookups = {"Vendor.Tool": _available("Vendor.Tool", "4.9.9")}
    records = compare(apps, [], lookups)
    assert records[0].update_delta == "none"


def test_app_with_no_matching_pin_is_not_pinned() -> None:
    apps = [_app("CCleaner 7", "7.9.0", winget_id="Piriform.CCleaner")]
    records = compare(apps, [_pin("some-other-lib", "==1.0.0")], {})
    assert records[0].is_pinned is False
    assert records[0].pin_matches == ()
    assert records[0].has_conflicting_pins is False


def test_app_with_matching_pin_is_pinned_with_reason_data() -> None:
    apps = [_app("Flask", "2.0.1", winget_id=None)]
    pins = [_pin("flask", "==2.0.1", manifest_kind="requirements.txt")]
    records = compare(apps, pins, {})

    record = records[0]
    assert record.is_pinned is True
    assert len(record.pin_matches) == 1
    assert record.pin_matches[0].constraint == "==2.0.1"
    assert record.pin_matches[0].manifest_kind == "requirements.txt"


def test_conflicting_pins_across_two_projects_are_both_preserved() -> None:
    """The real QA edge case from ARCHITECTURE.md 4 and the Project
    Scanner's own tests: two manifests pin the same dependency to
    different constraints. The Comparison Engine must expose both and
    flag the conflict explicitly, never silently pick a winner."""
    apps = [_app("Requests", "2.31.0", winget_id=None)]
    pins = [
        _pin("requests", "==2.20.0", manifest_kind="requirements.txt"),
        _pin("requests", "==2.31.0", manifest_kind="pyproject.toml"),
    ]
    records = compare(apps, pins, {})

    record = records[0]
    assert record.is_pinned is True
    assert len(record.pin_matches) == 2
    assert record.has_conflicting_pins is True
    constraints = {m.constraint for m in record.pin_matches}
    assert constraints == {"==2.20.0", "==2.31.0"}


def test_identical_pins_from_two_manifests_are_not_flagged_as_conflicting() -> None:
    """Two projects agreeing on the same constraint is not a conflict —
    only differing constraints should set has_conflicting_pins."""
    apps = [_app("Requests", "2.31.0", winget_id=None)]
    pins = [
        _pin("requests", "==2.31.0", manifest_kind="requirements.txt"),
        _pin("requests", "==2.31.0", manifest_kind="pyproject.toml"),
    ]
    records = compare(apps, pins, {})

    record = records[0]
    assert record.has_conflicting_pins is False
    assert len(record.pin_matches) == 2


def test_pin_name_matching_is_case_and_punctuation_insensitive() -> None:
    """Registry DisplayNames and manifest dependency names rarely match
    exactly in case/punctuation (e.g. registry 'Pillow (x64 edition)' vs
    a manifest's 'pillow'). The matcher should still connect them,
    mirroring the System Scanner's own forgiving normalization. (Embedded
    version numbers in the display name are a separate, harder case not
    covered by this normalization — see the sibling test below.)"""
    apps = [_app("Pillow (x64 edition)", "10.0.0", winget_id=None)]
    pins = [_pin("Pillow", ">=9.0,<11.0")]
    records = compare(apps, pins, {})
    assert records[0].is_pinned is True


def test_pin_name_matching_does_not_bridge_embedded_version_numbers() -> None:
    """Known, accepted limitation: a display name with an embedded version
    number (e.g. '7-Zip 25.01') normalizes differently from the bare
    manifest name ('7-zip') because digits are preserved, not stripped —
    stripping digits could wrongly merge unrelated packages whose names
    end in numbers (e.g. 'Python3' vs 'Python2'). This test locks in the
    current, conservative behavior rather than silently changing it."""
    apps = [_app("Pillow 10.0 (x64 edition)", "10.0.0", winget_id=None)]
    pins = [_pin("Pillow", ">=9.0,<11.0")]
    records = compare(apps, pins, {})
    assert records[0].is_pinned is False


def test_orphaned_pin_with_no_matching_installed_app_does_not_appear() -> None:
    """A pin for a dependency that isn't actually installed as detected
    software (e.g. a pure-Python library with no Windows registry entry)
    should simply not produce a ComparisonRecord — there's no
    InstalledApp to attach it to. This is expected Phase 1 behavior, not
    a bug: only apps from the System Scan get records."""
    apps: list[InstalledApp] = []
    pins = [_pin("some-library", "==1.0.0")]
    records = compare(apps, pins, {})
    assert records == []


def test_multiple_apps_are_each_compared_independently() -> None:
    apps = [
        _app("CCleaner 7", "7.9.0", winget_id="Piriform.CCleaner"),
        _app("Flask App Runtime", "2.0.1", winget_id=None),
    ]
    pins = [_pin("flask app runtime", "==2.0.1")]
    lookups = {"Piriform.CCleaner": _available("Piriform.CCleaner", "7.10.0")}

    records = compare(apps, pins, lookups)
    assert len(records) == 2

    by_name = {r.name: r for r in records}
    assert by_name["CCleaner 7"].update_delta == "minor"
    assert by_name["CCleaner 7"].is_pinned is False
    assert by_name["Flask App Runtime"].is_pinned is True
    assert by_name["Flask App Runtime"].version_source_available is False


# Built with assistance from Claude Code by Anthropic.
