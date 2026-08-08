#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Persisted user corrections to software categorization.

Per UX_SPEC.md 3: the heuristic classifier is a starting guess, not a
final answer. Any manual recategorization the user makes must win over
the heuristic on every future scan. This module is the persistence layer
for that — deliberately separate from the heuristic itself (categorizer.py)
so "what the heuristic thinks" and "what the user actually decided" never
get tangled into one function.

Storage location follows the same pattern as ProjectScannerConfig
(%APPDATA%\\Verdict\\...) established in verdict/project_scanner/config.py.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from verdict.models import SoftwareCategory

_VALID_CATEGORIES: frozenset[SoftwareCategory] = frozenset(
    {"Games", "Development Tools", "Utilities", "System Components", "Productivity", "Uncategorized"}
)


def default_overrides_path() -> Path:
    """%APPDATA%\\Verdict\\category_overrides.json on Windows, falling back
    to the current directory if APPDATA isn't set (e.g. test environments).
    A missing file is not an error — it just means no corrections exist yet.
    """
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "category_overrides.json"


class CategoryOverrideStore:
    """Maps an app identity to a user-chosen SoftwareCategory.

    Keyed by winget_id where available (stable across scans), falling back
    to a normalized app name when no winget_id exists — mirroring the same
    fallback reasoning used for matching in verdict/scanner/system_scanner.py.
    """

    def __init__(self, overrides: dict[str, SoftwareCategory]) -> None:
        self._overrides = dict(overrides)

    @classmethod
    def load(cls, path: Path | None = None) -> "CategoryOverrideStore":
        target = path if path is not None else default_overrides_path()
        if not target.exists():
            return cls({})

        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A corrupted or unreadable override file must never crash the
            # app or silently discard the user's other settings — fail
            # closed to "no overrides" rather than raising, consistent with
            # ProjectScannerConfig.from_json_file's handling of a missing
            # file.
            return cls({})

        if not isinstance(raw, dict):
            return cls({})

        overrides: dict[str, SoftwareCategory] = {}
        for key, value in raw.items():
            if isinstance(key, str) and value in _VALID_CATEGORIES:
                overrides[key] = value  # type: ignore[assignment]

        return cls(overrides)

    def save(self, path: Path | None = None) -> None:
        target = path if path is not None else default_overrides_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self._overrides, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def get(self, key: str) -> SoftwareCategory | None:
        return self._overrides.get(key)

    def set(self, key: str, category: SoftwareCategory) -> None:
        self._overrides[key] = category

    def __len__(self) -> int:
        return len(self._overrides)


def override_key(*, winget_id: str | None, app_name: str) -> str:
    """The lookup key used for both storing and reading an override.

    winget_id is preferred (stable, unambiguous). When absent, falls back
    to a lowercased app name — less stable across version-string changes
    in a DisplayName, but still meaningfully better than losing the
    override entirely for apps winget doesn't track.
    """
    if winget_id:
        return f"winget:{winget_id}"
    return f"name:{app_name.strip().lower()}"


# Built with assistance from Claude Code by Anthropic.
