#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Persisted cache for online-lookup enrichment results (descriptions
today; category/icon tiers land here too once Steam/SteamGridDB and the
LLM fallback are built — see UX_SPEC.md 4.1).

Every online lookup happens at most once per app, ever — this is both a
speed control (a scan should not re-hit winget for 200+ apps' worth of
`winget show` calls every single run) and, once the LLM tier exists, a
real cost control. A cache entry is only ever refreshed by explicit user
action (not built in this pass) — never silently on a timer, since this
project's Trust Model treats a silently-changed answer for the same app
as a new kind of "which version of the truth am I looking at" question
this app doesn't want to introduce unprompted.

Storage location and key scheme mirror the existing, proven pattern in
verdict/categorization/overrides.py: %APPDATA%\\Verdict\\... and
winget_id-preferred/name-fallback keys via the same override_key
function (reused, not reinvented — an app's identity key should mean the
same thing everywhere in this codebase).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from verdict.models import DescriptionResult

_VALID_SOURCES = frozenset({"winget", "ai", "unavailable"})


def default_cache_path() -> Path:
    """%APPDATA%\\Verdict\\enrichment_cache.json on Windows, falling back
    to the current directory if APPDATA isn't set (e.g. test
    environments) — same fallback pattern as every other %APPDATA%
    path helper in this codebase (ProjectScannerConfig,
    CategoryOverrideStore, the icon cache)."""
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "enrichment_cache.json"


class EnrichmentCache:
    """Maps an app identity key (see
    verdict.categorization.overrides.override_key) to a cached
    DescriptionResult. Deliberately does not cache a "no description
    found" miss forever in a way that's indistinguishable from "never
    looked up" — an unavailable result is itself a valid, cacheable
    DescriptionResult (source="unavailable"), so re-scanning the same
    app twice still doesn't re-hit winget, without needing a separate
    negative-cache concept.
    """

    def __init__(self, entries: dict[str, DescriptionResult]) -> None:
        self._entries = dict(entries)

    @classmethod
    def load(cls, path: Path | None = None) -> "EnrichmentCache":
        target = path if path is not None else default_cache_path()
        if not target.exists():
            return cls({})

        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A corrupted or unreadable cache file must never crash the
            # app — fail closed to "no cached entries" (everything gets
            # looked up fresh this run) rather than raising, same
            # discipline as CategoryOverrideStore.load and
            # ProjectScannerConfig.from_json_file.
            return cls({})

        if not isinstance(raw, dict):
            return cls({})

        entries: dict[str, DescriptionResult] = {}
        for key, value in raw.items():
            if not isinstance(key, str) or not isinstance(value, dict):
                continue
            source = value.get("source")
            text = value.get("text")
            if source not in _VALID_SOURCES:
                continue
            if source == "unavailable" and text is not None:
                continue
            if source != "unavailable" and not isinstance(text, str):
                continue
            entries[key] = DescriptionResult(text=text, source=source)

        return cls(entries)

    def save(self, path: Path | None = None) -> None:
        target = path if path is not None else default_cache_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            key: {"text": result.text, "source": result.source}
            for key, result in self._entries.items()
        }
        target.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    def get(self, key: str) -> DescriptionResult | None:
        return self._entries.get(key)

    def set(self, key: str, result: DescriptionResult) -> None:
        self._entries[key] = result

    def __len__(self) -> int:
        return len(self._entries)


# Built with assistance from Claude Code by Anthropic.
