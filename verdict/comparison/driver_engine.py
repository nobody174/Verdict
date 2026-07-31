#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Comparison Engine, driver extension — Phase 2.

Pure logic, no I/O — same discipline as engine.py. Takes the outputs of
the Driver Scanner (verdict/drivers/driver_scanner.py) and a Driver
Version Source (verdict/drivers/vendor_sources.py) and produces one
DriverComparisonRecord per installed driver.

Kept as a separate module from comparison/engine.py rather than one
function handling both domains, because the driver and software records
have genuinely different shapes (no pin concept for drivers) — forcing
them through one function would mean either a lot of Optional fields
that are always None for one domain, or conditional logic branching on
"is this a driver or an app" inside what's supposed to be a pure mapping
function. Two small, honest functions beat one function pretending the
two domains are more alike than they are.
"""

from __future__ import annotations

from verdict.comparison.version_math import compare_versions
from verdict.models import BreakingChangeRisk, DriverComparisonRecord, DriverVersionLookup, InstalledDriver


def _breaking_change_risk_for(update_delta: str, version_source_available: bool) -> BreakingChangeRisk:
    """Identical heuristic to comparison/engine.py's software version —
    kept as a literal duplicate rather than a shared import, since driver
    risk characteristics (a bad GPU driver can cause a black screen; a
    bad patch-level audio driver update rarely does) may legitimately
    need to diverge from the software heuristic in a future pass, and a
    premature shared abstraction would make that harder, not easier.
    """
    if not version_source_available:
        return "unknown"
    if update_delta == "major":
        return "high"
    if update_delta == "minor":
        return "medium"
    if update_delta in ("patch", "none"):
        return "low"
    return "unknown"


def compare_drivers(
    installed_drivers: list[InstalledDriver],
    version_lookups: dict[str, DriverVersionLookup],
) -> list[DriverComparisonRecord]:
    """Produces one DriverComparisonRecord per installed driver.

    ``version_lookups`` is keyed by device_id — same "caller already did
    the I/O, this function only maps data" contract as compare() in
    comparison/engine.py. A device_id missing from version_lookups is
    treated identically to an explicit available=False entry, never as
    an error or as 'up to date'.
    """
    records: list[DriverComparisonRecord] = []

    for driver in installed_drivers:
        lookup = version_lookups.get(driver.device_id)
        version_source_available = bool(lookup and lookup.available)
        latest_version = lookup.latest_version if version_source_available else None

        update_delta = compare_versions(driver.driver_version, latest_version)
        breaking_change_risk = _breaking_change_risk_for(update_delta, version_source_available)

        records.append(
            DriverComparisonRecord(
                device_name=driver.device_name,
                device_id=driver.device_id,
                manufacturer=driver.manufacturer,
                vendor_hint=driver.vendor_hint,
                installed_version=driver.driver_version,
                latest_version=latest_version,
                version_source_available=version_source_available,
                is_signed=driver.is_signed,
                breaking_change_risk=breaking_change_risk,
                update_delta=update_delta,
            )
        )

    return records


# Built with assistance from Claude Code by Anthropic.
