#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the driver scanner.

Mocks verdict.drivers.driver_scanner._connect_wmi so these tests never
touch the real WMI service — COM objects aren't reliably mockable via
simple stand-ins otherwise, so the fakes here are plain Python objects
shaped like the WMI result rows this module actually reads attributes
off of (duck-typed, same pattern win32com's COM wrapper objects present
to calling code).
"""

from __future__ import annotations

from unittest.mock import patch

from verdict.drivers.driver_scanner import scan_drivers


class _FakeWmiRow:
    def __init__(self, **kwargs) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)


def test_scan_drivers_parses_real_looking_rows() -> None:
    rows = [
        _FakeWmiRow(
            DeviceName="NVIDIA GeForce RTX 4070",
            DriverVersion="32.0.15.6614",
            Manufacturer="NVIDIA",
            DeviceID="PCI\\VEN_10DE&DEV_2786",
            DriverDate="20250601000000.000000+000",
            IsSigned=True,
        )
    ]
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = rows
        drivers = scan_drivers()

    assert len(drivers) == 1
    driver = drivers[0]
    assert driver.device_name == "NVIDIA GeForce RTX 4070"
    assert driver.driver_version == "32.0.15.6614"
    assert driver.vendor_hint == "nvidia"
    assert driver.is_signed is True


def test_scan_drivers_skips_rows_with_no_device_name() -> None:
    rows = [
        _FakeWmiRow(DeviceName=None, DriverVersion="1.0", Manufacturer="X", DeviceID="A", DriverDate=None, IsSigned=None),
        _FakeWmiRow(DeviceName="Real Device", DriverVersion="1.0", Manufacturer="X", DeviceID="B", DriverDate=None, IsSigned=None),
    ]
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = rows
        drivers = scan_drivers()

    assert len(drivers) == 1
    assert drivers[0].device_name == "Real Device"


def test_scan_drivers_missing_optional_fields_become_none_not_crash() -> None:
    """Real WMI rows can have blank string fields for DriverVersion,
    Manufacturer, DriverDate — must normalize empty string to None, not
    propagate an empty string as if it were meaningful data."""
    rows = [
        _FakeWmiRow(DeviceName="Some Device", DriverVersion="", Manufacturer="", DeviceID="", DriverDate="", IsSigned=None)
    ]
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = rows
        drivers = scan_drivers()

    driver = drivers[0]
    assert driver.driver_version is None
    assert driver.manufacturer is None
    assert driver.driver_date is None
    assert driver.is_signed is None


def test_scan_drivers_wmi_connection_failure_returns_empty_not_crash() -> None:
    """WMI unavailable (service stopped, permissions, non-Windows dev
    environment) must fail closed to an empty list — never raise up
    through the pipeline and crash the whole scan."""
    with patch("verdict.drivers.driver_scanner._connect_wmi", side_effect=Exception("COM error")):
        drivers = scan_drivers()
    assert drivers == []


def test_scan_drivers_query_failure_returns_empty_not_crash() -> None:
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.side_effect = Exception("query failed")
        drivers = scan_drivers()
    assert drivers == []


def test_scan_drivers_empty_result_returns_empty_list() -> None:
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = []
        drivers = scan_drivers()
    assert drivers == []


def test_scan_drivers_excludes_known_synthetic_device_classes() -> None:
    """Real-world case found via live testing on this machine: 270 raw
    WMI rows survived the DeviceName filter alone, the majority being
    synthetic/virtual entries (SOFTWAREDEVICE, VOLUMESNAPSHOT, SYSTEM,
    etc.) rather than physical hardware. These must be excluded so real
    drivers (GPU, network, audio) aren't buried."""
    rows = [
        _FakeWmiRow(
            DeviceName="Generic software device", DriverVersion="10.0", Manufacturer="Microsoft",
            DeviceID="A", DriverDate=None, IsSigned=True, DeviceClass="SOFTWAREDEVICE",
        ),
        _FakeWmiRow(
            DeviceName="NVIDIA GeForce RTX 4070", DriverVersion="32.0", Manufacturer="NVIDIA",
            DeviceID="B", DriverDate=None, IsSigned=True, DeviceClass="DISPLAY",
        ),
    ]
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = rows
        drivers = scan_drivers()

    names = {d.device_name for d in drivers}
    assert names == {"NVIDIA GeForce RTX 4070"}


def test_scan_drivers_unrecognized_device_class_is_kept_not_dropped() -> None:
    """The exclusion list fails OPEN: an unrecognized DeviceClass must
    still be included by default, so a real hardware category this
    project hasn't seen yet is never silently dropped by an incomplete
    exclusion list."""
    rows = [
        _FakeWmiRow(
            DeviceName="Some New Hardware Category", DriverVersion="1.0", Manufacturer="X",
            DeviceID="A", DriverDate=None, IsSigned=None, DeviceClass="SOMETHING_NEW_AND_UNSEEN",
        )
    ]
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = rows
        drivers = scan_drivers()
    assert len(drivers) == 1


def test_scan_drivers_missing_device_class_attribute_is_kept() -> None:
    """A row lacking DeviceClass entirely (getattr default) must not
    crash and must not be excluded — same fail-open principle."""
    rows = [
        _FakeWmiRow(DeviceName="No Class Field", DriverVersion="1.0", Manufacturer="X", DeviceID="A", DriverDate=None, IsSigned=None)
    ]
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = rows
        drivers = scan_drivers()
    assert len(drivers) == 1


def test_scan_drivers_is_signed_false_is_preserved_not_treated_as_none() -> None:
    """IsSigned=False (WMI reports False, not None) must be preserved
    distinctly from 'unknown' — an explicitly unsigned driver is
    different information from 'we don't know'."""
    rows = [
        _FakeWmiRow(DeviceName="Unsigned Driver", DriverVersion="1.0", Manufacturer="X", DeviceID="A", DriverDate=None, IsSigned=False)
    ]
    with patch("verdict.drivers.driver_scanner._connect_wmi") as mock_connect:
        mock_connect.return_value.ExecQuery.return_value = rows
        drivers = scan_drivers()
    assert drivers[0].is_signed is False


# Built with assistance from Claude Code by Anthropic.
