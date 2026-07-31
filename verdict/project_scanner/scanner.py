#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Project Scanner — ARCHITECTURE.md 3.2.

Walks ONLY the folders in a ProjectScannerConfig (see config.py) looking
for known manifest files, and hands their content to the matching parser
in parsers.py. This module never decides which folders to look at — that
decision is made entirely by the caller-supplied config, per the
Security-mandated no-auto-discovery constraint (TEAM.md, CLAUDE.md).
"""

from __future__ import annotations

from pathlib import Path

from verdict.models import DependencyPin
from verdict.project_scanner.config import ProjectScannerConfig
from verdict.project_scanner.parsers import MANIFEST_PARSERS, parse_csproj

# Directories that are never useful to descend into even within a
# user-configured project folder — these are dependency caches/output,
# not source-of-truth manifests, and can be enormous (node_modules
# especially). Skipping them is a performance/sanity measure, not a
# scope-narrowing of the Security constraint: the user still explicitly
# configured the parent folder.
_SKIP_DIR_NAMES = {
    "node_modules",
    ".git",
    "bin",
    "obj",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
}


def _iter_manifest_files(root: Path):
    """Yields (path, parser) for every manifest file found under root,
    skipping noise directories. Not recursive into skipped dirs; still
    recursive elsewhere, since a configured folder may be a monorepo with
    manifests nested in subprojects."""
    if not root.exists() or not root.is_dir():
        return

    stack = [root]
    while stack:
        current = stack.pop()
        try:
            entries = list(current.iterdir())
        except OSError:
            # Permission denied or vanished mid-walk — skip this branch,
            # don't abort the whole scan.
            continue

        for entry in entries:
            try:
                if entry.is_dir():
                    if entry.name not in _SKIP_DIR_NAMES:
                        stack.append(entry)
                    continue
            except OSError:
                continue

            if entry.name in MANIFEST_PARSERS:
                yield entry, MANIFEST_PARSERS[entry.name]
            elif entry.suffix.lower() == ".csproj":
                yield entry, parse_csproj


def scan_projects(config: ProjectScannerConfig) -> list[DependencyPin]:
    """Runs the Project Scan across every folder in ``config.folders``.

    A folder that doesn't exist or can't be read is skipped silently at
    the file-walk level (see _iter_manifest_files) but this is a known,
    intentional simplification for Phase 1: the caller-facing gap is
    tracked as "this folder produced zero pins," which is visible in the
    output shape (fewer manifest_path entries than expected) rather than
    an explicit per-folder status. A richer per-folder status report is a
    reasonable Phase 2+ UX enrichment, not a Phase 1 blocker, since it
    doesn't create any false-confidence risk (missing data here undercounts
    rather than fabricates).
    """
    all_pins: list[DependencyPin] = []
    for folder in config.folders:
        for manifest_path, parser in _iter_manifest_files(folder):
            try:
                content = manifest_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            all_pins.extend(parser(content, str(manifest_path)))

    return all_pins


# Built with assistance from Claude Code by Anthropic.
