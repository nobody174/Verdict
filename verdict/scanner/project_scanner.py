#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Project Scanner — ARCHITECTURE.md 3.2.

Security-mandated constraint (TEAM.md, CLAUDE.md): this module operates
**only** on an explicit, user-configured list of folder paths. It never
walks the filesystem to auto-discover projects, never recurses outside a
configured folder's tree, and never follows the user's whole home/user
directory looking for manifests. If the caller doesn't pass a folder, it
is not scanned — full stop.

Within each configured folder, this module walks the folder's own tree
(subdirectories of a folder the user explicitly opted in are considered
part of that project) looking for known dependency manifest files, and
extracts version pins/constraints from each. Output is a list of
DependencyPin records (verdict/models.py) — the Comparison Engine uses
these to explain "you're on this version because Project X pins it."

Directories conventionally excluded from the walk (node_modules, .git,
venv, etc.) are skipped as an efficiency/noise measure, not a security
boundary — the security boundary is the top-level folder list itself.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from verdict.models import DependencyPin

_EXCLUDED_DIR_NAMES = frozenset(
    {
        ".git", ".hg", ".svn",
        "node_modules", "__pycache__", ".venv", "venv", "env",
        "dist", "build", ".tox", ".mypy_cache", ".pytest_cache",
        "bin", "obj",  # .NET build output — .csproj files here are copies, not source
    }
)

_MANIFEST_FILENAMES = frozenset(
    {"requirements.txt", "pyproject.toml", "package.json", "Gemfile", "Pipfile"}
)


def _iter_manifest_files(root: Path) -> list[Path]:
    """Walks a single configured root folder, returning manifest files
    found anywhere in its tree (excluding noise directories). This is a
    walk *within* an explicitly opted-in folder, not auto-discovery of
    which folders to scan — see module docstring."""
    found: list[Path] = []
    if not root.exists() or not root.is_dir():
        return found

    stack = [root]
    while stack:
        current = stack.pop()
        try:
            entries = list(current.iterdir())
        except OSError:
            continue

        for entry in entries:
            if entry.is_dir():
                if entry.name not in _EXCLUDED_DIR_NAMES:
                    stack.append(entry)
                continue

            if entry.name in _MANIFEST_FILENAMES or entry.suffix == ".csproj":
                found.append(entry)

    return found


# ---------------------------------------------------------------------------
# requirements.txt
# ---------------------------------------------------------------------------

_REQUIREMENTS_LINE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*([<>=!~].*?)\s*(?:#.*)?$"
)


def _parse_requirements_txt(path: Path) -> list[DependencyPin]:
    pins: list[DependencyPin] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return pins

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            # Lines starting with "-" are pip options (-r, --index-url, etc.),
            # not dependency pins.
            continue

        match = _REQUIREMENTS_LINE.match(line)
        if not match:
            continue

        name, _extras, constraint = match.groups()
        if not constraint:
            continue

        pins.append(
            DependencyPin(
                dependency_name=name,
                constraint=constraint.strip(),
                manifest_path=str(path),
                manifest_kind="requirements.txt",
            )
        )

    return pins


# ---------------------------------------------------------------------------
# pyproject.toml
# ---------------------------------------------------------------------------

_PEP508_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def _split_pep508_constraint(requirement: str) -> tuple[str, str] | None:
    """Splits a PEP 508 requirement string like 'requests>=2.0,<3.0' or
    'numpy (>=1.20)' into (name, constraint). Returns None if no version
    constraint is present (unpinned dependency — not a pin, so no
    DependencyPin is produced for it)."""
    # Strip environment markers (";...") and extras ("[...]") for constraint
    # extraction; the bare name is still captured from the original string.
    without_marker = requirement.split(";", 1)[0].strip()

    name_match = _PEP508_NAME.match(without_marker)
    if not name_match:
        return None
    name = name_match.group(1)

    remainder = without_marker[name_match.end():].strip()
    # Drop extras like "[extra1,extra2]" if present.
    if remainder.startswith("["):
        close = remainder.find("]")
        if close != -1:
            remainder = remainder[close + 1:].strip()

    # Constraints may be wrapped in parens per PEP 508, e.g. "(>=1.20)".
    remainder = remainder.strip("()").strip()
    if not remainder:
        return None

    return name, remainder


def _parse_pyproject_toml(path: Path) -> list[DependencyPin]:
    pins: list[DependencyPin] = []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, tomllib.TOMLDecodeError):
        return pins

    project = data.get("project", {})
    if isinstance(project, dict):
        requires_python = project.get("requires-python")
        if isinstance(requires_python, str) and requires_python.strip():
            pins.append(
                DependencyPin(
                    dependency_name="python",
                    constraint=requires_python.strip(),
                    manifest_path=str(path),
                    manifest_kind="pyproject.toml",
                )
            )

        dependencies = project.get("dependencies", [])
        if isinstance(dependencies, list):
            for dep in dependencies:
                if not isinstance(dep, str):
                    continue
                split = _split_pep508_constraint(dep)
                if split is None:
                    continue
                name, constraint = split
                pins.append(
                    DependencyPin(
                        dependency_name=name,
                        constraint=constraint,
                        manifest_path=str(path),
                        manifest_kind="pyproject.toml",
                    )
                )

    return pins


# ---------------------------------------------------------------------------
# package.json
# ---------------------------------------------------------------------------

_PACKAGE_JSON_DEP_FIELDS = ("dependencies", "devDependencies", "engines")


