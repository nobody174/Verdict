#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the Project Scanner's folder walk.

Per TEAM.md / CLAUDE.md, the Project Scanner must never scan outside the
explicitly configured folder list. These tests use real temp directories
(pytest's tmp_path) to prove the walk only touches what it's told to,
skips noise directories, and doesn't crash on an unreadable/missing
configured folder.
"""

from __future__ import annotations

import json
from pathlib import Path

from verdict.project_scanner.config import ProjectScannerConfig
from verdict.project_scanner.scanner import scan_projects


def test_scan_only_covers_explicitly_configured_folders(tmp_path: Path) -> None:
    configured = tmp_path / "configured_project"
    configured.mkdir()
    (configured / "requirements.txt").write_text("requests==2.31.0\n", encoding="utf-8")

    not_configured = tmp_path / "sibling_project_not_configured"
    not_configured.mkdir()
    (not_configured / "requirements.txt").write_text("flask==3.0.0\n", encoding="utf-8")

    config = ProjectScannerConfig(folders=(configured,))
    pins = scan_projects(config)

    names = {p.dependency_name for p in pins}
    assert names == {"requests"}


def test_scan_skips_noise_directories(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    (project / "requirements.txt").write_text("requests==2.31.0\n", encoding="utf-8")

    node_modules = project / "node_modules" / "some_pkg"
    node_modules.mkdir(parents=True)
    (node_modules / "package.json").write_text(
        json.dumps({"dependencies": {"leftpad": "1.0.0"}}), encoding="utf-8"
    )

    config = ProjectScannerConfig(folders=(project,))
    pins = scan_projects(config)

    names = {p.dependency_name for p in pins}
    assert "requests" in names
    assert "leftpad" not in names


def test_scan_finds_nested_manifests_in_monorepo(tmp_path: Path) -> None:
    root = tmp_path / "monorepo"
    (root / "backend").mkdir(parents=True)
    (root / "frontend").mkdir(parents=True)
    (root / "backend" / "requirements.txt").write_text("django==5.0\n", encoding="utf-8")
    (root / "frontend" / "package.json").write_text(
        json.dumps({"dependencies": {"react": "18.2.0"}}), encoding="utf-8"
    )

    config = ProjectScannerConfig(folders=(root,))
    pins = scan_projects(config)

    names = {p.dependency_name for p in pins}
    assert names == {"django", "react"}


def test_scan_missing_configured_folder_does_not_crash(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist"
    config = ProjectScannerConfig(folders=(missing,))
    pins = scan_projects(config)
    assert pins == []


def test_scan_empty_config_returns_empty() -> None:
    assert scan_projects(ProjectScannerConfig(folders=())) == []


def test_scan_skips_unreadable_manifest_file_without_crashing(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    # A .csproj with invalid UTF-8 bytes should be skipped, not crash the scan.
    bad_file = project / "app.csproj"
    bad_file.write_bytes(b"\xff\xfe\x00\x01invalid utf8 garbage \xfe")

    good_file = project / "requirements.txt"
    good_file.write_text("requests==2.31.0\n", encoding="utf-8")

    config = ProjectScannerConfig(folders=(project,))
    pins = scan_projects(config)
    names = {p.dependency_name for p in pins}
    assert "requests" in names


def test_config_from_json_file_round_trip(tmp_path: Path) -> None:
    config_path = tmp_path / "folders.json"
    original = ProjectScannerConfig(folders=(tmp_path / "a", tmp_path / "b"))
    original.to_json_file(config_path)

    loaded = ProjectScannerConfig.from_json_file(config_path)
    assert loaded.folders == original.folders


def test_config_from_missing_json_file_is_empty_not_a_crash(tmp_path: Path) -> None:
    config = ProjectScannerConfig.from_json_file(tmp_path / "does_not_exist.json")
    assert config.folders == ()


def test_config_from_malformed_json_file_is_empty_not_a_crash(tmp_path: Path) -> None:
    bad_config = tmp_path / "bad.json"
    bad_config.write_text("{not valid json", encoding="utf-8")
    config = ProjectScannerConfig.from_json_file(bad_config)
    assert config.folders == ()


# Built with assistance from Claude Code by Anthropic.
