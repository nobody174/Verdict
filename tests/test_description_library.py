#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for verdict/descriptions/library.py —
the single entry point UI/pipeline code uses for the 'what is this for'
description (UX_SPEC.md 4 item 3, 4.1).

Key behaviors to lock in: a cached result is returned without any
lookup, no winget_id means no lookup path (not a crash), a lookup
failure at any stage degrades to an honest 'unavailable' result rather
than raising, and every real outcome is cached (including 'unavailable'
— see EnrichmentCache's own tests for why that matters).
"""

from __future__ import annotations

from unittest.mock import patch

from verdict.descriptions.library import get_description
from verdict.enrichment.cache import EnrichmentCache
from verdict.models import DescriptionResult, WingetMetadata


def test_cached_result_is_returned_without_any_lookup() -> None:
    cache = EnrichmentCache({})
    cache.set("winget:Piriform.CCleaner", DescriptionResult(text="Cached description.", source="winget"))

    with patch("verdict.descriptions.library.fetch_winget_metadata") as mock_fetch:
        result = get_description(app_name="CCleaner 7", winget_id="Piriform.CCleaner", cache=cache)

    mock_fetch.assert_not_called()
    assert result == DescriptionResult(text="Cached description.", source="winget")


def test_no_winget_id_returns_unavailable_without_crashing() -> None:
    cache = EnrichmentCache({})
    result = get_description(app_name="Some App", winget_id=None, cache=cache)
    assert result == DescriptionResult(text=None, source="unavailable")


def test_no_winget_id_result_is_still_cached() -> None:
    """So a re-scan of the same never-winget-tracked app doesn't repeat
    the (cheap but non-zero) key-construction/lookup path every time."""
    cache = EnrichmentCache({})
    get_description(app_name="Some App", winget_id=None, cache=cache)
    assert cache.get("name:some app") == DescriptionResult(text=None, source="unavailable")


def test_successful_winget_lookup_returns_and_caches_real_description() -> None:
    cache = EnrichmentCache({})
    metadata = WingetMetadata(
        publisher="Piriform", description="Cleans junk files.", tags=(), moniker="ccleaner-free"
    )
    with patch("verdict.descriptions.library.fetch_winget_metadata", return_value=metadata):
        result = get_description(app_name="CCleaner 7", winget_id="Piriform.CCleaner", cache=cache)

    assert result == DescriptionResult(text="Cleans junk files.", source="winget")
    assert cache.get("winget:Piriform.CCleaner") == DescriptionResult(text="Cleans junk files.", source="winget")


def test_winget_metadata_returning_none_is_unavailable_not_a_crash() -> None:
    cache = EnrichmentCache({})
    with patch("verdict.descriptions.library.fetch_winget_metadata", return_value=None):
        result = get_description(app_name="Obscure Tool", winget_id="Some.Id", cache=cache)

    assert result == DescriptionResult(text=None, source="unavailable")


def test_winget_metadata_with_no_description_field_is_unavailable() -> None:
    """A winget package can exist and be matched but simply not have a
    Description: field populated — must not surface an empty string as
    if it were a real (if terse) description."""
    cache = EnrichmentCache({})
    metadata = WingetMetadata(publisher="Someone", description=None, tags=(), moniker=None)
    with patch("verdict.descriptions.library.fetch_winget_metadata", return_value=metadata):
        result = get_description(app_name="Some App", winget_id="Some.Id", cache=cache)

    assert result == DescriptionResult(text=None, source="unavailable")


def test_fetch_exception_degrades_to_unavailable_not_raises() -> None:
    """Last-resort safety net — fetch_winget_metadata already fails
    closed internally (see its own tests), but this locks in that even
    an unexpected exception here can never crash a scan."""
    cache = EnrichmentCache({})
    with patch("verdict.descriptions.library.fetch_winget_metadata", side_effect=RuntimeError("boom")):
        result = get_description(app_name="Some App", winget_id="Some.Id", cache=cache)

    assert result == DescriptionResult(text=None, source="unavailable")


def test_key_prefers_winget_id_over_name() -> None:
    """Same identity-key discipline as CategoryOverrideStore — two
    differently-named entries with the same winget_id must share one
    cache entry, and a name-based fallback key is only used when no
    winget_id exists at all."""
    cache = EnrichmentCache({})
    metadata = WingetMetadata(publisher="P", description="Real description.", tags=(), moniker=None)
    with patch("verdict.descriptions.library.fetch_winget_metadata", return_value=metadata):
        get_description(app_name="CCleaner 7", winget_id="Piriform.CCleaner", cache=cache)

    assert cache.get("winget:Piriform.CCleaner") is not None
    assert cache.get("name:ccleaner 7") is None


# Built with assistance from Claude Code by Anthropic.
