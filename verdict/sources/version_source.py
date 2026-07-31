#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""VersionSource protocol — ARCHITECTURE.md 3.3.

Any Version Source Adapter (winget today; a vendor-specific source later)
implements this shape so the Comparison Engine can consume them
uniformly. Using typing.Protocol rather than an ABC keeps this
structural — a source doesn't need to inherit from anything, it just
needs to provide `latest_version_for`.
"""

from __future__ import annotations

from typing import Protocol

from verdict.models import LatestVersionInfo


class VersionSource(Protocol):
    """A source of "what's the latest available version" truth.

    Implementations must never raise on lookup failure — a failed or
    unavailable lookup is represented as
    ``LatestVersionInfo(available=False, latest_version=None, ...)``,
    per the Trust Model's no-silent-confidence rule (ARCHITECTURE.md 4).
    Raising would make the Comparison Engine responsible for exception
    handling around every source, which defeats the point of a uniform
    adapter contract.
    """

    def latest_version_for(self, winget_id: str) -> LatestVersionInfo:
        """Returns latest-version info for one package identity.

        The identity type is adapter-specific in spirit (a vendor source
        might key on something other than a winget id), but Phase 1 has
        exactly one source and one identity space, so the parameter is
        named for what it concretely is today rather than an abstracted
        'package_key' — revisit if/when a second source is added.
        """
        ...

    def latest_versions_for(self, winget_ids: list[str]) -> dict[str, LatestVersionInfo]:
        """Batched form of latest_version_for. Adapters may override this
        for a more efficient batched query; the default expectation is
        one LatestVersionInfo per input id, always present in the
        returned dict (never silently dropped, even on failure)."""
        ...


# Built with assistance from Claude Code by Anthropic.
