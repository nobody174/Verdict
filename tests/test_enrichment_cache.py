#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the enrichment lookup cache
(verdict/enrichment/cache.py) — UX_SPEC.md 4.1's "look up at most once,
ever" requirement.

Same fail-closed-on-corruption discipline as
verdict/categorization/overrides.py's CategoryOverrideStore, tested the
same way (missing file, corrupted JSON, non-dict JSON, invalid entries
all degrade to 'no cached entries' rather than crashing).
"""

from __future__ import annotations

import json

from verdict.enrichment.cache import EnrichmentCache, default_cache_path
from verdict.models import DescriptionResult


def test_missing_file_loads_as_empty(tmp_path) -> None:
    cache = EnrichmentCache.load(tmp_path / "does_not_exist.json")
    assert len(cache) == 0
    assert cache.get("winget:Foo.Bar") is None


def test_save_and_reload_round_trips_a_real_result(tmp_path) -> None:
    path = tmp_path / "cache.json"
    cache = EnrichmentCache({})
    cache.set("winget:Piriform.CCleaner", DescriptionResult(text="Cleans junk files.", source="winget"))
    cache.save(path)

    reloaded = EnrichmentCache.load(path)
    result = reloaded.get("winget:Piriform.CCleaner")
    assert result == DescriptionResult(text="Cleans junk files.", source="winget")


def test_unavailable_result_is_itself_cacheable(tmp_path) -> None:
    """A confirmed 'no description found' outcome must still be cached —
    otherwise every scan would re-attempt the same failing winget lookup
    for every unmatched app, defeating the whole point of caching (speed
    + eventual cost control once the LLM tier lands)."""
    path = tmp_path / "cache.json"
    cache = EnrichmentCache({})
    cache.set("name:some obscure tool", DescriptionResult(text=None, source="unavailable"))
    cache.save(path)

    reloaded = EnrichmentCache.load(path)
    result = reloaded.get("name:some obscure tool")
    assert result == DescriptionResult(text=None, source="unavailable")


def test_corrupted_json_fails_closed_to_empty(tmp_path) -> None:
    path = tmp_path / "cache.json"
    path.write_text("{not valid json", encoding="utf-8")
    cache = EnrichmentCache.load(path)
    assert len(cache) == 0


def test_non_dict_json_fails_closed_to_empty(tmp_path) -> None:
    path = tmp_path / "cache.json"
    path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    cache = EnrichmentCache.load(path)
    assert len(cache) == 0


def test_invalid_source_value_is_dropped_on_load(tmp_path) -> None:
    """A hand-edited or corrupted cache entry with a source value outside
    the fixed set must not be trusted as-is — dropping it is safer than
    propagating an invalid/unlabeled source into the UI's trust-labeling
    logic."""
    path = tmp_path / "cache.json"
    path.write_text(
        json.dumps(
            {
                "winget:Bad.Entry": {"text": "Something", "source": "scraped_from_who_knows_where"},
                "winget:Ok.Entry": {"text": "Fine.", "source": "winget"},
            }
        ),
        encoding="utf-8",
    )
    cache = EnrichmentCache.load(path)
    assert cache.get("winget:Bad.Entry") is None
    assert cache.get("winget:Ok.Entry") == DescriptionResult(text="Fine.", source="winget")


def test_unavailable_entry_with_non_null_text_is_dropped_on_load() -> None:
    """DescriptionResult's own contract (models.py docstring): source
    'unavailable' must always pair with text=None. A hand-edited file
    violating that shape must not be trusted."""
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "cache.json"
        path.write_text(
            json.dumps({"winget:Weird.Entry": {"text": "Shouldn't be here", "source": "unavailable"}}),
            encoding="utf-8",
        )
        cache = EnrichmentCache.load(path)
        assert cache.get("winget:Weird.Entry") is None


def test_default_cache_path_uses_appdata_verdict_subfolder(monkeypatch) -> None:
    monkeypatch.setenv("APPDATA", r"C:\Users\Someone\AppData\Roaming")
    path = default_cache_path()
    assert "enrichment_cache.json" in str(path)
    assert "Verdict" in str(path)
    assert "Someone" in str(path)


def test_save_creates_parent_directory_if_missing(tmp_path) -> None:
    """Same fresh-machine concern already fixed for
    ProjectScannerConfig.to_json_file in an earlier pass — the very
    first enrichment lookup on a new machine must not crash because
    %APPDATA%\\Verdict\\ doesn't exist yet."""
    path = tmp_path / "does" / "not" / "exist" / "cache.json"
    cache = EnrichmentCache({})
    cache.set("winget:Foo.Bar", DescriptionResult(text="x", source="winget"))
    cache.save(path)
    assert path.is_file()


# Built with assistance from Claude Code by Anthropic.
