#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Heuristic software categorization — UX_SPEC.md 3.

Guesses a SoftwareCategory from install path and publisher/name signals.
This is intentionally a best-effort guess, not an authority: a manual
CategoryOverrideStore correction always wins (see categorize_app below and
overrides.py). An app the heuristic doesn't recognize returns
'Uncategorized' — never a low-confidence guess dressed up as a real
answer, per the project's Trust Model (ARCHITECTURE.md 4).
"""

from __future__ import annotations

from verdict.categorization.overrides import CategoryOverrideStore, override_key
from verdict.models import InstalledApp, SoftwareCategory

# Path fragments strongly associated with game storefronts/launchers.
# Checked against install_path, case-insensitively.
_GAME_PATH_MARKERS = (
    "steamapps",
    "epic games",
    "gog galaxy",
    "\\gog games\\",
    "ubisoft\\ubisoft game launcher",
    "riot games",
    "battle.net",
    "\\ea games\\",
)

# Publisher/name substrings associated with game launchers, engines, and
# well-known titles that don't reliably install under a storefront path
# (e.g. standalone/GOG-style installs). Kept as an explicit, reviewable
# list rather than an ever-growing per-title guess — an unrecognized
# title correctly lands in Uncategorized, per this module's Trust Model
# obligation, rather than trying to be a full game-name database.
_GAME_MARKERS = (
    "battle.net",
    "riot games",
    "activision",
    "electronic arts",
    "ubisoft",
    "bethesda",
    "cd projekt",
    "2k games",
    "bungie",
    "redlauncher",
    "throne and liberty",
    "thehunter",
)

# Publisher/name substrings associated with development tooling.
_DEV_TOOL_MARKERS = (
    "jetbrains",
    "microsoft visual studio",
    "python software foundation",
    "python 3.",
    "node.js",
    "docker",
    " git",
    "github",
    "eclipse adoptium",
    "unity technologies",
    "unity hub",
    "postman",
    "visual studio code",
    "notepad++",
    "putty",
    "windows sdk",
    "windows subsystem for linux",
    "db browser for sqlite",
    "blender",
    "openscad",
    "raspberry pi imager",
    "android studio",
)

# Publisher/name substrings for redistributable runtimes / system
# dependencies. These are neither "software you chose to install" in the
# Dev Tools sense nor games/utilities — they're plumbing other software
# depends on. Classified as Utilities (system-level, not user-facing
# purpose) rather than invented as a sixth category, since UX_SPEC.md 1
# fixed the category set and a runtime genuinely is a system utility.
_RUNTIME_MARKERS = (
    "microsoft visual c++",
    "microsoft .net",
    "microsoft windows desktop runtime",
    ".net runtime",
    "java ",
    "nvm for windows",
)

# Publisher/name substrings associated with system utilities.
_UTILITY_MARKERS = (
    "piriform",
    "ccleaner",
    "7-zip",
    "winrar",
    "cpuid",
    "speccy",
    "malwarebytes",
    "driver booster",
    # RGB/peripheral control software — hardware-adjacent utilities, not
    # games or productivity tools, even though they're often bundled by
    # a hardware vendor whose name might otherwise suggest Dev Tools.
    "aura",
    "gamer rgb",
    "g hub",
    "keyboard hal",
    "mouse hal",
    "mousepad hal",
    "gameinput",
)

# Publisher/name substrings associated with productivity software.
_PRODUCTIVITY_MARKERS = (
    "libreoffice",
    "microsoft office",
    "microsoft 365",
    "adobe acrobat",
    "notion",
    "slack",
    "zoom",
    "microsoft teams",
    "google chrome",
    "mozilla firefox",
    "microsoft edge",
)


def _matches_any(haystack: str, markers: tuple[str, ...]) -> bool:
    return any(marker in haystack for marker in markers)


def guess_category(app: InstalledApp) -> SoftwareCategory:
    """Best-effort heuristic guess. Never raises; unrecognized apps return
    'Uncategorized' rather than a low-confidence guess."""
    name_lower = app.name.lower()
    publisher_lower = (app.publisher or "").lower()
    path_lower = (app.install_path or "").lower()

    if _matches_any(path_lower, _GAME_PATH_MARKERS):
        return "Games"

    combined = f"{name_lower} {publisher_lower}"

    if _matches_any(combined, _GAME_MARKERS):
        return "Games"
    # Runtimes are checked before Dev Tools/Utilities markers: a string
    # like "Microsoft Visual C++" would otherwise never reach this check
    # if Dev Tools were tested first and happened to also match — keeping
    # runtime classification as its own early, specific check avoids that
    # ordering trap rather than relying on marker-list mutual exclusivity.
    if _matches_any(combined, _RUNTIME_MARKERS):
        return "Utilities"
    if _matches_any(combined, _DEV_TOOL_MARKERS):
        return "Development Tools"
    if _matches_any(combined, _UTILITY_MARKERS):
        return "Utilities"
    if _matches_any(combined, _PRODUCTIVITY_MARKERS):
        return "Productivity"

    return "Uncategorized"


def categorize_app(app: InstalledApp, overrides: CategoryOverrideStore) -> SoftwareCategory:
    """The public entry point: checks the user's manual override first,
    falls back to the heuristic guess. This is the only function UI code
    should call — never call guess_category directly for display, or a
    user's correction will appear to silently revert on the next scan."""
    key = override_key(winget_id=app.winget_id, app_name=app.name)
    override = overrides.get(key)
    if override is not None:
        return override
    return guess_category(app)


# Built with assistance from Claude Code by Anthropic.
