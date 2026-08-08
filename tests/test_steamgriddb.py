#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

import json
import urllib.error

from verdict.enrichment import steamgriddb


class _FakeResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_successful_icon_fetch(monkeypatch):
    def fake_urlopen(request, timeout):
        return _FakeResponse({"success": True, "data": [{"url": "https://example.com/icon.png"}]})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url(1091500, api_key="fake-key") == "https://example.com/icon.png"


def test_no_game_found_returns_none(monkeypatch):
    def fake_urlopen(request, timeout):
        raise urllib.error.HTTPError("url", 404, "not found", {}, None)

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url(1, api_key="fake-key") is None


def test_missing_success_field_returns_none(monkeypatch):
    def fake_urlopen(request, timeout):
        return _FakeResponse({"data": []})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url(1, api_key="fake-key") is None


def test_empty_icon_list_returns_none(monkeypatch):
    def fake_urlopen(request, timeout):
        return _FakeResponse({"success": True, "data": []})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url(1, api_key="fake-key") is None


def test_network_exception_returns_none(monkeypatch):
    def fake_urlopen(request, timeout):
        raise urllib.error.URLError("boom")

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url(1, api_key="fake-key") is None


def test_missing_api_key_never_calls_network(monkeypatch):
    called = False

    def fake_urlopen(request, timeout):
        nonlocal called
        called = True
        return _FakeResponse({"success": True, "data": []})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(steamgriddb, "_api_key", lambda: None)

    assert steamgriddb.fetch_icon_url(1) is None
    assert called is False


def test_malformed_json_returns_none(monkeypatch):
    class _BadResponse:
        def read(self):
            return b"not json"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout):
        return _BadResponse()

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url(1, api_key="fake-key") is None


def test_fetch_icon_url_by_name_accepts_an_exact_match(monkeypatch):
    """Real shape confirmed via a live query (2026-08-08 audit):
    search/autocomplete returns multiple candidates; only the exact
    normalized match should ever be accepted."""
    call_log = []

    def fake_urlopen(request, timeout):
        call_log.append(request.full_url)
        if "search/autocomplete" in request.full_url:
            return _FakeResponse(
                {
                    "success": True,
                    "data": [
                        {"id": 34161, "name": "Fighter Destiny 2"},
                        {"id": 5103051, "name": "Destiny 2"},
                        {"id": 33573, "name": "Tales of Destiny 2"},
                    ],
                }
            )
        return _FakeResponse({"success": True, "data": [{"url": "https://example.com/destiny2-icon.png"}]})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    result = steamgriddb.fetch_icon_url_by_name("Destiny 2", api_key="fake-key")
    assert result == "https://example.com/destiny2-icon.png"
    assert any("icons/game/5103051" in url for url in call_log)


def test_fetch_icon_url_by_name_rejects_near_misses(monkeypatch):
    """Core Trust Model requirement: a search with no EXACT match must
    return None, never the closest-sounding result — confirmed real via
    a live 'Destiny 2' search that also returns 'Fighter Destiny 2',
    'Tales of Destiny 2', etc., none of which are the same game."""

    def fake_urlopen(request, timeout):
        return _FakeResponse(
            {
                "success": True,
                "data": [
                    {"id": 34161, "name": "Fighter Destiny 2"},
                    {"id": 33573, "name": "Tales of Destiny 2"},
                ],
            }
        )

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url_by_name("Destiny 2", api_key="fake-key") is None


def test_fetch_icon_url_by_name_match_is_case_insensitive(monkeypatch):
    """Real case confirmed via this project's own registry scan
    (2026-08-08 audit): the registry DisplayName "Baldur's Gate 3"
    matches SteamGridDB's own canonical name exactly (same apostrophe,
    same wording) — only casing needs to be forgiving, since that's
    the real variance observed. (A registry name typed without the
    apostrophe, e.g. "Baldurs Gate 3", was NOT found on the real
    dataset this project has access to — not assumed to need
    normalizing across, since that would be inventing a requirement
    rather than fixing a confirmed real gap.)"""

    def fake_urlopen(request, timeout):
        if "search/autocomplete" in request.full_url:
            return _FakeResponse({"success": True, "data": [{"id": 1, "name": "Baldur's Gate 3"}]})
        return _FakeResponse({"success": True, "data": [{"url": "https://example.com/bg3.png"}]})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    result = steamgriddb.fetch_icon_url_by_name("baldur's gate 3", api_key="fake-key")
    assert result == "https://example.com/bg3.png"


def test_fetch_icon_url_by_name_empty_search_results_returns_none(monkeypatch):
    def fake_urlopen(request, timeout):
        return _FakeResponse({"success": True, "data": []})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url_by_name("Some Obscure Game", api_key="fake-key") is None


def test_fetch_icon_url_by_name_missing_api_key_never_calls_network(monkeypatch):
    called = False

    def fake_urlopen(request, timeout):
        nonlocal called
        called = True
        return _FakeResponse({"success": True, "data": []})

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(steamgriddb, "_api_key", lambda: None)

    assert steamgriddb.fetch_icon_url_by_name("Some Game") is None
    assert called is False


def test_fetch_icon_url_by_name_network_failure_returns_none(monkeypatch):
    def fake_urlopen(request, timeout):
        raise urllib.error.URLError("boom")

    monkeypatch.setattr(steamgriddb.urllib.request, "urlopen", fake_urlopen)

    assert steamgriddb.fetch_icon_url_by_name("Some Game", api_key="fake-key") is None


# Built with assistance from Claude Code by Anthropic.
