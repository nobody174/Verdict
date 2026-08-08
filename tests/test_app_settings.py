#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

from verdict.settings.app_settings import AppSettings


def test_defaults():
    settings = AppSettings()
    assert settings.theme == "dark"
    assert settings.silent_scan is False
    assert settings.description_length == "short"


def test_round_trip(tmp_path):
    path = tmp_path / "app_settings.json"
    original = AppSettings(theme="light", silent_scan=True, description_length="full")
    original.to_json_file(path)

    loaded = AppSettings.from_json_file(path)
    assert loaded == original


def test_missing_file_returns_defaults(tmp_path):
    loaded = AppSettings.from_json_file(tmp_path / "does_not_exist.json")
    assert loaded == AppSettings()


def test_malformed_json_returns_defaults(tmp_path):
    path = tmp_path / "app_settings.json"
    path.write_text("not valid json {{{", encoding="utf-8")
    assert AppSettings.from_json_file(path) == AppSettings()


def test_invalid_theme_value_falls_back_to_dark(tmp_path):
    path = tmp_path / "app_settings.json"
    path.write_text('{"theme": "purple-haze"}', encoding="utf-8")
    assert AppSettings.from_json_file(path).theme == "dark"


def test_invalid_description_length_falls_back_to_short(tmp_path):
    path = tmp_path / "app_settings.json"
    path.write_text('{"description_length": "extremely-long"}', encoding="utf-8")
    assert AppSettings.from_json_file(path).description_length == "short"


def test_non_bool_silent_scan_falls_back_to_false(tmp_path):
    path = tmp_path / "app_settings.json"
    path.write_text('{"silent_scan": "yes"}', encoding="utf-8")
    assert AppSettings.from_json_file(path).silent_scan is False


def test_non_dict_json_returns_defaults(tmp_path):
    path = tmp_path / "app_settings.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")
    assert AppSettings.from_json_file(path) == AppSettings()


def test_save_creates_parent_directory(tmp_path):
    path = tmp_path / "nested" / "does" / "not" / "exist" / "app_settings.json"
    AppSettings().to_json_file(path)
    assert path.is_file()


# Built with assistance from Claude Code by Anthropic.
