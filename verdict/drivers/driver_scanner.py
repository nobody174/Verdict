#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Driver/hardware Scanner — Phase 2, ARCHITECTURE.md section 5.

Queries WMI's Win32_PnPSignedDriver class for installed hardware drivers.
This is a read-only WMI query, the driver-domain equivalent of the
System Scanner's registry read — it never writes to WMI, the registry,
or any driver store. Per CLAUDE.md's hard rule, nothing in Phase 2
touches the Act step; this module answers "what's installed," nothing
more.

Uses win32com.client (pywin32, already a project dependency via
ARCHITECTURE.md's stated tech stack) rather than the third-party `wmi`
package, to avoid adding a new dependency for a single query.
"""

from __future__ import annotations

from verdict.drivers.vendor_hints import classify_vendor
from verdict.models import InstalledDriver

_WMI_QUERY = (
    "SELECT DeviceName, DriverVersion, Manufacturer, DeviceID, "
    "DriverDate, IsSigned, DeviceClass FROM Win32_PnPSignedDriver "
    "WHERE DeviceName IS NOT NULL"
)

# Win32_PnPSignedDriver surfaces a large amount of non-hardware "device"
# noise by Windows convention — virtual/software-only entries that no
# user would ever think of as "a driver to update." Confirmed via live
# testing on a real machine: 270 raw rows survived the DeviceName filter
# alone, the large majority being entries like "Generic software device"
# (DeviceClass SOFTWAREDEVICE) repeated dozens of times, plus
# VOLUMESNAPSHOT (Volume Shadow Copy internals), SYSTEM (RDP redirector
# buses and similar), COMPUTER, PRINTQUEUE, and DIGITALMEDIADEVICES
# placeholder rows. None of these correspond to a physical or
# user-updatable component — presenting all 270 would bury the handful
# of drivers (GPU, network, audio, peripherals) a user actually cares
# about. This mirrors the System Scanner's precedent of excluding
# "Windows Driver Package - ..." registry noise
# (verdict/scanner/registry_scanner.py). It is a noise filter, not a
# security boundary: a DeviceClass absent from this list is included by
# default (fail OPEN to "show it"), so nothing physical is ever silently
# dropped by an incomplete exclusion list — only classes confirmed to be
# synthetic/virtual are named here.
_EXCLUDED_DEVICE_CLASSES = frozenset(
    {
        "SOFTWAREDEVICE",
        "VOLUMESNAPSHOT",
        "VOLUME",
        "PRINTQUEUE",
        "SYSTEM",
        "COMPUTER",
        "DIGITALMEDIADEVICES",
    }
)


def _connect_wmi():
    """Isolated so tests can monkeypatch this single call rather than
    the whole win32com import chain, which isn't safely mockable in a
    portable way otherwise (COM objects aren't plain Python objects)."""
    import win32com.client

    return win32com.client.GetObject("winmgmts:")


def scan_drivers() -> list[InstalledDriver]:
    """Enumerates installed drivers via WMI.

    Returns an empty list — never raises — if WMI is unavailable or the
    query fails, consistent with scan_winget()'s fail-closed contract in
    verdict/scanner/winget_scanner.py: callers must treat an empty
    result as "no driver data," not "zero drivers installed," per the
    Trust Model (ARCHITECTURE.md 4).

    Entries with no DeviceName are excluded at the query level (WHERE
    clause). Entries whose DeviceClass is a known-synthetic/virtual class
    (see _EXCLUDED_DEVICE_CLASSES above) are excluded after the query —
    same rationale as the System Scanner's "Windows Driver Package"
    registry-noise filter: real physical hardware, not internal Windows
    plumbing that happens to register the same way.
    """
    try:
        wmi_service = _connect_wmi()
        results = wmi_service.ExecQuery(_WMI_QUERY)
    except Exception:
        # WMI COM errors surface as generic pywin32 com_error, which
        # doesn't have a narrow importable exception type worth pinning
        # to here — any failure to query must fail closed to "no driver
        # data available," never a partial/crashed scan.
        return []

    drivers: list[InstalledDriver] = []
    for entry in results:
        device_name = getattr(entry, "DeviceName", None)
        if not device_name:
            continue

        device_class = getattr(entry, "DeviceClass", None)
        if device_class and device_class.upper() in _EXCLUDED_DEVICE_CLASSES:
            continue

        device_id = getattr(entry, "DeviceID", None) or ""
        manufacturer = getattr(entry, "Manufacturer", None)
        driver_version = getattr(entry, "DriverVersion", None)
        driver_date = getattr(entry, "DriverDate", None)
        is_signed_raw = getattr(entry, "IsSigned", None)
        is_signed = bool(is_signed_raw) if is_signed_raw is not None else None

        drivers.append(
            InstalledDriver(
                device_name=device_name,
                driver_version=driver_version or None,
                manufacturer=manufacturer or None,
                device_id=device_id,
                driver_date=driver_date or None,
                is_signed=is_signed,
                vendor_hint=classify_vendor(manufacturer, device_name),
            )
        )

    return drivers


# Built with assistance from Claude Code by Anthropic.
