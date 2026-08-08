#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Project Scanner configuration — ARCHITECTURE.md 3.2 / TEAM.md Security constraint.

The Project Scanner operates ONLY on folders the user has explicitly
configured. This module is the single choke point that enforces that:
nothing elsewhere in the Project Scanner package accepts a raw path from
anywhere except a ProjectScannerConfig built here. There is deliberately
no "scan my whole drive" or "auto-discover projects" entry point anywhere
in this codebase — see CLAUDE.md's hard rule and TEAM.md's Security veto.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ProjectScannerConfig:
    """The explicit, user-authored list of folders to scan.

    ``folders`` must be populated by the user (via UI settings or a config
    file they edited) — never by walking the filesystem to "find"
    candidates. Non-existent or inaccessible folders are kept in the list
    (not silently dropped) so the scan result can report them as an
    explicit problem rather than quietly scanning fewer folders than the
    user configured.
    """

    folders: tuple[Path, ...] = field(default_factory=tuple)

    @staticmethod
    def from_json_file(path: Path) -> ProjectScannerConfig:
        """Loads a config file the user edited by hand or via Settings UI.

        Expected shape: ``{"folders": ["C:\\\\path\\\\one", "D:\\\\path\\\\two"]}``.
        A missing or malformed file yields an empty config (scan finds
        nothing) rather than raising — the caller is expected to surface
        "no folders configured yet" as an onboarding state, not a crash.
        """
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return ProjectScannerConfig(folders=())

        raw_folders = raw.get("folders", []) if isinstance(raw, dict) else []
        if not isinstance(raw_folders, list):
            return ProjectScannerConfig(folders=())

        folders = tuple(
            Path(entry) for entry in raw_folders if isinstance(entry, str) and entry.strip()
        )
        return ProjectScannerConfig(folders=folders)

    def to_json_file(self, path: Path) -> None:
        """Persists this config so the UI's folder-list settings survive
        a restart. Creates the parent directory (e.g. a fresh
        %APPDATA%\\Verdict\\ on first run) if it doesn't exist yet, since
        the UI's Settings save action is often the very first write this
        app ever makes on a new machine."""
        payload = {"folders": [str(folder) for folder in self.folders]}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


# Built with assistance from Claude Code by Anthropic.
