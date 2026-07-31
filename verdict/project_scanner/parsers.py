#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Manifest file parsers — ARCHITECTURE.md 3.2.

Each function here takes the raw text content of one manifest file and
the path it came from, and returns the DependencyPin entries found in it.
Parsers are intentionally conservative: a line/entry that doesn't clearly
express a version constraint is skipped, not guessed at. A missed pin is
a smaller trust violation than a fabricated one — per the Trust Model
(ARCHITECTURE.md 4), false confidence is the failure mode this project
exists to avoid.

None of these functions touch the filesystem — they operate on text
already read by project_scanner/scanner.py, keeping I/O and parsing
logic separated for easier testing.
"""

from __future__ import annotations

import json
import re

from verdict.models import DependencyPin

# --- requirements.txt -------------------------------------------------

# Matches "name==1.2.3", "name>=1.2,<2.0", "name~=1.4", with optional
# extras ("name[extra]==1.2.3") and optional inline whitespace/comments.
_REQUIREMENTS_LINE = re.compile(
    r"""^\s*
    (?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)
    (?:\[[^\]]*\])?          # optional extras, e.g. requests[security]
    \s*
    (?P<constraint>(?:==|>=|<=|~=|!=|>|<)[^\s;#]+(?:\s*,\s*(?:==|>=|<=|~=|!=|>|<)[^\s;#]+)*)
    """,
    re.VERBOSE,
)


def parse_requirements_txt(content: str, manifest_path: str) -> list[DependencyPin]:
    """Parses pip `requirements.txt` syntax.

    Deliberately does NOT attempt to resolve `-r other.txt` includes,
    VCS/URL requirements (`git+https://...`), or unpinned bare names
    (`requests` with no version specifier at all) — those carry no
    constraint to report, which is correct: an unpinned dependency is not
    a pin.
    """
    pins: list[DependencyPin] = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        if "@" in line and "==" not in line.split("@")[0]:
            # Looks like a VCS/URL requirement (e.g. "pkg @ git+https://...")
            # rather than a version pin; skip rather than misparse.
            continue

        match = _REQUIREMENTS_LINE.match(line)
        if not match:
            continue

        pins.append(
            DependencyPin(
                dependency_name=match.group("name"),
                constraint=match.group("constraint").strip(),
                manifest_path=manifest_path,
                manifest_kind="requirements.txt",
            )
        )
    return pins


# --- pyproject.toml -----------------------------------------------------


def parse_pyproject_toml(content: str, manifest_path: str) -> list[DependencyPin]:
    """Parses `[project] dependencies` and `requires-python` from
    pyproject.toml (PEP 621 style). Does not attempt to parse
    Poetry's legacy `[tool.poetry.dependencies]` table format, which uses
    a different (non-PEP-508) constraint syntax — that is a real gap,
    logged in BLOCKERS.md rather than half-implemented with guesses.
    """
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover - py<3.11 fallback path
        return []

    try:
        data = tomllib.loads(content)
    except tomllib.TOMLDecodeError:
        return []

    pins: list[DependencyPin] = []
    project = data.get("project", {})
    if not isinstance(project, dict):
        return pins

    requires_python = project.get("requires-python")
    if isinstance(requires_python, str) and requires_python.strip():
        pins.append(
            DependencyPin(
                dependency_name="python",
                constraint=requires_python.strip(),
                manifest_path=manifest_path,
                manifest_kind="pyproject.toml",
            )
        )

    dependencies = project.get("dependencies", [])
    if isinstance(dependencies, list):
        for entry in dependencies:
            if not isinstance(entry, str):
                continue
            match = _REQUIREMENTS_LINE.match(entry.strip())
            if not match:
                continue
            pins.append(
                DependencyPin(
                    dependency_name=match.group("name"),
                    constraint=match.group("constraint").strip(),
                    manifest_path=manifest_path,
                    manifest_kind="pyproject.toml",
                )
            )

    return pins


# --- package.json ---------------------------------------------------------


def parse_package_json(content: str, manifest_path: str) -> list[DependencyPin]:
    """Parses npm `package.json`: `dependencies`, `devDependencies`,
    and the `engines` field (e.g. `{"node": "20.x"}`)."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, dict):
        return []

    pins: list[DependencyPin] = []

    for section in ("dependencies", "devDependencies"):
        deps = data.get(section)
        if not isinstance(deps, dict):
            continue
        for name, constraint in deps.items():
            if not isinstance(name, str) or not isinstance(constraint, str):
                continue
            if not constraint.strip():
                continue
            pins.append(
                DependencyPin(
                    dependency_name=name,
                    constraint=constraint.strip(),
                    manifest_path=manifest_path,
                    manifest_kind="package.json",
                )
            )

    engines = data.get("engines")
    if isinstance(engines, dict):
        for name, constraint in engines.items():
            if not isinstance(name, str) or not isinstance(constraint, str):
                continue
            if not constraint.strip():
                continue
            pins.append(
                DependencyPin(
                    dependency_name=name,
                    constraint=constraint.strip(),
                    manifest_path=manifest_path,
                    manifest_kind="package.json",
                )
            )

    return pins


# --- .csproj (MSBuild XML) ---------------------------------------------


_PACKAGE_REFERENCE = re.compile(
    r'<PackageReference\s+[^>]*Include\s*=\s*"(?P<name>[^"]+)"[^>]*/?>'
    r'(?:.*?)?',
    re.IGNORECASE | re.DOTALL,
)
_VERSION_ATTR = re.compile(r'Version\s*=\s*"(?P<version>[^"]+)"', re.IGNORECASE)
_TARGET_FRAMEWORK = re.compile(
    r"<TargetFramework>(?P<tfm>[^<]+)</TargetFramework>", re.IGNORECASE
)


def parse_csproj(content: str, manifest_path: str) -> list[DependencyPin]:
    """Parses `<PackageReference Include="X" Version="Y" />` entries and
    `<TargetFramework>` from a .csproj file.

    Uses regex rather than a full XML parser deliberately: .csproj files
    are simple enough in practice that this is reliable, and a regex
    approach degrades gracefully (skips what it can't confidently match)
    rather than raising on any XML quirk (BOM, comments, non-standard
    namespaces) a full parser might choke on.
    """
    pins: list[DependencyPin] = []

    tfm_match = _TARGET_FRAMEWORK.search(content)
    if tfm_match:
        pins.append(
            DependencyPin(
                dependency_name="TargetFramework",
                constraint=tfm_match.group("tfm").strip(),
                manifest_path=manifest_path,
                manifest_kind=".csproj",
            )
        )

    # Match each <PackageReference ...> tag (self-closing or with a
    # separate Version child element is NOT handled here — only the
    # common inline-attribute form; the multi-line child-element form is
    # a known gap, logged rather than guessed at).
    for tag_match in re.finditer(r"<PackageReference\b[^>]*>", content, re.IGNORECASE):
        tag = tag_match.group(0)
        name_match = re.search(r'Include\s*=\s*"(?P<name>[^"]+)"', tag, re.IGNORECASE)
        version_match = _VERSION_ATTR.search(tag)
        if not name_match or not version_match:
            continue
        pins.append(
            DependencyPin(
                dependency_name=name_match.group("name").strip(),
                constraint=version_match.group("version").strip(),
                manifest_path=manifest_path,
                manifest_kind=".csproj",
            )
        )

    return pins


# --- Gemfile --------------------------------------------------------------

_GEM_LINE = re.compile(
    r"""^\s*gem\s+
    ['"](?P<name>[^'"]+)['"]
    \s*,\s*
    ['"](?P<constraint>[^'"]+)['"]
    """,
    re.VERBOSE,
)


def parse_gemfile(content: str, manifest_path: str) -> list[DependencyPin]:
    """Parses `gem 'name', '~> 1.2.3'` lines from a Ruby Gemfile.

    Only the common single-constraint form is handled; multi-constraint
    forms (`gem 'x', '>= 1.0', '< 2.0'`) and `gemspec`/`source` blocks are
    out of scope for Phase 1 — an unmatched line simply contributes no
    pin, which is the conservative/correct default.
    """
    pins: list[DependencyPin] = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _GEM_LINE.match(line)
        if not match:
            continue
        pins.append(
            DependencyPin(
                dependency_name=match.group("name"),
                constraint=match.group("constraint").strip(),
                manifest_path=manifest_path,
                manifest_kind="Gemfile",
            )
        )
    return pins


# --- Pipfile ------------------------------------------------------------


def parse_pipfile(content: str, manifest_path: str) -> list[DependencyPin]:
    """Parses `[packages]` and `[dev-packages]` tables from a Pipfile
    (which is TOML). A bare `"*"` constraint (meaning "any version") is
    skipped — that's explicitly "no pin", not a pin with an empty value.
    """
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover
        return []

    try:
        data = tomllib.loads(content)
    except tomllib.TOMLDecodeError:
        return []

    pins: list[DependencyPin] = []
    for section in ("packages", "dev-packages"):
        table = data.get(section)
        if not isinstance(table, dict):
            continue
        for name, spec in table.items():
            if not isinstance(name, str):
                continue
            if isinstance(spec, str):
                constraint = spec.strip()
            elif isinstance(spec, dict):
                version = spec.get("version")
                constraint = version.strip() if isinstance(version, str) else None
            else:
                constraint = None

            if not constraint or constraint == "*":
                continue

            pins.append(
                DependencyPin(
                    dependency_name=name,
                    constraint=constraint,
                    manifest_path=manifest_path,
                    manifest_kind="Pipfile",
                )
            )
    return pins


# Maps a manifest filename to its parser. Used by project_scanner/scanner.py
# to decide which parser applies to a discovered file, without that module
# needing to know parsing details.
MANIFEST_PARSERS = {
    "requirements.txt": parse_requirements_txt,
    "pyproject.toml": parse_pyproject_toml,
    "package.json": parse_package_json,
    "Gemfile": parse_gemfile,
    "Pipfile": parse_pipfile,
}
"""Exact-filename matches. `.csproj` is handled separately in
project_scanner/scanner.py since it matches by extension against an
arbitrary project-named file, not a fixed filename."""


# Built with assistance from Claude Code by Anthropic.
