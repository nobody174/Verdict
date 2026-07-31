#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the driver Verdict Logic extension
(evaluate_driver / evaluate_all_drivers in verdict/verdict_logic.py).

Same non-negotiable rule as the software path: every DriverVerdict must
carry a non-empty, plain-English reason. Also specifically attacks the
driver-only signing-status dimension (is_signed True/False/None), since
that's a risk axis the software verdict path has no equivalent of.
"""

from __future__ import annotations

import pytest

from verdict.models import DriverComparisonRecord
from verdict.verdict_logic import evaluate_all_drivers, evaluate_driver


def _record(
    device_name: str = "NVIDIA GeForce RTX 3060",
    installed_version: str | None = "32.0.15.0",
    device_id: str = "PCI\\VEN_10DE&DEV_2504",
    manufacturer: str | None = "NVIDIA",
    vendor_hint: str = "nvidia",
    latest_version: str | None = None,
    version_source_available: bool = False,
    is_signed: bool | None = True,
    breaking_change_risk: str = "unknown",
    update_delta: str = "unknown",
) -> DriverComparisonRecord:
    return DriverComparisonRecord(
        device_name=device_name,
        installed_version=installed_version,
        device_id=device_id,
        manufacturer=manufacturer,
        vendor_hint=vendor_hint,
        latest_version=latest_version,
        version_source_available=version_source_available,
        is_signed=is_signed,
        breaking_change_risk=breaking_change_risk,
        update_delta=update_delta,
    )


_ALL_SCENARIOS = [
    _record(version_source_available=False),
    _record(version_source_available=True, latest_version="32.0.15.0", update_delta="none"),
    _record(version_source_available=True, latest_version="99.0.0", update_delta="unknown"),
    _record(version_source_available=True, latest_version="33.0.0.0", update_delta="major", breaking_change_risk="high"),
    _record(version_source_available=True, latest_version="32.1.0.0", update_delta="minor", breaking_change_risk="medium"),
    _record(version_source_available=True, latest_version="32.0.16.0", update_delta="patch", breaking_change_risk="low"),
]


@pytest.mark.parametrize("record", _ALL_SCENARIOS)
def test_every_driver_verdict_has_a_non_empty_reason(record: DriverComparisonRecord) -> None:
    verdict = evaluate_driver(record)
    assert verdict.reason is not None
    assert verdict.reason.strip() != ""
    assert len(verdict.reason) > 10


@pytest.mark.parametrize("record", _ALL_SCENARIOS)
def test_driver_reason_mentions_the_device_name(record: DriverComparisonRecord) -> None:
    verdict = evaluate_driver(record)
    assert record.device_name in verdict.reason


def test_no_version_source_is_dismissed_currently_the_universal_outcome() -> None:
    """Per DRIVER_SOURCING.md, only NoOpDriverVersionSource ships in this
    pass, so version_source_available is currently always False for
    every real driver — this is the honest, expected outcome, not a bug.
    The reason must make the 'no source wired up yet' explanation
    explicit rather than reading like a generic dead end."""
    record = _record(version_source_available=False)
    verdict = evaluate_driver(record)
    assert verdict.label == "Dismissed"
    assert "version source" in verdict.reason.lower()


def test_up_to_date_driver_is_dismissed() -> None:
    record = _record(version_source_available=True, latest_version="32.0.15.0", update_delta="none")
    verdict = evaluate_driver(record)
    assert verdict.label == "Dismissed"
    assert "32.0.15.0" in verdict.reason


def test_major_driver_update_is_caution() -> None:
    record = _record(
        version_source_available=True,
        latest_version="33.0.0.0",
        update_delta="major",
        breaking_change_risk="high",
    )
    verdict = evaluate_driver(record)
    assert verdict.label == "Proceed with Caution"


def test_unknown_delta_driver_update_is_caution_not_safe() -> None:
    record = _record(version_source_available=True, latest_version="99.0.0", update_delta="unknown")
    verdict = evaluate_driver(record)
    assert verdict.label == "Proceed with Caution"


def test_minor_signed_driver_update_is_safe_to_update() -> None:
    record = _record(
        version_source_available=True,
        latest_version="32.1.0.0",
        update_delta="minor",
        breaking_change_risk="medium",
        is_signed=True,
    )
    verdict = evaluate_driver(record)
    assert verdict.label == "Safe to Update"


def test_patch_unsigned_driver_update_is_caution_not_safe() -> None:
    """Driver-specific risk axis with no software equivalent: an
    unsigned driver must not be waved through as 'Safe to Update' just
    because the version delta itself looks small. Signing status is an
    independent risk signal."""
    record = _record(
        version_source_available=True,
        latest_version="32.0.16.0",
        update_delta="patch",
        breaking_change_risk="low",
        is_signed=False,
    )
    verdict = evaluate_driver(record)
    assert verdict.label == "Proceed with Caution"
    assert "unsigned" in verdict.reason.lower()


def test_patch_unknown_signing_status_driver_update_is_caution_not_safe() -> None:
    """Unknown signing status (WMI didn't report IsSigned) must also not
    be treated as equivalent to 'confirmed signed' — same Trust Model
    discipline as is_signed=False, just a different honest phrase."""
    record = _record(
        version_source_available=True,
        latest_version="32.0.16.0",
        update_delta="patch",
        breaking_change_risk="low",
        is_signed=None,
    )
    verdict = evaluate_driver(record)
    assert verdict.label == "Proceed with Caution"
    assert "signing status" in verdict.reason.lower() or "couldn't be determined" in verdict.reason.lower()


def test_patch_signed_driver_update_is_safe_to_update() -> None:
    record = _record(
        version_source_available=True,
        latest_version="32.0.16.0",
        update_delta="patch",
        breaking_change_risk="low",
        is_signed=True,
    )
    verdict = evaluate_driver(record)
    assert verdict.label == "Safe to Update"
    assert "unsigned" not in verdict.reason.lower()


def test_evaluate_all_drivers_processes_each_record_independently() -> None:
    records = [
        _record(device_name="GPU", version_source_available=False),
        _record(
            device_name="NIC",
            version_source_available=True,
            latest_version="32.0.15.0",
            update_delta="none",
        ),
    ]
    verdicts = evaluate_all_drivers(records)
    by_name = {v.device_name: v for v in verdicts}
    assert by_name["GPU"].label == "Dismissed"
    assert by_name["NIC"].label == "Dismissed"


def test_evaluate_all_drivers_empty_input_returns_empty_output() -> None:
    assert evaluate_all_drivers([]) == []


# Built with assistance from Claude Code by Anthropic.