def _parse_package_json(path: Path) -> list[DependencyPin]:
    pins: list[DependencyPin] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return pins

    if not isinstance(data, dict):
        return pins

    for field in _PACKAGE_JSON_DEP_FIELDS:
        section = data.get(field)
        if not isinstance(section, dict):
            continue
        for name, constraint in section.items():
            if not isinstance(name, str) or not isinstance(constraint, str) or not constraint.strip():
                continue
            pins.append(
                DependencyPin(
                    dependency_name=name,
                    constraint=constraint.strip(),
                    manifest_path=str(path),
                    manifest_kind="package.json",
                )
            )

    return pins


# ---------------------------------------------------------------------------
# .csproj
# ---------------------------------------------------------------------------

_CSPROJ_PACKAGE_REFERENCE = re.compile(
    r'<PackageReference\s+[^>]*Include\s*=\s*"([^"]+)"[^>]*Version\s*=\s*"([^"]+)"'
)
# Some .csproj files put attributes in the opposite order.
_CSPROJ_PACKAGE_REFERENCE_ALT = re.compile(
    r'<PackageReference\s+[^>]*Version\s*=\s*"([^"]+)"[^>]*Include\s*=\s*"([^"]+)"'
)
_CSPROJ_TARGET_FRAMEWORK = re.compile(r"<TargetFramework>([^<]+)</TargetFramework>")


def _parse_csproj(path: Path) -> list[DependencyPin]:
    pins: list[DependencyPin] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return pins

    for match in _CSPROJ_PACKAGE_REFERENCE.finditer(text):
        name, version = match.groups()
        pins.append(
            DependencyPin(
                dependency_name=name,
                constraint=version.strip(),
                manifest_path=str(path),
                manifest_kind=".csproj",
            )
        )

    seen_names = {p.dependency_name for p in pins}
    for match in _CSPROJ_PACKAGE_REFERENCE_ALT.finditer(text):
        version, name = match.groups()
        if name in seen_names:
            continue
        pins.append(
            DependencyPin(
                dependency_name=name,
                constraint=version.strip(),
                manifest_path=str(path),
                manifest_kind=".csproj",
            )
        )

    framework_match = _CSPROJ_TARGET_FRAMEWORK.search(text)
    if framework_match:
        pins.append(
            DependencyPin(
                dependency_name="dotnet-target-framework",
                constraint=framework_match.group(1).strip(),
                manifest_path=str(path),
                manifest_kind=".csproj",
            )
        )

    return pins


# ---------------------------------------------------------------------------
# Gemfile
# ---------------------------------------------------------------------------

_GEMFILE_GEM_LINE = re.compile(
    r"""^\s*gem\s+['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]"""
)


def _parse_gemfile(path: Path) -> list[DependencyPin]:
    pins: list[DependencyPin] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return pins

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("#"):
            continue
        match = _GEMFILE_GEM_LINE.match(line)
        if not match:
            continue
        name, constraint = match.groups()
        pins.append(
            DependencyPin(
                dependency_name=name,
                constraint=constraint.strip(),
                manifest_path=str(path),
                manifest_kind="Gemfile",
            )
        )

    return pins


# ---------------------------------------------------------------------------
# Pipfile
# ---------------------------------------------------------------------------


def _parse_pipfile(path: Path) -> list[DependencyPin]:
    """Pipfile is TOML despite its extensionless name."""
    pins: list[DependencyPin] = []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, tomllib.TOMLDecodeError):
        return pins

    for section_name in ("packages", "dev-packages"):
        section = data.get(section_name)
        if not isinstance(section, dict):
            continue
        for name, spec in section.items():
            if isinstance(spec, str):
                constraint = spec
            elif isinstance(spec, dict):
                constraint = spec.get("version")
            else:
                continue

            if not isinstance(constraint, str) or constraint.strip() in ("", "*"):
                # "*" means "any version" in Pipfile syntax — not a pin.
                continue

            pins.append(
                DependencyPin(
                    dependency_name=name,
                    constraint=constraint.strip(),
                    manifest_path=str(path),
                    manifest_kind="Pipfile",
                )
            )

    python_version = data.get("requires", {})
    if isinstance(python_version, dict):
        py_ver = python_version.get("python_version") or python_version.get("python_full_version")
        if isinstance(py_ver, str) and py_ver.strip():
            pins.append(
                DependencyPin(
                    dependency_name="python",
                    constraint=py_ver.strip(),
                    manifest_path=str(path),
                    manifest_kind="Pipfile",
                )
            )

    return pins


_PARSERS = {
    "requirements.txt": _parse_requirements_txt,
    "pyproject.toml": _parse_pyproject_toml,
    "package.json": _parse_package_json,
    "Gemfile": _parse_gemfile,
    "Pipfile": _parse_pipfile,
}


def _parse_manifest(path: Path) -> list[DependencyPin]:
    if path.suffix == ".csproj":
        return _parse_csproj(path)

    parser = _PARSERS.get(path.name)
    if parser is None:
        return []
    return parser(path)


def scan_projects(configured_folders: list[str]) -> list[DependencyPin]:
    """Scans an explicit list of user-configured folder paths for
    dependency manifests and returns every version pin/constraint found.

    Per the Security-mandated constraint (TEAM.md), `configured_folders`
    must be supplied by the caller from user configuration — this
    function performs no discovery of *which* folders to scan, only
    *what's inside* the folders it's given. An empty or missing list
    yields an empty result, not a fallback scan of anything else.
    """
    pins: list[DependencyPin] = []

    for folder in configured_folders:
        root = Path(folder)
        for manifest_path in _iter_manifest_files(root):
            pins.extend(_parse_manifest(manifest_path))

    return pins


# Built with assistance from Claude Code by Anthropic.
