#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Minimal .env reader for local secrets (SteamGridDB API key today).

Python has no built-in .env support; a hand-rolled reader for the one
KEY=VALUE line this project actually needs avoids pulling in
python-dotenv as a dependency. Looks for .env at the repository root
(two levels up from this file: verdict/enrichment/env.py -> verdict/
-> repo root), consistent with .gitignore's documented location.

Fails closed to None on any problem (missing file, missing key,
unreadable file) — never raises, same contract as every other
lookup/adapter in this codebase.
"""

from __future__ import annotations

from pathlib import Path


def _env_file_path() -> Path:
    return Path(__file__).resolve().parents[2] / ".env"


def get_env_var(name: str) -> str | None:
    """Reads a single KEY=VALUE entry from the repo-root .env file.
    Returns None if the file is missing, unreadable, or doesn't contain
    the requested key with a non-empty value."""
    path = _env_file_path()
    if not path.is_file():
        return None

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        if key.strip() == name:
            value = value.strip()
            return value if value else None

    return None


# Built with assistance from Claude Code by Anthropic.
