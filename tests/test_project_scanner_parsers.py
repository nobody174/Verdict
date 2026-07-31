#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the Project Scanner's manifest
parsers.

Per TEAM.md, attacks conflicting pins, malformed files, unpinned
dependencies, and syntax the parser should NOT interpret as a pin —
false pins are as dangerous as missed ones (a fabricated 'Hold' verdict
is a Trust Model violation, ARCHITECTURE.md 4).
"""

from __future__ import annotations

from verdict.project_scanner.parsers import (
    parse_csproj,
    parse_gemfile,
    parse_package_json,
    parse_pipfile,
    parse_pyproject_toml,
    parse_requirements_txt,
)

# --- requirements.txt -----------------------------------------------------


def test_requirements_txt_basic_pins() -> None:
    content = "requests==2.31.0\nflask>=2.0,<3.0\n"
    pins = parse_requirements_txt(content, "reqs.txt")
    by_name = {p.dependency_name: p.constraint for p in pins}
    assert by_name["requests"] == "==2.31.0"
    assert by_name["flask"] == ">=2.0,<3.0"


def test_requirements_txt_unpinned_bare_name_produces_no_pin() -> None:
    """A bare 'requests' with no version specifier is NOT a pin — must
    not be fabricated as one."""
    pins = parse_requirements_txt("requests\nnumpy\n", "reqs.txt")
    assert pins == []


def test_requirements_txt_ignores_comments_and_options() -> None:
    content = "# a comment\n-r other.txt\n--index-url https://example.com\nrequests==2.31.0\n"
    pins = parse_requirements_txt(content, "reqs.txt")
    assert len(pins) == 1
    assert pins[0].dependency_name == "requests"


def test_requirements_txt_ignores_vcs_requirement() -> None:
    content = "mypkg @ git+https://example.com/mypkg.git@main\n"
    pins = parse_requirements_txt(content, "reqs.txt")
    assert pins == []


def test_requirements_txt_extras_syntax() -> None:
    pins = parse_requirements_txt("requests[security]==2.31.0\n", "reqs.txt")
    assert len(pins) == 1
    assert pins[0].dependency_name == "requests"
    assert pins[0].constraint == "==2.31.0"


# --- pyproject.toml --------------------------------------------------------


def test_pyproject_toml_dependencies_and_python_version() -> None:
    content = """
[project]
name = "myproj"
requires-python = ">=3.10,<3.13"
dependencies = ["requests==2.31.0", "click>=8.0"]
"""
    pins = parse_pyproject_toml(content, "pyproject.toml")
    by_name = {p.dependency_name: p.constraint for p in pins}
    assert by_name["python"] == ">=3.10,<3.13"
    assert by_name["requests"] == "==2.31.0"
    assert by_name["click"] == ">=8.0"


def test_pyproject_toml_malformed_returns_empty_not_crash() -> None:
    assert parse_pyproject_toml("not valid = = = toml [[[", "pyproject.toml") == []


def test_pyproject_toml_no_project_table_returns_empty() -> None:
    assert parse_pyproject_toml("[tool.other]\nfoo = 1\n", "pyproject.toml") == []


# --- package.json -----------------------------------------------------------


def test_package_json_dependencies_and_engines() -> None:
    content = """
    {
        "dependencies": {"react": "^18.2.0"},
        "devDependencies": {"typescript": "~5.4.0"},
        "engines": {"node": "20.x"}
    }
    """
    pins = parse_package_json(content, "package.json")
    by_name = {p.dependency_name: p.constraint for p in pins}
    assert by_name["react"] == "^18.2.0"
    assert by_name["typescript"] == "~5.4.0"
    assert by_name["node"] == "20.x"


def test_package_json_malformed_json_returns_empty() -> None:
    assert parse_package_json("{not valid json", "package.json") == []


def test_package_json_non_object_root_returns_empty() -> None:
    assert parse_package_json("[1, 2, 3]", "package.json") == []


# --- .csproj ---------------------------------------------------------------


def test_csproj_package_references_and_target_framework() -> None:
    content = """<?xml version="1.0"?>
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />
    <PackageReference Include="Serilog" Version="3.1.1" />
  </ItemGroup>
</Project>
"""
    pins = parse_csproj(content, "proj.csproj")
    by_name = {p.dependency_name: p.constraint for p in pins}
    assert by_name["TargetFramework"] == "net8.0"
    assert by_name["Newtonsoft.Json"] == "13.0.3"
    assert by_name["Serilog"] == "3.1.1"


def test_csproj_package_reference_without_version_is_skipped() -> None:
    content = '<PackageReference Include="SomePkg" />'
    pins = parse_csproj(content, "proj.csproj")
    assert pins == []


# --- Gemfile -----------------------------------------------------------


def test_gemfile_basic_pin() -> None:
    content = "gem 'rails', '~> 7.1.0'\ngem \"pg\", '>= 1.5'\n"
    pins = parse_gemfile(content, "Gemfile")
    by_name = {p.dependency_name: p.constraint for p in pins}
    assert by_name["rails"] == "~> 7.1.0"
    assert by_name["pg"] == ">= 1.5"


def test_gemfile_unpinned_gem_produces_no_pin() -> None:
    pins = parse_gemfile("gem 'rails'\n", "Gemfile")
    assert pins == []


# --- Pipfile -----------------------------------------------------------


def test_pipfile_packages_and_dev_packages() -> None:
    content = """
[packages]
requests = "==2.31.0"
django = "*"

[dev-packages]
pytest = ">=7.0"
"""
    pins = parse_pipfile(content, "Pipfile")
    by_name = {p.dependency_name: p.constraint for p in pins}
    assert by_name["requests"] == "==2.31.0"
    assert by_name["pytest"] == ">=7.0"
    # "*" means no real constraint — must not appear as a fabricated pin.
    assert "django" not in by_name


def test_pipfile_table_form_version() -> None:
    content = """
[packages]
requests = {version = "==2.31.0", extras = ["security"]}
"""
    pins = parse_pipfile(content, "Pipfile")
    assert len(pins) == 1
    assert pins[0].dependency_name == "requests"
    assert pins[0].constraint == "==2.31.0"


def test_pipfile_malformed_returns_empty() -> None:
    assert parse_pipfile("[[[not valid", "Pipfile") == []


# --- cross-format: conflicting pins across two manifest files -------------


def test_conflicting_pins_across_two_manifests_are_both_preserved() -> None:
    """If two project manifests pin the same dependency to different
    constraints, the Project Scanner's job is to report both — resolving
    or silently picking one would hide a real conflict from the user.
    (The Comparison Engine, not the parser, decides what to do with
    multiple pins for the same dependency.)"""
    pins_a = parse_requirements_txt("requests==2.28.0\n", "/projA/requirements.txt")
    pins_b = parse_requirements_txt("requests==2.31.0\n", "/projB/requirements.txt")
    combined = pins_a + pins_b

    constraints = {p.constraint for p in combined if p.dependency_name == "requests"}
    assert constraints == {"==2.28.0", "==2.31.0"}
    paths = {p.manifest_path for p in combined if p.dependency_name == "requests"}
    assert paths == {"/projA/requirements.txt", "/projB/requirements.txt"}


# Built with assistance from Claude Code by Anthropic.
