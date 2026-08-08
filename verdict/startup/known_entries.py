#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Curated editorial text for well-known startup entries — UX_SPEC.md 5.

No description-library reuse is possible here (confirmed via research):
verdict/descriptions/library.py's get_description() is winget-only and
degrades to "unavailable" whenever no winget_id exists, which is the
case for every startup entry (a registry Run value or Startup-folder
shortcut has no package id at all). Rather than leave every entry
unlabeled, or invent plausible-sounding text for entries this project
hasn't actually verified, this module holds a small, explicitly
hand-researched table — same standard as
verdict/categorization/categorizer.py's marker lists: entries here are
real, commonly-seen Windows startup items with genuinely well-known
behavior, not guessed at from the name alone. An entry NOT in this
table returns None from get_startup_description() — the UI renders an
explicit "No information available for this entry yet" line, never a
fabricated guess dressed as a real answer, per this project's Trust
Model (ARCHITECTURE.md 4).

Keys are matched against a normalized (lowercased, alphanumeric-only)
form of the entry's name — same crude-but-effective normalization
style as verdict/icons/extractor.py's _normalize_for_name_match, since
this only needs to catch common real-world name variants (e.g.
"OneDrive" vs "Microsoft OneDrive"), not perform real fuzzy matching.
"""

from __future__ import annotations

from verdict.models import StartupDescription, StartupEntry


def _normalize(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


_KNOWN_ENTRIES: dict[str, StartupDescription] = {
    "onedrive": StartupDescription(
        what_it_is="Microsoft OneDrive's background sync client, keeping your OneDrive folder in sync with the cloud.",
        editorial_note="Commonly kept running if you actively use OneDrive for file sync. Safe to disable if you don't use OneDrive — files already synced stay on disk, only the ongoing sync stops.",
    ),
    "steamclientbootstrapper": StartupDescription(
        what_it_is="Steam's launcher, pre-starting so the Steam client and its games open faster.",
        editorial_note="Safe to disable if you'd rather launch Steam manually — this only affects startup speed, not whether Steam or your games work.",
    ),
    "steam": StartupDescription(
        what_it_is="Steam's launcher, pre-starting so the Steam client and its games open faster.",
        editorial_note="Safe to disable if you'd rather launch Steam manually — this only affects startup speed, not whether Steam or your games work.",
    ),
    "discord": StartupDescription(
        what_it_is="Discord's chat/voice client, starting in the background so it's ready when you open it.",
        editorial_note="Often safe to disable if you don't need Discord notifications the moment you log in — it still works fine launched manually.",
    ),
    "spotify": StartupDescription(
        what_it_is="Spotify's music client, pre-starting so playback is ready faster when opened.",
        editorial_note="Safe to disable if you don't listen to music immediately after logging in.",
    ),
    "cortana": StartupDescription(
        what_it_is="Windows' built-in Cortana assistant background process.",
        editorial_note="Commonly safe to disable — most users interact with Cortana rarely if at all, and disabling it doesn't affect other Windows search features.",
    ),
    "nvidiacontainer": StartupDescription(
        what_it_is="NVIDIA's background telemetry/container service, part of the GeForce Experience/NVIDIA App ecosystem.",
        editorial_note="Generally safe to leave running for driver-related features (GPU monitoring, ShadowPlay); disabling can affect those features but won't break basic GPU function.",
    ),
    "realtekhdaudiomanager": StartupDescription(
        what_it_is="Realtek's audio control panel tray helper.",
        editorial_note="Safe to disable — this only affects whether the audio control panel is quick to access from the tray, not whether audio itself works.",
    ),
    "adobearmhelper": StartupDescription(
        what_it_is="Adobe's Application Manager background updater, checking for updates to installed Adobe products.",
        editorial_note="Safe to disable if you don't mind checking for Adobe updates manually — Adobe apps themselves still run fine.",
    ),
    "teamsmachineinstaller": StartupDescription(
        what_it_is="Microsoft Teams' background startup helper.",
        editorial_note="Often safe to disable if you don't need Teams notifications immediately at login — Teams still opens fine manually.",
    ),
    "epicgameslauncher": StartupDescription(
        what_it_is="Epic Games Launcher's background pre-start helper.",
        editorial_note="Safe to disable if you'd rather launch Epic Games manually — only affects launch speed, not game functionality.",
    ),
    # Added 2026-08-08 after real-machine QA found these landing in
    # the "no information available" fallback — real registry Run
    # values confirmed via an actual scan on this machine, researched
    # individually rather than guessed at from the name alone.
    "securityhealth": StartupDescription(
        what_it_is="Windows Security's own background health-check service (Windows Defender/Security Center's system tray icon and status monitoring).",
        editorial_note="Not recommended to disable — this is part of Windows' own built-in security monitoring, not third-party software. Disabling it stops the Security app from showing your protection status, not your actual protection.",
    ),
    "corsairicue5software": StartupDescription(
        what_it_is="Corsair iCUE, the control software for Corsair keyboards/mice/RGB peripherals and lighting effects.",
        editorial_note="Safe to disable if you don't need RGB lighting profiles or peripheral settings applied automatically at login — plugged-in devices keep whatever settings were last saved to them.",
    ),
    "dockerdesktop": StartupDescription(
        what_it_is="Docker Desktop's background engine, pre-starting so containers can run without manually launching Docker first.",
        editorial_note="Safe to disable if you don't use Docker every session — it uses real background CPU/RAM even when idle, and starts fine manually when you actually need it.",
    ),
    "microsoftcopilotautolaunch": StartupDescription(
        what_it_is="Windows' built-in Copilot AI assistant, set to open automatically at login.",
        editorial_note="Safe to disable if you don't use Copilot regularly — it still opens normally from the Start menu/taskbar when you want it.",
    ),
    "sunjavaupdatesched": StartupDescription(
        what_it_is="Oracle Java's background update checker (a legacy holdover name from when Java was owned by Sun Microsystems).",
        editorial_note="Safe to disable if you don't mind checking for Java updates manually — installed Java applications still run fine without this scheduler.",
    ),
    "tvncontrol": StartupDescription(
        what_it_is="TightVNC's tray control applet, for managing the TightVNC remote-desktop server.",
        editorial_note="Only needed if you use TightVNC to allow remote access to this machine — safe to disable if you don't use remote desktop via TightVNC.",
    ),
    "picpickstart": StartupDescription(
        what_it_is="PicPick's background startup helper (PicPick is a screenshot/screen-capture tool), pre-starting so its screen-capture hotkeys are ready at login.",
        editorial_note="Safe to disable if you don't need PicPick's capture hotkeys available immediately — the app still opens fine manually.",
    ),
}


def get_startup_description(entry: StartupEntry) -> StartupDescription | None:
    """Looks up curated editorial text for a startup entry. Tries an
    exact normalized match first (cheap, unambiguous), then falls back
    to checking whether a table key appears as a substring of the
    normalized name — real registry DisplayName values commonly prefix
    a vendor name ('Microsoft OneDrive' vs the table's 'onedrive' key),
    same substring-matching precedent as categorizer.py's marker lists.
    Returns None (never a guess) if nothing matches — see module
    docstring for why an unrecognized entry must render an honest 'no
    information available' line rather than fabricated reasoning."""
    normalized = _normalize(entry.name)

    exact = _KNOWN_ENTRIES.get(normalized)
    if exact is not None:
        return exact

    for key, description in _KNOWN_ENTRIES.items():
        if key in normalized:
            return description

    return None


# Built with assistance from Claude Code by Anthropic.
