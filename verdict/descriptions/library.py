#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""The 'what is this for' one-line description shown on a verdict card
— UX_SPEC.md 4 item 3, 4.1.

Per UX_SPEC.md 4.1 (revised 2026-08-07 — see that section for the full
history of this decision): descriptions are sourced online via winget's
own package manifest metadata (verdict/enrichment/winget_metadata.py),
cached to disk forever per app (verdict/enrichment/cache.py) so no app
is ever looked up twice.

The Steam/SteamGridDB tier (UX_SPEC.md 4.1 tier 2, built 2026-08-08)
does NOT add a description source here — confirmed via SteamGridDB's
real API that it has no long-form description field at all (it's an
artwork database, not a text database like winget's manifest repo).
That tier only improves icon coverage (see verdict/icons/extractor.py);
a Steam-installed game's description stays "unavailable" honestly
through this function unless a future pass adds a genuinely separate
description source for games. An LLM fallback tier was designed
(UX_SPEC.md 4.1) but explicitly rejected 2026-08-08 (see BACKLOG.md) —
this module's `source` field still has a "ai" value reserved from that
design, unused.

This is the ONLY function UI/pipeline code should call for a
description — it owns the cache-check-then-fetch-then-cache sequence,
same "one entry point, not scattered call sites" discipline as
categorizer.py's categorize_app relative to guess_category.
"""

from __future__ import annotations

from verdict.categorization.overrides import override_key
from verdict.enrichment.cache import EnrichmentCache
from verdict.enrichment.winget_metadata import fetch_winget_metadata
from verdict.models import DescriptionResult

_UNAVAILABLE = DescriptionResult(text=None, source="unavailable")


def get_description(
    *,
    app_name: str,
    winget_id: str | None,
    cache: EnrichmentCache,
) -> DescriptionResult:
    """Returns a cached description if one exists for this app; otherwise
    attempts a winget metadata lookup (only possible when winget_id is
    set — apps winget doesn't track have no lookup path in this tier),
    caches whatever the outcome was (including an honest "unavailable"
    — see EnrichmentCache's docstring for why that's still worth
    caching), and returns it.

    Never raises. A lookup failure at any stage degrades to
    DescriptionResult(text=None, source="unavailable") — the caller
    renders that as an explicit "no description available" line, never
    a blank slot, per this project's Trust Model (ARCHITECTURE.md 4).
    """
    key = override_key(winget_id=winget_id, app_name=app_name)

    cached = cache.get(key)
    if cached is not None:
        return cached

    if not winget_id:
        cache.set(key, _UNAVAILABLE)
        return _UNAVAILABLE

    try:
        metadata = fetch_winget_metadata(winget_id)
    except Exception:
        # fetch_winget_metadata already fails closed to None on every
        # known failure mode (see its own docstring) — this except
        # exists as a last-resort safety net so a description lookup
        # can never crash a scan, consistent with every other "never
        # raise, never fabricate" boundary in this codebase.
        metadata = None

    if metadata is None or not metadata.description:
        cache.set(key, _UNAVAILABLE)
        return _UNAVAILABLE

    result = DescriptionResult(text=metadata.description, source="winget")
    cache.set(key, result)
    return result


# Built with assistance from Claude Code by Anthropic.
