#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Hardware-class categorization for drivers — UX_SPEC.md 1.

Unlike the software categorizer (categorizer.py), this classifies by a
much more literal signal: what kind of hardware a driver belongs to. No
override store exists here — per UX_SPEC.md 1, DriverCategory has no
'Uncategorized' state; unrecognized devices land in 'Other' rather than
needing a user correction, since Section 3 of that spec treats driver
classification as non-fuzzy by design.

Classification is based on device_name/manufacturer substring matching,
NOT the device_id prefix (e.g. 'SWD\\', 'ACPI\\', 'ROOT\\'). That prefix
is a bus type, not a hardware class — confirmed by inspecting real driver
data from this project's own test machine, where both a WAN network
miniport and an audio DSP ("Voice Clarity") share the 'SWD\\' prefix.
Trusting the prefix would have been a false signal dressed up as
reliable, the same trap this project has avoided elsewhere (see
winget_scanner.py's ARP-id exclusion).
"""

from __future__ import annotations

from verdict.models import DriverCategory, InstalledDriver

_DISPLAY_MARKERS = (
    "nvidia geforce",
    "nvidia rtx",
    "radeon",
    "amd graphics",
    "intel(r) uhd graphics",
    "intel(r) iris",
    "generic pnp monitor",
    "monitor",
    # External display model-number patterns (e.g. "AOC 2770G4") have no
    # reliable generic keyword — these are literal monitor model names,
    # confirmed against this project's own test machine's two real
    # displays. Not a general solution (a monitor with an unrecognized
    # model name still correctly lands in 'Other'), but cheap and honest:
    # it improves a real, verifiable case without inventing a brittle
    # regex for "looks like a monitor model number."
    "aoc ",
    # NVIDIA/AMD ship audio endpoints that ride on the GPU driver (HDMI/DP
    # audio) — classified as Display, not Audio, since they update
    # alongside the graphics driver and aren't a separate sound device the
    # user thinks of as "my audio."
    "nvidia high definition audio",
    "nvidia virtual audio device",
    "nvidia rtx voice",
)

_NETWORK_MARKERS = (
    "ethernet",
    "gbe family controller",
    "wi-fi",
    "wifi",
    "wireless",
    "wan miniport",
    "bluetooth",
    "network adapter",
)

_AUDIO_MARKERS = (
    "high definition audio",
    "audio endpoint",
    "usb audio device",
    "realtek audio",
    "voice clarity",
)

_CHIPSET_MARKERS = (
    "chipset",
    "amd processor",
    "system firmware",
    "trusted platform module",
    "amd psp",
    "acpi",
    "usb root hub",
    "usb xhci",
    "usb host controller",
)

_STORAGE_MARKERS = (
    "disk drive",
    "nvm express controller",
    "sata ahci controller",
    "storage controller",
    "storage spaces controller",
    "vhd loopback controller",
)

_INPUT_MARKERS = (
    "hid keyboard",
    "hid-compliant",
    "usb input device",
    "mouse",
    "keyboard",
    "razer",
    "gamepad",
    "controller (xbox",
)


def _matches_any(haystack: str, markers: tuple[str, ...]) -> bool:
    return any(marker in haystack for marker in markers)


def categorize_driver(driver: InstalledDriver) -> DriverCategory:
    """Classifies a driver by hardware class from device_name/manufacturer
    substring matching. Returns 'Other' for anything unrecognized — the
    honest default per UX_SPEC.md 1, not a forced guess. Checked in an
    order that resolves the real overlaps found in this project's own
    test data (e.g. GPU-bundled audio devices must hit the Display check
    before the generic Audio check, so they're classified with the
    graphics driver they actually ship alongside)."""
    name_lower = driver.device_name.lower()
    manufacturer_lower = (driver.manufacturer or "").lower()
    combined = f"{name_lower} {manufacturer_lower}"

    if _matches_any(combined, _DISPLAY_MARKERS):
        return "Display"
    if _matches_any(combined, _NETWORK_MARKERS):
        return "Network"
    if _matches_any(combined, _AUDIO_MARKERS):
        return "Audio"
    if _matches_any(combined, _STORAGE_MARKERS):
        return "Storage"
    if _matches_any(combined, _INPUT_MARKERS):
        return "Input"
    if _matches_any(combined, _CHIPSET_MARKERS):
        return "Chipset"

    return "Other"


# Built with assistance from Claude Code by Anthropic.
