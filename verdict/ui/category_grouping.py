#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Groups Verdict/DriverVerdict lists by category for the report views —
UX_SPEC.md 1's Software/Drivers category-tree split.

Software categorization needs InstalledApp fields (publisher, install_path)
that Verdict/ComparisonRecord don't carry — the pipeline (pipeline.py)
deliberately discards the InstalledApp list after building comparison
records, since ARCHITECTURE.md 3.4 keeps the Comparison Engine pure and
minimal. Rather than widen that data contract, this module re-runs the
(fast, local, already-proven-cheap) System Scanner just to recover the
categorization signal, matched back to verdicts by app name. Driver
categorization needs no equivalent re-scan: DriverComparisonRecord already
carries device_name/manufacturer, which is all categorize_driver needs.
"""

from __future__ import annotations

from verdict.categorization.categorizer import categorize_app
from verdict.categorization.driver_categorizer import categorize_driver
from verdict.categorization.overrides import CategoryOverrideStore, default_overrides_path
from verdict.models import DriverCategory, DriverVerdict, InstalledDriver, SoftwareCategory, Verdict
from verdict.scanner.system_scanner import scan_system

# Fixed display order — UX_SPEC.md 1's category trees, in the order
# specified there. Uncategorized/Other deliberately sort last: they are
# the honest "we don't have a confident answer" bucket, not equal in
# informational value to a confident classification.
_SOFTWARE_CATEGORY_ORDER: tuple[SoftwareCategory, ...] = (
    "Games",
    "Development Tools",
    "Utilities",
    "System Components",
    "Productivity",
    "Uncategorized",
)
_DRIVER_CATEGORY_ORDER: tuple[DriverCategory, ...] = (
    "Display",
    "Network",
    "Audio",
    "Chipset",
    "Storage",
    "Input",
    "Other",
)


def group_verdicts_by_category(verdicts: list[Verdict]) -> dict[SoftwareCategory, list[Verdict]]:
    """Groups software verdicts by category, in UX_SPEC.md 1's fixed
    display order. Categories with no matching verdicts are omitted
    entirely rather than shown empty — an empty "Games" section would
    visually suggest a scan problem, not "you have no games."
    """
    overrides = CategoryOverrideStore.load(default_overrides_path())
    # Matched by normalized name against a fresh scan — see module
    # docstring. A verdict with no matching scanned app (should not
    # happen in practice, since verdicts are themselves derived from a
    # System Scan, but the pipeline's two scans aren't guaranteed
    # identical if the underlying system changes between calls) falls
    # back to 'Uncategorized' rather than being silently dropped from
    # the report.
    installed_apps = scan_system()
    apps_by_name = {app.name.strip().lower(): app for app in installed_apps}

    grouped: dict[SoftwareCategory, list[Verdict]] = {cat: [] for cat in _SOFTWARE_CATEGORY_ORDER}
    for verdict in verdicts:
        app = apps_by_name.get(verdict.app_name.strip().lower())
        category: SoftwareCategory = categorize_app(app, overrides) if app else "Uncategorized"
        grouped[category].append(verdict)

    return {cat: items for cat, items in grouped.items() if items}


def group_driver_verdicts_by_category(verdicts: list[DriverVerdict]) -> dict[DriverCategory, list[DriverVerdict]]:
    """Groups driver verdicts by hardware class, in UX_SPEC.md 1's fixed
    display order. Same empty-category-omission behavior as
    group_verdicts_by_category, for the same reason."""
    grouped: dict[DriverCategory, list[DriverVerdict]] = {cat: [] for cat in _DRIVER_CATEGORY_ORDER}
    for verdict in verdicts:
        record = verdict.comparison
        # categorize_driver only reads device_name/manufacturer, both
        # present on DriverComparisonRecord — no separate driver scan
        # needed, unlike the software path above.
        stub_driver = InstalledDriver(
            device_name=record.device_name,
            driver_version=None,
            manufacturer=record.manufacturer,
            device_id=record.device_id,
            driver_date=None,
            is_signed=record.is_signed,
            vendor_hint=record.vendor_hint,
        )
        category = categorize_driver(stub_driver)
        grouped[category].append(verdict)

    return {cat: items for cat, items in grouped.items() if items}


# Built with assistance from Claude Code by Anthropic.
