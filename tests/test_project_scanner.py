#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the Project Scanner.

Per TEAM.md's Security-mandated constraint, the single most important
property to defend here is "never scans a folder the caller didn't
explicitly pass in" — the rest of the suite attacks the manifest parsers
with malformed input, conflicting pins across files, and unpinned
dependencies that must NOT be reported as pins.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from verdict.scanner.project_scanner import scan_projects


@pytest.fixture
def project_dir(tmp_path: Path) -> Path:
    return tmp_path / "my_project"


def test_no_folders_configured_returns_nothing(tmp_path: Path) -> None:
    assert scan_projects([]) == []


def test_only_scans_explicitly_configured_folder(tmp_path: Path) -> None:
    """A sibling folder with a manifest must NOT appear in results just
    because it happens to sit next to a configured folder — no
    auto-discovery, ever (TEAM.md Security constraint)."""
    configured = tmp_path / "configured"
    configured.mkdir()
    (configured / "requirements.txt").write_text("flask==2.0\n", encoding="utf-8")

    sibling = tmp_path / "not_configured"
    sibling.mkdir()
    (sibling / "requirements.txt").write_text("django==4.0\n", encoding="utf-8")

    pins = scan_projects([str(configured)])
    names = {p.dependency_name for p in pins}
    assert "flask" in names
    assert "django" not in names


