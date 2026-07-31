#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Vendor-native Driver Version Source — Phase 2 design + scaffold.

See DRIVER_SOURCING.md (repo root) for the full design writeup: why
vendor-native pages (NVIDIA App / driver-catalog, ASUS support pages)
were chosen over third-party driver-catalog aggregation, what "vendor-
native" concretely means per vendor, and what's still undecided.

This module defines the DriverVersionSource protocol (the driver-domain
analog of verdict/sources/version_source.py's VersionSource) and one
concrete implementation: NoOpDriverVersionSource. That's a deliberate,
honest Phase 2 choice, not a placeholder stub left unfinished — see
DRIVER_SOURCING.md section "Why no live scraper ships in this pass" for
the reasoning. Every lookup fails closed to unavailable=True, matching
the Trust Model exactly the way an unreachable software Version Source
already does; nothing downstream can mistake "we haven't wired a live
source yet" for "you're up to date."
"""

from __future__ import annotations

from typing import Protocol

from verdict.models import DriverVersionLookup, InstalledDriver


class DriverVersionSource(Protocol):
    """A source of "what's the latest available driver version" truth,
    scoped to one vendor family (the ``vendor_hint`` classification from
    vendor_hints.py). Mirrors verdict/sources/version_source.py's
    VersionSource shape deliberately — same calling convention, same
    fail-closed contract — so the Comparison Engine's eventual driver
    extension can treat software and driver sources uniformly.

    Implementations must never raise on lookup failure — represent it as
    ``DriverVersionLookup(available=False, ...)`` instead, per the Trust
    Model (ARCHITECTURE.md 4).
    """

    def latest_version_for(self, driver: InstalledDriver) -> DriverVersionLookup:
        """Returns latest-version info for one installed driver."""
        ...


class NoOpDriverVersionSource:
    """The only DriverVersionSource that ships in this pass.

    Every lookup returns ``available=False`` unconditionally — this is
    not a bug or an unfinished stub, it is the honest Phase 2 state: no
    vendor-native scraper has been built and reviewed yet (see
    DRIVER_SOURCING.md), so there is genuinely no data to report. Wiring
    this into the pipeline now means the driver UI extension can be built
    and tested end-to-end today, showing every driver's "no version
    source available" state truthfully, with a real per-vendor source
    swapped in later via the same Protocol without touching any other
    module — exactly the swappable-adapter shape ARCHITECTURE.md 3.3
    established for the software Version Source.
    """

    def latest_version_for(self, driver: InstalledDriver) -> DriverVersionLookup:
        return DriverVersionLookup(
            device_id=driver.device_id,
            latest_version=None,
            available=False,
            source="none",
        )


# Built with assistance from Claude Code by Anthropic.
