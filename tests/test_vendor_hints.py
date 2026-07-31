#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the vendor classification heuristic.

Attacks the "fabricated confidence" failure mode: any manufacturer/device
string that doesn't clearly match a known vendor marker must classify as
'unknown', never a guessed vendor.
"""

from __future__ import annotations

from verdict.drivers.vendor_hints import classify_vendor


def test_nvidia_manufacturer_string() -> None:
    assert classify_vendor("NVIDIA", "NVIDIA GeForce RTX 4070") == "nvidia"


def test_amd_manufacturer_variants() -> None:
    assert classify_vendor("Advanced Micro Devices, Inc.", "AMD Radeon RX 7800") == "amd"
    assert classify_vendor(None, "ATI Technologies Display Adapter") == "amd"


def test_intel_manufacturer() -> None:
    assert classify_vendor("Intel Corporation", "Intel(R) UHD Graphics") == "intel"


def test_realtek_manufacturer() -> None:
    assert classify_vendor("Realtek Semiconductor Corp.", "Realtek High Definition Audio") == "realtek"


def test_asus_manufacturer() -> None:
    assert classify_vendor("ASUSTeK Computer Inc.", "ASUS WMI Device") == "asus"


def test_unrecognized_manufacturer_is_unknown_not_guessed() -> None:
    """Core adversarial case: a manufacturer string this heuristic has
    never seen must classify as 'unknown', not silently attributed to
    the nearest-looking vendor."""
    assert classify_vendor("Some Random OEM Inc.", "Generic Storage Controller") == "unknown"


def test_both_none_is_unknown() -> None:
    assert classify_vendor(None, None) == "unknown"


def test_empty_strings_are_unknown() -> None:
    assert classify_vendor("", "") == "unknown"


def test_manufacturer_none_but_device_name_matches() -> None:
    """Some drivers report a generic manufacturer but a vendor-specific
    device name — device_name must still be checked, not just
    manufacturer."""
    assert classify_vendor(None, "NVIDIA High Definition Audio") == "nvidia"


def test_case_insensitivity() -> None:
    assert classify_vendor("nvidia corporation", "geforce driver") == "nvidia"


def test_microsoft_generic_driver_is_unknown() -> None:
    """The most common real-world case from this project's own live WMI
    query results (see driver_scanner.py) — generic Microsoft-provided
    software devices must not be misclassified as belonging to a
    hardware vendor."""
    assert classify_vendor("Microsoft", "Generic software device") == "unknown"


# Built with assistance from Claude Code by Anthropic.
