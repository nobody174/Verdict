#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for the Phase 2 Driver Version Source scaffold.

Per DRIVER_SOURCING.md, no live vendor scraper ships in this pass —
NoOpDriverVersionSource is the only implementation, and it must always
report unavailable, honestly, for every input. These tests exist to lock
that contract in so a future change can't accidentally make this
'no-op' source start fabricating data.
"""

from __future__ import annotations

from verdict.drivers.vendor_sources import NoOpDriverVersionSource
from verdict.models import InstalledDriver


def _driver(
    device_name: str = "NVIDIA GeForce RTX 3060",
    device_id: str = "PCI\\VEN_10DE&DEV_2504",
    vendor_hint: str = "nvidia",
) -> InstalledDriver:
    return InstalledDriver(
        device_name=device_name,
        driver_version="32.0.16.1047",
        manufacturer="NVIDIA",
        device_id=device_id,
        driver_date="20260519000000.000000+000",
        is_signed=True,
        vendor_hint=vendor_hint,
    )


def test_noop_source_always_reports_unavailable() -> None:
    source = NoOpDriverVersionSource()
    result = source.latest_version_for(_driver())
    assert result.available is False
    assert result.latest_version is None


def test_noop_source_reports_unavailable_for_any_vendor_hint() -> None:
    """Even a recognized vendor (nvidia/amd/intel/asus/realtek) must not
    get special-cased into a fabricated answer — the whole point of
    NoOpDriverVersionSource is that nothing is live yet, regardless of
    how confidently we could classify the vendor."""
    source = NoOpDriverVersionSource()
    for vendor in ("nvidia", "amd", "intel", "asus", "realtek", "unknown"):
        result = source.latest_version_for(_driver(vendor_hint=vendor))
        assert result.available is False, f"vendor={vendor} must still be unavailable"


def test_noop_source_preserves_device_id_for_traceability() -> None:
    """Even though the lookup is always unavailable, the result must
    still identify which device it's about — the UI needs this to
    correlate the lookup result back to the right InstalledDriver."""
    source = NoOpDriverVersionSource()
    driver = _driver(device_id="PCI\\VEN_10DE&DEV_2504&SUBSYS_881D1043")
    result = source.latest_version_for(driver)
    assert result.device_id == "PCI\\VEN_10DE&DEV_2504&SUBSYS_881D1043"


def test_noop_source_marks_itself_distinctly_as_source_none() -> None:
    """'none' as the source string is intentional — it lets a future
    caller distinguish 'no vendor source has been wired up yet' from a
    real adapter (e.g. 'nvidia') that queried and legitimately came back
    empty. Locking this string in since UI/logging code may key off it."""
    source = NoOpDriverVersionSource()
    result = source.latest_version_for(_driver())
    assert result.source == "none"


# Built with assistance from Claude Code by Anthropic.
