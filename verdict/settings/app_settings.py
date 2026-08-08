#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""User-facing app preferences (theme, scan display mode, description
length) — distinct from ProjectScannerConfig (verdict/project_scanner/
config.py), which governs *what gets scanned*, not how the UI behaves.
Same load/save/fail-closed pattern as that module and every other
%APPDATA%\\Verdict\\ persisted file in this codebase (EnrichmentCache,
CategoryOverrideStore).

``theme`` currently only has one real value ("dark") — theme.py is a
flat module of hex constants locked to a single dark-mode mockup
(design/DESIGN_DIRECTION.md), and no light palette exists yet. The
field still models "dark" / "light" / "auto" so the Settings UI and
this persisted preference don't need to change shape again once a real
light palette is designed; "light" and "auto" are accepted and stored,
but the UI's theme control explicitly labels them "coming soon" rather
than silently applying a palette that doesn't exist (per this
project's Trust Model: never present an unbuilt option as if it works).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Theme = Literal["dark", "light", "auto"]
DescriptionLength = Literal["short", "full"]

_VALID_THEMES: frozenset[str] = frozenset({"dark", "light", "auto"})
_VALID_DESCRIPTION_LENGTHS: frozenset[str] = frozenset({"short", "full"})


@dataclass(frozen=True, slots=True)
class AppSettings:
    """User preferences for how the app looks/behaves during a scan.
    Every field has a sensible default so a missing/corrupt settings
    file degrades to "app behaves as it always has," never a crash."""

    theme: Theme = "dark"
    silent_scan: bool = False
    """When True, scan runs without swapping to the live progress screen
    — the report appears directly once the scan completes. Default False
    preserves the existing behavior (see progress_view.py) rather than
    silently changing it for users who haven't touched Settings."""
    description_length: DescriptionLength = "short"

    @staticmethod
    def from_json_file(path: Path) -> AppSettings:
        """A missing or malformed file yields the all-defaults
        AppSettings() rather than raising — same fail-closed contract as
        ProjectScannerConfig.from_json_file."""
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return AppSettings()

        if not isinstance(raw, dict):
            return AppSettings()

        theme = raw.get("theme")
        if theme not in _VALID_THEMES:
            theme = "dark"

        silent_scan = raw.get("silent_scan")
        if not isinstance(silent_scan, bool):
            silent_scan = False

        description_length = raw.get("description_length")
        if description_length not in _VALID_DESCRIPTION_LENGTHS:
            description_length = "short"

        return AppSettings(
            theme=theme,
            silent_scan=silent_scan,
            description_length=description_length,
        )

    def to_json_file(self, path: Path) -> None:
        payload = {
            "theme": self.theme,
            "silent_scan": self.silent_scan,
            "description_length": self.description_length,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def default_settings_path() -> Path:
    """%APPDATA%\\Verdict\\app_settings.json on Windows, falling back to
    the current directory in non-Windows dev/test environments — same
    fallback pattern as every other %APPDATA% path helper in this
    codebase."""
    import os

    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "app_settings.json"


# Built with assistance from Claude Code by Anthropic.