def test_nonexistent_folder_is_skipped_not_errored(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist"
    assert scan_projects([str(missing)]) == []


def test_requirements_txt_pins_are_parsed(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "requirements.txt").write_text(
        "flask==2.0.1\n"
        "requests>=2.28,<3.0\n"
        "# a comment line\n"
        "\n"
        "-r other-requirements.txt\n"
        "numpy\n"  # unpinned — must not produce a pin
        "django[extras]>=4.0\n",
        encoding="utf-8",
    )

    pins = scan_projects([str(project_dir)])
    by_name = {p.dependency_name: p for p in pins}

    assert by_name["flask"].constraint == "==2.0.1"
    assert by_name["requests"].constraint == ">=2.28,<3.0"
    assert by_name["django"].constraint == ">=4.0"
    assert "numpy" not in by_name, "unpinned dependency must not be reported as a pin"
    for pin in pins:
        assert pin.manifest_kind == "requirements.txt"


def test_pyproject_toml_dependencies_and_python_version(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "pyproject.toml").write_text(
        '[project]\n'
        'name = "demo"\n'
        'requires-python = ">=3.10,<3.13"\n'
        'dependencies = [\n'
        '  "requests>=2.28",\n'
        '  "click (>=8.0,<9.0)",\n'
        '  "unpinned-lib",\n'
        ']\n',
        encoding="utf-8",
    )

    pins = scan_projects([str(project_dir)])
    by_name = {p.dependency_name: p for p in pins}

    assert by_name["python"].constraint == ">=3.10,<3.13"
    assert by_name["requests"].constraint == ">=2.28"
    assert by_name["click"].constraint == ">=8.0,<9.0"
    assert "unpinned-lib" not in by_name


def test_malformed_toml_does_not_crash_the_scan(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "pyproject.toml").write_text("this is [not valid toml", encoding="utf-8")
    assert scan_projects([str(project_dir)]) == []


def test_package_json_dependencies_and_engines(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "package.json").write_text(
        '{\n'
        '  "name": "demo",\n'
        '  "dependencies": {"react": "^18.2.0"},\n'
        '  "devDependencies": {"typescript": "~5.1.0"},\n'
        '  "engines": {"node": "20.x"}\n'
        '}\n',
        encoding="utf-8",
    )

    pins = scan_projects([str(project_dir)])
    by_name = {p.dependency_name: p for p in pins}

    assert by_name["react"].constraint == "^18.2.0"
    assert by_name["typescript"].constraint == "~5.1.0"
    assert by_name["node"].constraint == "20.x"


def test_malformed_json_does_not_crash_the_scan(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "package.json").write_text("{not valid json", encoding="utf-8")
    assert scan_projects([str(project_dir)]) == []


def test_csproj_package_references(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "App.csproj").write_text(
        '<Project Sdk="Microsoft.NET.Sdk">\n'
        '  <PropertyGroup>\n'
        '    <TargetFramework>net8.0</TargetFramework>\n'
        '  </PropertyGroup>\n'
        '  <ItemGroup>\n'
        '    <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />\n'
        '    <PackageReference Version="7.0.0" Include="Serilog" />\n'
        '  </ItemGroup>\n'
        '</Project>\n',
        encoding="utf-8",
    )

    pins = scan_projects([str(project_dir)])
    by_name = {p.dependency_name: p for p in pins}

    assert by_name["Newtonsoft.Json"].constraint == "13.0.3"
    assert by_name["Serilog"].constraint == "7.0.0"
    assert by_name["dotnet-target-framework"].constraint == "net8.0"


def test_gemfile_pins(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "Gemfile").write_text(
        'source "https://rubygems.org"\n'
        "gem 'rails', '7.0.4'\n"
        "gem 'pg'\n"  # unpinned — must not produce a pin
        "# gem 'commented_out', '1.0'\n",
        encoding="utf-8",
    )

    pins = scan_projects([str(project_dir)])
    by_name = {p.dependency_name: p for p in pins}

    assert by_name["rails"].constraint == "7.0.4"
    assert "pg" not in by_name
    assert "commented_out" not in by_name


def test_pipfile_pins_and_star_is_not_a_pin(project_dir: Path) -> None:
    project_dir.mkdir()
    (project_dir / "Pipfile").write_text(
        '[packages]\n'
        'requests = "==2.28.0"\n'
        'flask = "*"\n'
        'django = {version = ">=4.0"}\n'
        '\n'
        '[requires]\n'
        'python_version = "3.11"\n',
        encoding="utf-8",
    )

    pins = scan_projects([str(project_dir)])
    by_name = {p.dependency_name: p for p in pins}

    assert by_name["requests"].constraint == "==2.28.0"
    assert "flask" not in by_name, "'*' means unpinned in Pipfile syntax"
    assert by_name["django"].constraint == ">=4.0"
    assert by_name["python"].constraint == "3.11"


def test_conflicting_pins_across_two_manifests_both_surface(tmp_path: Path) -> None:
    """QA edge case from ARCHITECTURE.md 4: two project files pinning the
    same dependency to different constraints must both appear in the
    output — the scanner must not silently pick one. Resolving/flagging
    the conflict is the Comparison Engine's job, not the scanner's."""
    project_a = tmp_path / "project_a"
    project_a.mkdir()
    (project_a / "requirements.txt").write_text("requests==2.20.0\n", encoding="utf-8")

    project_b = tmp_path / "project_b"
    project_b.mkdir()
    (project_b / "requirements.txt").write_text("requests==2.31.0\n", encoding="utf-8")

    pins = scan_projects([str(project_a), str(project_b)])
    requests_pins = [p for p in pins if p.dependency_name == "requests"]
    constraints = {p.constraint for p in requests_pins}

    assert len(requests_pins) == 2
    assert constraints == {"==2.20.0", "==2.31.0"}


def test_excluded_directories_are_not_walked(project_dir: Path) -> None:
    project_dir.mkdir()
    node_modules = project_dir / "node_modules" / "some_dep"
    node_modules.mkdir(parents=True)
    (node_modules / "package.json").write_text(
        '{"dependencies": {"leftpad": "1.0.0"}}', encoding="utf-8"
    )
    (project_dir / "package.json").write_text(
        '{"dependencies": {"react": "18.0.0"}}', encoding="utf-8"
    )

    pins = scan_projects([str(project_dir)])
    names = {p.dependency_name for p in pins}
    assert "react" in names
    assert "leftpad" not in names


def test_nested_subfolder_within_configured_folder_is_scanned(project_dir: Path) -> None:
    """Subdirectories of an explicitly configured folder are part of that
    opted-in tree — this is not auto-discovery of new top-level folders,
    just walking within one the user already named."""
    nested = project_dir / "backend" / "service"
    nested.mkdir(parents=True)
    (nested / "requirements.txt").write_text("flask==2.0\n", encoding="utf-8")

    pins = scan_projects([str(project_dir)])
    assert any(p.dependency_name == "flask" for p in pins)


# Built with assistance from Claude Code by Anthropic.
