#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Gathers the 'This Computer' TL:DR panel data — UX_SPEC.md 2.1.

Uses psutil for CPU/RAM/storage (simpler and more directly suited to
these queries than WMI) and win32com WMI for GPU/OS-build/device-name,
following the same win32com.client.GetObject("winmgmts:") pattern already
established in verdict/drivers/driver_scanner.py.

Every individual query is wrapped so one failing source (e.g. WMI
unavailable in a restricted environment) degrades only that field to
None, never crashes the whole summary or silently fabricates a value —
the same Trust Model discipline as the rest of this project
(ARCHITECTURE.md 4).
"""

from __future__ import annotations

import platform
import socket

import psutil

from verdict.models import SystemSummary

_BYTES_PER_GB = 1024**3


def _safe(fn):
    try:
        return fn()
    except Exception:
        # Broad except is deliberate here: this module's entire contract
        # is "a failing source becomes None, never a crash or a guess."
        # Narrowing to specific exception types would mean an
        # unanticipated failure mode (a WMI COM error class not yet seen,
        # a psutil platform quirk) takes down the whole panel instead of
        # just one field — the opposite of what SystemSummary promises.
        return None


def _device_name() -> str | None:
    return _safe(socket.gethostname)


def _cpu_model() -> str | None:
    def query():
        import win32com.client

        wmi = win32com.client.GetObject("winmgmts:")
        for cpu in wmi.InstancesOf("Win32_Processor"):
            name = getattr(cpu, "Name", None)
            if name:
                # WMI pads this field with trailing whitespace on real
                # hardware (confirmed on this project's test machine) —
                # strip it so the UI doesn't render a visible gap.
                return str(name).strip()
        return None

    result = _safe(query)
    # platform.processor() is a fallback, not the primary source: it
    # returns a raw identifier string ("AMD64 Family 25 Model 33 Stepping
    # 0, AuthenticAMD") rather than a human-readable name — confirmed
    # while testing this module against real hardware, where WMI's
    # Win32_Processor.Name correctly returned "AMD Ryzen 7 5800X 8-Core
    # Processor". Only used if WMI is unavailable.
    if result is not None:
        return result
    return _safe(lambda: platform.processor() or None)


def _ram_gb() -> tuple[float | None, float | None]:
    def query():
        mem = psutil.virtual_memory()
        total = round(mem.total / _BYTES_PER_GB, 1)
        used = round((mem.total - mem.available) / _BYTES_PER_GB, 1)
        return total, used

    result = _safe(query)
    return result if result is not None else (None, None)


def _storage_gb() -> tuple[float | None, float | None]:
    def query():
        usage = psutil.disk_usage("C:\\")
        total = round(usage.total / _BYTES_PER_GB, 1)
        free = round(usage.free / _BYTES_PER_GB, 1)
        return total, free

    result = _safe(query)
    return result if result is not None else (None, None)


def _storage_model() -> str | None:
    def query():
        import win32com.client

        wmi = win32com.client.GetObject("winmgmts:")
        for disk in wmi.InstancesOf("Win32_DiskDrive"):
            model = getattr(disk, "Model", None)
            if model:
                return str(model)
        return None

    return _safe(query)


def _gpu_model() -> str | None:
    def query():
        import win32com.client

        wmi = win32com.client.GetObject("winmgmts:")
        for adapter in wmi.InstancesOf("Win32_VideoController"):
            name = getattr(adapter, "Name", None)
            if name:
                return str(name)
        return None

    return _safe(query)


# platform.win32_edition() returns Windows' internal SKU codes, not
# display names a user would recognize — e.g. "Core" for what every
# Windows UI and Microsoft's own docs call "Home". Confirmed on this
# project's own test machine. Only mapping the well-documented common
# cases here; an edition code not in this map is shown as-is rather than
# guessed at, consistent with this project's Trust Model.
_EDITION_DISPLAY_NAMES = {
    "Core": "Home",
    "Professional": "Pro",
    "ProfessionalWorkstation": "Pro for Workstations",
    "Enterprise": "Enterprise",
    "Education": "Education",
}


def _os_version_and_build() -> tuple[str | None, str | None]:
    def query():
        raw_edition = platform.win32_edition() if hasattr(platform, "win32_edition") else None
        edition = _EDITION_DISPLAY_NAMES.get(raw_edition, raw_edition) if raw_edition else None
        release = platform.release()
        version_str = f"Windows {release}" + (f" {edition}" if edition else "")
        build = platform.version()
        return version_str, build

    result = _safe(query)
    return result if result is not None else (None, None)


def get_system_summary() -> SystemSummary:
    """Gathers everything for the 'This Computer' panel. Never raises —
    every field independently degrades to None on failure, per this
    module's docstring."""
    ram_total, ram_used = _ram_gb()
    storage_total, storage_free = _storage_gb()
    os_version, os_build = _os_version_and_build()

    return SystemSummary(
        device_name=_device_name(),
        cpu_model=_cpu_model(),
        ram_total_gb=ram_total,
        ram_used_gb=ram_used,
        gpu_model=_gpu_model(),
        storage_model=_storage_model(),
        storage_free_gb=storage_free,
        storage_total_gb=storage_total,
        os_version=os_version,
        os_build=os_build,
    )


# Built with assistance from Claude Code by Anthropic.
