#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

from verdict.enrichment.steam_local import find_steam_app_id

_REAL_SHAPED_ACF = '''"AppState"
{
\t"appid"\t\t"1091500"
\t"universe"\t\t"1"
\t"name"\t\t"Cyberpunk 2077"
\t"StateFlags"\t\t"4"
\t"installdir"\t\t"Cyberpunk 2077"
}
'''


def test_finds_appid_for_matching_installdir(tmp_path):
    steamapps = tmp_path / "steamapps"
    steamapps.mkdir()
    (steamapps / "appmanifest_1091500.acf").write_text(_REAL_SHAPED_ACF, encoding="utf-8")

    install_path = str(steamapps / "common" / "Cyberpunk 2077")
    assert find_steam_app_id(install_path) == 1091500


def test_no_matching_manifest_returns_none(tmp_path):
    steamapps = tmp_path / "steamapps"
    steamapps.mkdir()
    (steamapps / "appmanifest_1091500.acf").write_text(_REAL_SHAPED_ACF, encoding="utf-8")

    install_path = str(steamapps / "common" / "Some Other Game")
    assert find_steam_app_id(install_path) is None


def test_malformed_acf_does_not_raise(tmp_path):
    steamapps = tmp_path / "steamapps"
    steamapps.mkdir()
    (steamapps / "appmanifest_bad.acf").write_text("not valid kv content {{{", encoding="utf-8")

    install_path = str(steamapps / "common" / "Cyberpunk 2077")
    assert find_steam_app_id(install_path) is None


def test_non_steam_path_returns_none(tmp_path):
    install_path = str(tmp_path / "Program Files" / "Some App")
    assert find_steam_app_id(install_path) is None


def test_empty_install_path_returns_none():
    assert find_steam_app_id(None) is None
    assert find_steam_app_id("") is None


def test_non_numeric_appid_returns_none(tmp_path):
    steamapps = tmp_path / "steamapps"
    steamapps.mkdir()
    bad_acf = '"AppState"\n{\n\t"appid"\t\t"not-a-number"\n\t"installdir"\t\t"Cyberpunk 2077"\n}\n'
    (steamapps / "appmanifest_x.acf").write_text(bad_acf, encoding="utf-8")

    install_path = str(steamapps / "common" / "Cyberpunk 2077")
    assert find_steam_app_id(install_path) is None


# Built with assistance from Claude Code by Anthropic.
