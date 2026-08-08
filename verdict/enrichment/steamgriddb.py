#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""SteamGridDB API v2 client — UX_SPEC.md 4.1 tier 2, icon lookup for
Steam-installed games, plus (added 2026-08-08 audit) a name-based
lookup for non-Steam games in the "Games" category.

Base URL and auth confirmed by reading the official
SteamGridDB/node-steamgriddb wrapper's real TypeScript source (the docs
site itself blocks non-browser fetches with a 403):
https://www.steamgriddb.com/api/v2, Authorization: Bearer <key>,
response envelope {success, data, errors[]}.

Only fetches icons, not descriptions. SteamGridDB's /games/steam/{id}
endpoint returns game metadata (name, release date, types) but has no
long-form description field — it's an artwork database, not a text
database like winget's manifest repo. A Steam game's description stays
"unavailable" honestly (see verdict/descriptions/library.py) unless a
future pass adds a genuinely separate description source for games.

Fails closed to None on every error path (network failure, bad key, no
game found, empty icon list, malformed JSON) — never raises, consistent
with every other online-lookup adapter in this codebase
(winget_metadata.py). Short, explicit timeout since this runs inside
the per-app scan loop.

Name-based lookup (fetch_icon_url_by_name) is a real trust boundary
change from the Steam-AppID path: a Steam AppID resolved from a local
.acf manifest is unambiguous (verdict/enrichment/steam_local.py), but
/search/autocomplete/{term} returns fuzzy results — confirmed via a
real live query (2026-08-08) that searching "Destiny 2" also returns
"Fighter Destiny 2," "Tales of Destiny 2," etc. To stay inside this
project's Trust Model (never present a guess with the confidence of a
verified match), fetch_icon_url_by_name only ever accepts a result
whose name matches the query EXACTLY after normalization — never "the
closest" or "the first" result. A near-miss is treated the same as no
result at all.

Known, accepted limitation of the strict-match design (confirmed via a
real live query, 2026-08-08): a registry DisplayName that differs from
SteamGridDB's canonical name even slightly — e.g. "Baldur's Gate 3"
(Arabic numeral, the real Windows registry DisplayName) vs.
SteamGridDB's own "Baldur's Gate III" (Roman numeral) — will honestly
return None rather than match. This is the deliberate tradeoff:
missing a real icon is preferable to risking a wrong one. Not treated
as a bug to "fix" by loosening the match further — a looser rule was
tested against real data and produced genuine false positives (see
above), which is the worse failure mode.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request

from verdict.enrichment.env import get_env_var

_BASE_URL = "https://www.steamgriddb.com/api/v2"
_REQUEST_TIMEOUT_SECONDS = 5

# SteamGridDB sits behind Cloudflare, which returns a 403 (error code
# 1010) for requests with no User-Agent header at all — confirmed via a
# real live call during manual QA (2026-08-08). Not a bot-evasion
# concern, just identifying this app like any normal HTTP client should.
_USER_AGENT = "Verdict/1.0 (+https://github.com/nobody174/Verdict)"


def _api_key() -> str | None:
    return get_env_var("STEAMGRIDDB_API_KEY")


def _get_json(url: str, api_key: str) -> dict | None:
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {api_key}", "User-Agent": _USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=_REQUEST_TIMEOUT_SECONDS) as response:
            raw = response.read()
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
        return None

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None

    if not isinstance(payload, dict) or not payload.get("success"):
        return None

    return payload


def fetch_icon_url(steam_app_id: int, api_key: str | None = None) -> str | None:
    """Returns a URL to a small square icon image for the given Steam
    AppID via SteamGridDB's dedicated /icons/steam/{id} endpoint (distinct
    from /grids, /heroes, /logos — those are large box-art/banner images,
    the wrong shape for a card-UI icon slot). Returns None on a missing
    API key, no game found, an empty icon list, or any request failure."""
    key = api_key if api_key is not None else _api_key()
    if not key:
        return None

    payload = _get_json(f"{_BASE_URL}/icons/steam/{steam_app_id}", key)
    if payload is None:
        return None

    data = payload.get("data")
    if not isinstance(data, list) or not data:
        return None

    first = data[0]
    if not isinstance(first, dict):
        return None

    url = first.get("url")
    return url if isinstance(url, str) and url else None


def _normalize_game_name(name: str) -> str:
    """Same crude-but-effective normalization style as
    verdict/scanner/system_scanner.py's _normalize — lowercase,
    alphanumeric-only, whitespace-collapsed. Used ONLY to decide
    whether a search result is an exact match, never to widen matching
    (no fuzzy/substring acceptance here — see module docstring)."""
    lowered = name.lower()
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return lowered.strip()


def fetch_icon_url_by_name(game_name: str, api_key: str | None = None) -> str | None:
    """Name-based icon lookup for the "Games" category's non-Steam
    titles (added 2026-08-08 audit) — GOG/Epic/standalone installs that
    verdict.enrichment.steam_local's AppID resolution can't reach at
    all, since there's no local Steam manifest for them.

    Only ever returns an icon when SteamGridDB's search returns a
    result whose name EXACTLY matches game_name after normalization —
    per this module's Trust Model section above. A game with no exact
    match (only near-misses, or genuinely not in SteamGridDB's
    database) returns None, same as if it were never searched — never
    a plausible-but-wrong icon presented with confidence.
    """
    key = api_key if api_key is not None else _api_key()
    if not key:
        return None

    encoded_name = urllib.parse.quote(game_name)
    search_payload = _get_json(f"{_BASE_URL}/search/autocomplete/{encoded_name}", key)
    if search_payload is None:
        return None

    results = search_payload.get("data")
    if not isinstance(results, list) or not results:
        return None

    target_normalized = _normalize_game_name(game_name)
    matched_id: int | None = None
    for result in results:
        if not isinstance(result, dict):
            continue
        result_name = result.get("name")
        result_id = result.get("id")
        if not isinstance(result_name, str) or not isinstance(result_id, int):
            continue
        if _normalize_game_name(result_name) == target_normalized:
            matched_id = result_id
            break

    if matched_id is None:
        return None

    icon_payload = _get_json(f"{_BASE_URL}/icons/game/{matched_id}", key)
    if icon_payload is None:
        return None

    icon_data = icon_payload.get("data")
    if not isinstance(icon_data, list) or not icon_data:
        return None

    first_icon = icon_data[0]
    if not isinstance(first_icon, dict):
        return None

    icon_url = first_icon.get("url")
    return icon_url if isinstance(icon_url, str) and icon_url else None


# Built with assistance from Claude Code by Anthropic.
