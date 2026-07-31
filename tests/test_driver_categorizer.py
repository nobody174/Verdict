#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for driver hardware-class categorization.

Key case: device_id prefix (bus type) must NEVER be used as a
classification signal — a WAN network miniport and an audio DSP can share
the same 'SWD\\' prefix on real hardware (confirmed on this project's own
test machine), so trusting it would silently misclassify devices."""

from __future__ import annotations

from verdict.categorization.driver_categorizer import categorize_driver
from verdict.models import InstalledDriver


def _driver(
    device_name: str,
    *,
    manufacturer: str | None = None,
    device_id: str = "SWD\\TEST\\0000",
) -> InstalledDriver:
    return InstalledDriver(
        device_name=device_name,
        driver_version="1.0",
        manufacturer=manufacturer,
        device_id=device_id,
        driver_date=None,
        is_signed=None,
        vendor_hint="unknown",
    )


class TestCategorizeDriver:
    def test_gpu_is_display(self) -> None:
        d = _driver("NVIDIA GeForce RTX 3060", manufacturer="NVIDIA")
        assert categorize_driver(d) == "Display"

    def test_gpu_bundled_audio_is_display_not_audio(self) -> None:
        """NVIDIA/AMD HDMI-audio and RTX Voice devices update alongside
        the graphics driver — classified with it, not as generic Audio."""
        d = _driver("NVIDIA High Definition Audio", manufacturer="NVIDIA")
        assert categorize_driver(d) == "Display"

    def test_realtek_ethernet_is_network(self) -> None:
        d = _driver("Realtek PCIe 2.5GbE Family Controller", manufacturer="Realtek")
        assert categorize_driver(d) == "Network"

    def test_wan_miniport_is_network_despite_swd_prefix(self) -> None:
        """The device_id prefix trap: this and the audio DSP below share
        the same 'SWD\\' bus-type prefix on real hardware, so the
        classifier must be using device_name, not device_id, or this
        would misclassify."""
        d = _driver("WAN Miniport (IPv6)", device_id="SWD\\MSRRAS\\MS_NDISWANIPV6")
        assert categorize_driver(d) == "Network"

    def test_voice_clarity_is_audio_despite_swd_prefix(self) -> None:
        """Same 'SWD\\' prefix as the WAN miniport above — proves the
        classifier isn't using device_id for its decision."""
        d = _driver(
            "Voice Clarity",
            device_id=r"SWD\DRIVERENUM\{96BEDF2C-18CB-4A15-B821-5E95ED0FEA61}#VOCAEF",
        )
        assert categorize_driver(d) == "Audio"

    def test_realtek_hd_audio_is_audio(self) -> None:
        d = _driver("Realtek High Definition Audio", manufacturer="Realtek")
        assert categorize_driver(d) == "Audio"

    def test_nvme_controller_is_storage(self) -> None:
        d = _driver("Standard NVM Express Controller")
        assert categorize_driver(d) == "Storage"

    def test_disk_drive_is_storage(self) -> None:
        d = _driver("Disk drive")
        assert categorize_driver(d) == "Storage"

    def test_razer_mouse_is_input(self) -> None:
        d = _driver("Razer DeathAdder V2", manufacturer="Razer Inc")
        assert categorize_driver(d) == "Input"

    def test_hid_keyboard_is_input(self) -> None:
        d = _driver("HID Keyboard Device")
        assert categorize_driver(d) == "Input"

    def test_amd_processor_is_chipset(self) -> None:
        d = _driver("AMD Processor", manufacturer="Advanced Micro Devices, Inc")
        assert categorize_driver(d) == "Chipset"

    def test_usb_root_hub_is_chipset(self) -> None:
        d = _driver("USB Root Hub (USB 3.0)")
        assert categorize_driver(d) == "Chipset"

    def test_unrecognized_device_is_other_not_a_guess(self) -> None:
        """The core requirement: no confident signal means 'Other', never
        a forced classification into an unrelated bucket."""
        d = _driver("XVDD SCSI Miniport")
        assert categorize_driver(d) == "Other"

    def test_bluetooth_generic_device_is_network(self) -> None:
        """Bluetooth is classified as Network per this module's marker
        list — a deliberate choice: Bluetooth is a wireless communication
        technology, closer to Network than any other fixed category, even
        though a specific Bluetooth profile (e.g. audio-over-BT) blurs
        the line. Documented here so the choice is visible, not silently
        arbitrary."""
        d = _driver("Bluetooth Device (Personal Area Network)")
        assert categorize_driver(d) == "Network"

    def test_missing_manufacturer_does_not_crash(self) -> None:
        d = _driver("Some Unknown Device", manufacturer=None)
        assert categorize_driver(d) == "Other"

    def test_matching_is_case_insensitive(self) -> None:
        d = _driver("nvidia geforce rtx 4090")
        assert categorize_driver(d) == "Display"


# Built with assistance from Claude Code by Anthropic.
