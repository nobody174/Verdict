#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the driver Comparison Engine
extension (verdict/comparison/driver_engine.py).

Mirrors tests/test_comparison_engine.py's discipline for the driver
domain: every uncertain input must produce an honest 'unknown'/False
output, never a guess, per the Trust Model (ARCHITECTURE.md 4).
"""

from __future__ import annotations

from verdict.comparison.driver_engine import compare_drivers
from verdict.models import DriverVersionLookup, InstalledDriver


def _driver(
    device_name: str = "NVIDIA GeForce RTX 3060",
    driver_version: str | None = "32.0.15.0",
    device_id: str = "PCI\\VEN_10DE&DEV_2504",
    vendor_hint: str = "nvidia",
    is_signed: bool | None = True,
) -> InstalledDriver:
    return InstalledDriver(
        device_name=device_name,
        driver_version=driver_version,
        manufacturer="NVIDIA",
        device_id=device_id,
        driver_date="20260101000000.000000+000",
        is_signed=is_signed,
        vendor_hint=vendor_hint,
    )


def _lookup(device_id: str, latest_version: str, available: bool = True, source: str = "nvidia") -> DriverVersionLookup:
    return DriverVersionLookup(device_id=device_id, latest_version=latest_version, available=available, source=source)


def test_no_drivers_returns_no_records() -> None:
    assert compare_drivers([], {}) == []


def test_driver_with_no_lookup_entry_is_unavailable() -> None:
    """A device_id absent entirely from version_lookups (e.g. the caller
    never queried it) must resolve identically to an explicit
    available=False entry — never crash, never assume up to date."""
    drivers = [_driver()]
    records = compare_drivers(drivers, {})
    assert records[0].version_source_available is False
    assert records[0].latest_version is None
    assert records[0].update_delta == "unknown"


def test_explicit_unavailable_lookup_is_respected() -> None:
    drivers = [_driver()]
    lookups = {"PCI\\VEN_10DE&DEV_2504": _lookup("PCI\\VEN_10DE&DEV_2504", "33.0.0.0", available=False)}
    records = compare_drivers(drivers, lookups)
    assert records[0].version_source_available is False
    assert records[0].latest_version is None


def test_up_to_date_driver_produces_none_delta() -> None:
    drivers = [_driver(driver_version="32.0.15.0")]
    lookups = {"PCI\\VEN_10DE&DEV_2504": _lookup("PCI\\VEN_10DE&DEV_2504", "32.0.15.0")}
    records = compare_drivers(drivers, lookups)
    assert records[0].update_delta == "none"


def test_major_delta_flagged_high_risk() -> None:
    drivers = [_driver(driver_version="32.0.15.0")]
    lookups = {"PCI\\VEN_10DE&DEV_2504": _lookup("PCI\\VEN_10DE&DEV_2504", "33.0.0.0")}
    records = compare_drivers(drivers, lookups)
    assert records[0].update_delta == "major"
    assert records[0].breaking_change_risk == "high"


def test_minor_delta_flagged_medium_risk() -> None:
    drivers = [_driver(driver_version="32.0.15.0")]
    lookups = {"PCI\\VEN_10DE&DEV_2504": _lookup("PCI\\VEN_10DE&DEV_2504", "32.1.0.0")}
    records = compare_drivers(drivers, lookups)
    assert records[0].update_delta == "minor"
    assert records[0].breaking_change_risk == "medium"


def test_no_installed_version_yields_unknown_delta() -> None:
    drivers = [_driver(driver_version=None)]
    lookups = {"PCI\\VEN_10DE&DEV_2504": _lookup("PCI\\VEN_10DE&DEV_2504", "33.0.0.0")}
    records = compare_drivers(drivers, lookups)
    assert records[0].update_delta == "unknown"
    assert records[0].breaking_change_risk == "unknown"


def test_is_signed_and_vendor_hint_pass_through_unchanged() -> None:
    drivers = [_driver(is_signed=False, vendor_hint="amd")]
    records = compare_drivers(drivers, {})
    assert records[0].is_signed is False
    assert records[0].vendor_hint == "amd"


def test_is_signed_none_passes_through_as_none_not_false() -> None:
    """Unknown signing status must stay distinct from 'confirmed
    unsigned' all the way through the comparison layer."""
    drivers = [_driver(is_signed=None)]
    records = compare_drivers(drivers, {})
    assert records[0].is_signed is None


def test_multiple_drivers_compared_independently() -> None:
    drivers = [
        _driver(device_name="GPU", device_id="A", driver_version="1.0.0"),
        _driver(device_name="NIC", device_id="B", driver_version="2.0.0"),
    ]
    lookups = {
        "A": _lookup("A", "2.0.0"),
    }
    records = compare_drivers(drivers, lookups)
    by_name = {r.device_name: r for r in records}
    assert by_name["GPU"].update_delta == "major"
    assert by_name["NIC"].version_source_available is False


# Built with assistance from Claude Code by Anthropic.
