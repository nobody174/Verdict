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
    # Added after real-machine QA (2026-08-07) found these landing in
    # Uncategorized — publisher/title strings confirmed via a real scan,
    # not guessed.
    "blizzard entertainment",
    "larian studios",
    "redbeet interactive",
    "mojang",
    "roblox",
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
    # Added after real-machine QA (2026-08-07) — confirmed via a real
    # scan. "java(tm) se development kit" has no space after "java" so it
    # doesn't already match _RUNTIME_MARKERS' "java " entry; classified as
    # Dev Tools rather than a runtime since a JDK (as opposed to a bare
    # JRE) is a development toolchain, not just plumbing another app
    # depends on.
    "powershell",
    "godot engine",
    "ollama",
    "java(tm) se development kit",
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

# Publisher/name substrings for vendor hardware/driver background
# plumbing — added 2026-08-07 after real-machine QA found ~35+ such
# entries (NVIDIA alone contributed ~18: containers, telemetry,
# ShadowPlay, PhysX, etc.) being force-fit into Utilities, which was
# already doing double duty for "tools a user actually opens" and
# "background services a user never touches." Deliberately NOT a blanket
# publisher-level rule for ambiguous vendors (ASUS, Corsair) that also
# plausibly ship real user-facing apps: those two are stacked with an
# additional name-substring signal (service/driver/hal/hub-type words) so
# a hypothetical future ASUS *application* isn't silently miscategorized
# just for sharing the publisher name. NVIDIA/AMD/ENE/PHISON/Realtek are
# unambiguous enough (100% background/driver plumbing in every case
# observed) to match on publisher alone.
_SYSTEM_COMPONENT_MARKERS = (
    "nvidia",
    "advanced micro devices",
    "ene technology",
    "ene tech",
    "phison",
    "realtek",
    # RGB/peripheral background control software — moved here from
    # Utilities on 2026-08-07 (per an explicit decision this pass):
    # AURA/iCUE/G HUB and *_HAL entries are background hardware control a
    # user never directly opens, the same conceptual bucket as NVIDIA's
    # containers/telemetry, not a tool like CCleaner or 7-Zip a user
    # deliberately launches. Unambiguous on their own (no legitimate
    # non-hardware-control software uses these exact terms in this
    # dataset), so listed as direct markers rather than requiring the
    # ambiguous-publisher+service-word combination below.
    "aura",
    "gamer rgb",
    "g hub",
    "keyboard hal",
    "mouse hal",
    "mousepad hal",
    "gameinput",
    "icue",
)
# Ambiguous-publisher entries: publisher match alone isn't enough
# confidence (per the module docstring's Trust Model obligation) —
# combined string must also contain one of these background/
# service-oriented words. Covers e.g. "ASUS GLCKIO2 Driver" / "ASUS
# Update Helper" / "ROG Live Service" without assuming every ASUS-
# published entry is background plumbing (a real user-facing ASUS app
# is plausible and should NOT be swept in here).
_SYSTEM_COMPONENT_AMBIGUOUS_PUBLISHERS = ("asus", "asustek", "corsair")
_SYSTEM_COMPONENT_SERVICE_WORDS = ("driver", "service", "hal", "control", "peripheral", "chipset")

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
    # Added after real-machine QA (2026-08-07) — confirmed via a real
    # scan. TechPowerUp GPU-Z is a monitoring/diagnostic utility, not a
    # game/dev tool/system-background-service despite reading GPU
    # hardware info.
    "gimp",
    "paint.net",
    "picpick",
    "win32diskimager",
    "tightvnc",
    "techpowerup",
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
    # Added after real-machine QA (2026-08-07) — confirmed via a real
    # scan.
    "discord",
    "capcut",
)


def _matches_any(haystack: str, markers: tuple[str, ...]) -> bool:
    return any(marker in haystack for marker in markers)


def _matches_system_component(combined: str, publisher_lower: str) -> bool:
    """True for unambiguous vendor/hardware-plumbing markers, or for an
    ambiguous-publisher match (ASUS/Corsair) additionally paired with a
    background/service-oriented word — see _SYSTEM_COMPONENT_MARKERS'
    module-level comment for the reasoning."""
    if _matches_any(combined, _SYSTEM_COMPONENT_MARKERS):
        return True
    publisher_is_ambiguous = any(marker in publisher_lower for marker in _SYSTEM_COMPONENT_AMBIGUOUS_PUBLISHERS)
    return publisher_is_ambiguous and _matches_any(combined, _SYSTEM_COMPONENT_SERVICE_WORDS)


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
    # System Components is checked before Utilities: several of its
    # markers (aura, keyboard hal, etc.) previously lived in
    # _UTILITY_MARKERS before this category existed, and per an explicit
    # decision this pass (2026-08-07), background hardware-control
    # software should land in System Components even where it would also
    # incidentally match a remaining Utilities marker.
    if _matches_system_component(combined, publisher_lower):
        return "System Components"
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
