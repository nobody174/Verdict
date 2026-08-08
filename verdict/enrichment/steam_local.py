#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Resolves a Steam AppID for a locally-installed game — UX_SPEC.md 4.1
tier 2, Steam/SteamGridDB icon lookup.

Steam writes an authoritative appmanifest_<appid>.acf file into the
"steamapps" folder for every installed game, containing (among other
fields) "appid" and "installdir" in Valve's simple KeyValues text
format. Reading this file gives a 100% reliable AppID directly from the
filesystem, entirely local/offline — no name-matching against
SteamGridDB's search API needed at all, avoiding the same class of
punctuation/edition-suffix mismatch problem
verdict/sources/system_scanner.py's _normalize() already has to work
around for winget matching.

Per this project's "explicit unknown, never fabricate" principle
(ARCHITECTURE.md 4): no match, a missing/unreadable manifest, or an
install_path that isn't under a steamapps folder at all all return
None, never raise.
"""

from __future__ import annotations

import re
from pathlib import Path

_ACF_KV_PATTERN = re.compile(r'"([^"]+)"\s*"([^"]*)"')


def _parse_acf(text: str) -> dict[str, str]:
    """Valve's KeyValues format is nested, but the two fields needed here
    (appid, installdir) both appear as flat top-level "key" "value" pairs
    in every real manifest observed — a full recursive KV parser isn't
    needed for this narrow use. Malformed content simply yields fewer/no
    matches rather than raising."""
    return {key.lower(): value for key, value in _ACF_KV_PATTERN.findall(text)}


def find_steam_app_id(install_path: str | None) -> int | None:
    """Given an installed game's install_path (e.g.
    "D:\\SteamLibrary\\steamapps\\common\\Cyberpunk 2077"), finds the
    sibling appmanifest_*.acf file in the parent steamapps folder whose
    "installdir" matches the trailing path component, and returns its
    appid. Returns None if install_path is empty, not under a steamapps
    folder, or no matching manifest is found."""
    if not install_path:
        return None

    path = Path(install_path)
    target_dir_name = path.name.strip().lower()
    if not target_dir_name:
        return None

    steamapps_dir = _find_steamapps_ancestor(path)
    if steamapps_dir is None:
        return None

    try:
        manifest_paths = list(steamapps_dir.glob("appmanifest_*.acf"))
    except OSError:
        return None

    for manifest_path in manifest_paths:
        try:
            text = manifest_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        fields = _parse_acf(text)
        installdir = fields.get("installdir", "").strip().lower()
        if installdir != target_dir_name:
            continue

        appid_raw = fields.get("appid", "").strip()
        if not appid_raw.isdigit():
            continue
        return int(appid_raw)

    return None


def _find_steamapps_ancestor(path: Path) -> Path | None:
    """Walks up from install_path looking for a "steamapps" folder in the
    path's ancestry — install_path is expected to sit at
    .../steamapps/common/<game folder>, but this doesn't hard-code the
    "common" segment in case a library layout ever varies."""
    for ancestor in path.parents:
        if ancestor.name.lower() == "steamapps":
            return ancestor
    return None


# Built with assistance from Claude Code by Anthropic.
