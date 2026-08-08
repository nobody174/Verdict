#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

from verdict.enrichment import env as env_module


def test_reads_existing_key(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("STEAMGRIDDB_API_KEY=abc123\n", encoding="utf-8")
    monkeypatch.setattr(env_module, "_env_file_path", lambda: env_file)

    assert env_module.get_env_var("STEAMGRIDDB_API_KEY") == "abc123"


def test_missing_key_returns_none(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("SOME_OTHER_KEY=value\n", encoding="utf-8")
    monkeypatch.setattr(env_module, "_env_file_path", lambda: env_file)

    assert env_module.get_env_var("STEAMGRIDDB_API_KEY") is None


def test_empty_value_returns_none(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("STEAMGRIDDB_API_KEY=\n", encoding="utf-8")
    monkeypatch.setattr(env_module, "_env_file_path", lambda: env_file)

    assert env_module.get_env_var("STEAMGRIDDB_API_KEY") is None


def test_missing_file_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(env_module, "_env_file_path", lambda: tmp_path / "does_not_exist.env")

    assert env_module.get_env_var("STEAMGRIDDB_API_KEY") is None


def test_ignores_comments_and_blank_lines(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\n\nSTEAMGRIDDB_API_KEY=real-value\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(env_module, "_env_file_path", lambda: env_file)

    assert env_module.get_env_var("STEAMGRIDDB_API_KEY") == "real-value"


# Built with assistance from Claude Code by Anthropic.
