#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""App-icon extraction — UX_SPEC.md 4.0.

Extracts each app's own real icon, mostly local/offline — tier 0's two
sub-tiers are the only ones that touch the network (SteamGridDB), and
both fail closed to the local tiers below on any failure.

Resolution tiers, each only attempted if the previous produced nothing:

0a. **Steam/SteamGridDB by AppID** (UX_SPEC.md 4.1 tier 2) — only
    attempted when install_path sits under a "steamapps" folder.
    Resolves a Steam AppID locally via verdict.enrichment.steam_local
    (no network, no fuzzy matching), then fetches a curated icon from
    SteamGridDB (verdict.enrichment.steamgriddb) — community-uploaded
    icons are typically more consistently square/higher quality than
    what a Steam game's own .exe embeds (many embed the generic Steam
    client icon or an oddly-sized resource).
0b. **Steam/SteamGridDB by name** (added 2026-08-08 audit) — only
    attempted for "Games"-category apps (per the is_game param, set by
    the caller — this module has no categorizer dependency of its own)
    NOT under a steamapps folder, i.e. GOG/Epic/standalone game
    installs tier 0a can't reach at all (no local Steam manifest
    exists for them). Uses SteamGridDB's name-search endpoint, but
    only ever accepts an EXACT normalized name match — confirmed via a
    real live query that a search for "Destiny 2" also returns
    unrelated games like "Tales of Destiny 2" — a near-miss is treated
    as no result, never a guessed icon shown with confidence. See
    steamgriddb.py's fetch_icon_url_by_name docstring for the full
    Trust Model reasoning.
    Both 0a/0b fall through silently to tier 1 on any failure (no API
    key configured, no match found, network error) — same "never
    raise, never fabricate" contract as the rest of this module.
1. **DisplayIcon** (registry value installers populate specifically for
   this purpose — confirmed via web research this is the field Windows'
   own Control Panel/uninstall UI uses). Can point to a `.ico` file
   directly, or an `.exe`/`.dll` (optionally with a `,N` resource-index
   suffix). More reliable than guessing from InstallLocation when
   present: confirmed on a real machine during manual QA that Cyberpunk
   2077's InstallLocation pointed to a folder that no longer existed on
   disk (moved/stale), while its DisplayIcon correctly pointed to a real,
   valid .ico file Steam had pre-generated.
2. **install_path as a direct .exe file** — some registry entries
   populate InstallLocation with a file rather than a folder.
3. **install_path as a folder — bounded recursive search** for a
   representative .exe. Confirmed via manual QA (Epic Games Launcher)
   that InstallLocation is frequently a parent folder with the real
   binary several directories deep, and that naively picking "the
   largest .exe found by recursing" is a real trap, not just a
   theoretical one: Epic's own install tree has 26 .exe files, and the
   single largest by file size is a bundled 300MB installer helper, not
   the actual launcher. See _find_representative_exe.

Per the project's "explicit unknown, never silently guess" principle
(ARCHITECTURE.md 4) applied to a visual asset: any failure at every tier
(no usable signal, missing files, unreadable icon resource) returns None
rather than raising or fabricating a result. The caller is expected to
render an explicit generic-icon fallback control, not leave a blank slot.

Extracted/resolved icons are cached to disk under
%APPDATA%\\Verdict\\icon_cache\\, keyed by a hash of both inputs
(install_path + display_icon), since extraction/lookup is a per-file disk
read that adds up across 200+ apps on every scan.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

# Depth-bounded recursive search limit for tier 3 (install_path as a
# folder). Chosen to exactly cover the real-world case found during
# manual QA: Epic Games Launcher's real binary sits at
# "Epic Games/Launcher/Portal/Binaries/Win64/EpicGamesLauncher.exe" —
# 4 levels below the registry's InstallLocation ("Epic Games/"). An
# unbounded search risks pathological slowness on install trees with
# thousands of files (confirmed real: Epic's tree alone has 26 .exe
# files spread across many subfolders).
_MAX_SEARCH_DEPTH = 4

# Filename substrings that reliably indicate a helper/installer/updater
# binary rather than the application itself — confirmed present
# repeatedly in a real multi-component install tree (Epic Games) gathered
# during manual QA. Checked case-insensitively against the exe's stem.
_NOISE_FILENAME_MARKERS = (
    "unins",
    "setup",
    "installer",
    "crashreport",
    "helper",
    "prereq",
    "redist",
    "updater",
)

# Hard cap on total filesystem entries visited by the tier-3 recursive
# search, independent of _MAX_SEARCH_DEPTH — a depth cap alone doesn't
# bound total work when a single directory level is enormous (e.g. every
# subfolder of "C:\Program Files (x86)\" sitting at depth 1). Confirmed
# real and necessary via manual QA: a machine had 'Minecraft Launcher'
# registered with InstallLocation = "C:\Program Files (x86)\" itself
# (not an app-specific subfolder — some installers genuinely write a
# shared/system-root path here), which made the old depth-only-bounded
# search walk a large fraction of Program Files, taking the better part
# of a second for that single app and returning a wrong result (an
# unrelated app's installer, picked up along the way) — multiplied
# across a 200+ app scan this class of entry is a real hang risk, not
# just a slow one.
_MAX_ENTRIES_VISITED = 500

# Folder paths that are shared/system roots rather than a specific app's
# install location — searching inside these for "the app's .exe" is
# fundamentally the wrong operation (there is no single representative
# binary in "C:\Program Files (x86)\" itself) regardless of how well
# depth/entry limits contain the resulting search cost. Confirmed real:
# 'Minecraft Launcher' on a real dev machine had exactly
# "C:\Program Files (x86)\" as its registered InstallLocation.
_SHARED_ROOT_FOLDERS = (
    r"c:\program files",
    r"c:\program files (x86)",
    r"c:\programdata",
    r"c:\windows",
    r"c:\users",
)

# Short, explicit timeout for the Steam/SteamGridDB network tier — this
# runs inside the per-app scan loop, and 200+ apps each waiting on a
# slow/hung network call would reintroduce the kind of scan-time bloat
# already fixed once this project for the winget description tier.
_STEAM_ICON_DOWNLOAD_TIMEOUT_SECONDS = 5


def _icon_cache_dir() -> Path:
    """Mirrors report_view.py's _default_config_path() pattern: APPDATA on
    Windows, falling back to the current directory in non-Windows dev/test
    environments."""
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "icon_cache"


def _cache_path_for(install_path: str | None, display_icon: str | None) -> Path:
    """Cache key covers both inputs so a change in either (e.g. a user
    reinstalling an app to a new location, or a DisplayIcon value
    changing across an update) invalidates the cached entry rather than
    silently serving a stale icon forever."""
    combined = f"{(install_path or '').strip().lower()}|{(display_icon or '').strip().lower()}"
    digest = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return _icon_cache_dir() / f"{digest}.png"


def _extract_icon_to_png(exe_path: str, dest: Path) -> bool:
    """Pulls the large icon from exe_path via ExtractIconEx, renders it to
    a PNG at dest. Returns False (never raises) on any failure — corrupt or
    missing icon resources on odd .exe files are a known real-world case,
    not a bug in this function."""
    import win32api
    import win32con
    import win32gui
    import win32ui
    from PIL import Image

    large_handles, small_handles = win32gui.ExtractIconEx(exe_path, 0)
    for handle in small_handles:
        win32gui.DestroyIcon(handle)
    if not large_handles:
        return False

    icon_handle = large_handles[0]
    for handle in large_handles[1:]:
        win32gui.DestroyIcon(handle)

    try:
        icon_size = win32api.GetSystemMetrics(win32con.SM_CXICON)

        hdc = win32ui.CreateDCFromHandle(win32gui.GetDC(0))
        memdc = hdc.CreateCompatibleDC()
        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(hdc, icon_size, icon_size)
        memdc.SelectObject(bitmap)
        memdc.DrawIcon((0, 0), icon_handle)

        bitmap_info = bitmap.GetInfo()
        bitmap_bits = bitmap.GetBitmapBits(True)
        image = Image.frombuffer(
            "RGBA",
            (bitmap_info["bmWidth"], bitmap_info["bmHeight"]),
            bitmap_bits,
            "raw",
            "BGRA",
            0,
            1,
        )

        dest.parent.mkdir(parents=True, exist_ok=True)
        image.save(dest, format="PNG")
        return True
    finally:
        win32gui.DestroyIcon(icon_handle)


def _copy_ico_to_png(ico_path: Path, dest: Path) -> bool:
    """Renders a standalone .ico file to PNG. No win32 extraction needed
    here — a .ico is already a rendered icon file, not a resource
    embedded in a PE, so Pillow can load it directly. Returns False
    (never raises) on any failure, same contract as _extract_icon_to_png."""
    from PIL import Image

    try:
        with Image.open(ico_path) as image:
            dest.parent.mkdir(parents=True, exist_ok=True)
            image.convert("RGBA").save(dest, format="PNG")
        return True
    except Exception:
        return False


def _parse_display_icon(display_icon: str) -> tuple[Path, int]:
    """DisplayIcon is either a bare path ('C:\\...\\app.ico') or a path
    with a trailing resource-index suffix ('C:\\...\\app.exe,0') — the
    index selects which icon resource inside a .exe/.dll to use. Every
    real comma-suffixed value observed on this project's dev machine
    (79 samples across a real registry) used index 0, so this parses the
    index for correctness/documentation but callers only act on the path;
    a non-zero index is treated as a future enhancement, not guessed at.
    """
    stripped = display_icon.strip().strip('"')
    if "," in stripped:
        path_part, _, index_part = stripped.rpartition(",")
        try:
            return Path(path_part), int(index_part.strip())
        except ValueError:
            return Path(stripped), 0
    return Path(stripped), 0


def _resolve_from_display_icon(display_icon: str, dest: Path) -> bool:
    path, _index = _parse_display_icon(display_icon)
    if not path.is_file():
        return False

    if path.suffix.lower() == ".ico":
        return _copy_ico_to_png(path, dest)
    if path.suffix.lower() in (".exe", ".dll"):
        try:
            return _extract_icon_to_png(str(path), dest)
        except Exception:
            return False
    return False


def _normalize_for_name_match(text: str) -> str:
    """Lowercases and strips everything but letters/digits, so 'Java(TM)
    SE Development Kit' and 'javaw' can be compared on their meaningful
    content rather than punctuation/casing. Deliberately crude (no
    tokenization/stemming) — this only needs to catch the common real
    case of an exe stem sharing a recognizable word with the app name,
    not perform real fuzzy matching."""
    return "".join(ch for ch in text.lower() if ch.isalnum())


_MIN_NAME_MATCH_PREFIX = 4
"""Minimum shared-prefix length for _name_matches to count a filename as
matching the app name — see that function's docstring for why a full
substring-containment check (an earlier draft of this function) was
wrong: 'javaw' is genuinely not a substring of the normalized 'Java(TM)
SE Development Kit...' (which reads 'java' + 'tm...', not 'java' + 'w'),
so a strict containment check missed the real match entirely, even
though 'javaw' and 'java' obviously share the same recognizable word.
Comparing only a short shared prefix instead — 4 characters, short
enough to still match 'java' vs 'javaw' or 'java' vs 'javac', long
enough that unrelated short words don't accidentally collide — fixes
this without building real tokenization/stemming for what only needs to
catch this one common real-world shape."""


def _rank_exe_candidates(candidates: list[Path], app_name: str | None) -> list[Path]:
    """Orders candidates best-guess-first for get_icon_path to try in
    turn (see that function's tier-3 loop) — NOT a single winner-take-all
    pick. Confirmed via manual QA this distinction matters: a JDK
    install's bin/ folder contains ~30 similarly-sized real (non-noise)
    .exe files, and the single best-guess pick (by size) had no icon
    resource at all (jaccessinspector.exe) even though a clearly-better
    candidate sitting right next to it (javaw.exe) did — trying only one
    candidate and giving up loses a real, resolvable icon in that case.

    Ranking, highest priority first:
    1. Filename stem shares a meaningful prefix with app_name (see
       _MIN_NAME_MATCH_PREFIX) — the strongest real signal available,
       confirmed (after fixing an initial too-strict substring-only
       design caught by this module's own test suite) to correctly
       single out javaw.exe from ~30 sibling tools in the JDK case. Only
       applied when app_name is given.
    2. Non-noise filename (doesn't match _NOISE_FILENAME_MARKERS),
       larger file size — the pre-existing heuristic, kept as the
       fallback ranking for when no name match exists (e.g. Epic Games
       Launcher, where 'EpicGamesLauncher.exe' does share a prefix with
       'Epic Games Launcher' and would actually rank via tier 1 too, but
       the app name isn't always given).
    3. Noise-matching filenames last, still present as a final resort —
       consistent with this module's "always return something rather
       than nothing, a less-fitting icon beats no icon" stance.
    """

    def _is_noise(p: Path) -> bool:
        return any(marker in p.stem.lower() for marker in _NOISE_FILENAME_MARKERS)

    normalized_app_name = _normalize_for_name_match(app_name) if app_name else ""

    def _name_matches(p: Path) -> bool:
        if not normalized_app_name:
            return False
        normalized_stem = _normalize_for_name_match(p.stem)
        prefix_len = min(_MIN_NAME_MATCH_PREFIX, len(normalized_stem))
        if prefix_len < _MIN_NAME_MATCH_PREFIX:
            # A stem shorter than the minimum prefix (e.g. "jar", "jps")
            # is too short to compare reliably this way — real accidental
            # collisions are common at 2-3 characters (confirmed real:
            # the JDK's own bin/ folder has many such short tool names
            # that are NOT the main binary) — treated as no match rather
            # than a weak/noisy one.
            return False
        return normalized_stem[:prefix_len] in normalized_app_name

    def _sort_key(p: Path) -> tuple[bool, bool, int]:
        # Python sorts tuples lexicographically; True > False, so listing
        # "good" booleans first and negating where "bigger is better"
        # gives a single sort call producing the exact priority order
        # described above, highest priority first via reverse=True.
        return (_name_matches(p), not _is_noise(p), p.stat().st_size)

    return sorted(candidates, key=_sort_key, reverse=True)


def _find_representative_exes(install_dir: Path, app_name: str | None) -> list[Path]:
    """install_path from the registry (InstallLocation) is a folder, not
    a specific .exe — there is no registry field naming "the" executable
    when DisplayIcon is unset (common for MSI-installed apps, confirmed
    via manual QA on Epic Games Launcher). Searches up to
    _MAX_SEARCH_DEPTH levels deep (not just the top level — confirmed via
    manual QA that InstallLocation is frequently a parent folder with the
    real binary several directories down), then returns ALL candidates
    ranked best-guess-first (see _rank_exe_candidates) — get_icon_path's
    caller tries each in turn until one actually yields a real icon,
    since the single best-ranked guess sometimes turns out to have no
    icon resource at all (confirmed real: the JDK case above).

    Not perfect — a wrong first pick just costs one extra (cheap, local)
    extraction attempt, never a crash or a fabricated result, consistent
    with this module's "never raise, never fabricate" contract.
    """
    if _is_shared_root_folder(install_dir):
        return []

    candidates: list[Path] = []
    try:
        _collect_exes(install_dir, depth=0, out=candidates, budget=[_MAX_ENTRIES_VISITED])
    except OSError:
        return []
    if not candidates:
        return []

    return _rank_exe_candidates(candidates, app_name)


def _is_shared_root_folder(directory: Path) -> bool:
    """True for a handful of well-known shared/system-root folders where
    searching for 'the app's representative .exe' is the wrong operation
    entirely, not just an expensive one — see _SHARED_ROOT_FOLDERS. Drive
    letter is normalized away (checks the path *shape*, e.g.
    '\\Program Files (x86)' / '\\Program Files (x86)\\'), so this also
    catches the same well-known folder names on drives other than C:."""
    normalized = str(directory).lower().rstrip("\\/")
    # Strip a leading drive letter ("D:") so "D:\Program Files" matches
    # the same _SHARED_ROOT_FOLDERS entries as "C:\Program Files".
    if len(normalized) >= 2 and normalized[1] == ":":
        normalized = "c:" + normalized[2:]
    return normalized in _SHARED_ROOT_FOLDERS


def _collect_exes(directory: Path, depth: int, out: list[Path], budget: list[int]) -> None:
    """budget is a single-item list used as a mutable counter (Python has
    no nonlocal-by-reference for a plain int across recursive calls) —
    decremented once per filesystem entry visited, search stops
    immediately once it hits zero. This is a hard cap independent of
    _MAX_SEARCH_DEPTH: depth alone doesn't bound total work when a single
    directory level contains very many entries (confirmed real risk, see
    _MAX_ENTRIES_VISITED's comment)."""
    if depth > _MAX_SEARCH_DEPTH or budget[0] <= 0:
        return
    try:
        entries = list(directory.iterdir())
    except OSError:
        return
    for entry in entries:
        if budget[0] <= 0:
            return
        budget[0] -= 1
        try:
            if entry.is_file() and entry.suffix.lower() == ".exe":
                out.append(entry)
            elif entry.is_dir():
                _collect_exes(entry, depth + 1, out, budget)
        except OSError:
            continue


_MAX_TIER3_CANDIDATES_TRIED = 5
"""Tier 3 tries ranked candidates in order until one actually extracts a
real icon (see _find_representative_exes) rather than committing to a
single best guess — confirmed necessary via manual QA (the JDK case:
the top-ranked candidate had no icon resource, the second-best did).
Capped rather than unbounded: each attempt is a real (if fast) icon
extraction, and after a handful of misses the remaining candidates are
increasingly unlikely to be the right one — this is a cost/thoroughness
balance, not a correctness requirement."""


def _is_steam_install(install_path: str) -> bool:
    return "steamapps" in install_path.lower()


def _download_image_to_png(url: str, dest: Path) -> bool:
    """Downloads url and saves it as a PNG at dest. Returns False (never
    raises) on any failure — a network hiccup here must fall through to
    the existing local tiers, not crash the scan."""
    import urllib.error
    import urllib.request

    from PIL import Image

    # steamgriddb.com's CDN sits behind the same Cloudflare setup as the
    # API itself, which returns 403 for requests with no User-Agent at
    # all — confirmed via a real live call during manual QA (2026-08-08).
    request = urllib.request.Request(url, headers={"User-Agent": "Verdict/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=_STEAM_ICON_DOWNLOAD_TIMEOUT_SECONDS) as response:
            raw = response.read()
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
        return False

    try:
        import io

        with Image.open(io.BytesIO(raw)) as image:
            dest.parent.mkdir(parents=True, exist_ok=True)
            image.convert("RGBA").save(dest, format="PNG")
        return True
    except Exception:
        return False


def _resolve_from_steamgriddb(install_path: str, dest: Path) -> bool:
    """Tier 0a: only attempted for install paths under a steamapps folder.
    Resolves a Steam AppID locally (no network), then fetches a curated
    icon URL from SteamGridDB. Fails closed to False at every step."""
    from verdict.enrichment.steam_local import find_steam_app_id
    from verdict.enrichment.steamgriddb import fetch_icon_url

    app_id = find_steam_app_id(install_path)
    if app_id is None:
        return False

    icon_url = fetch_icon_url(app_id)
    if not icon_url:
        return False

    return _download_image_to_png(icon_url, dest)


def _resolve_from_steamgriddb_by_name(app_name: str, dest: Path) -> bool:
    """Tier 0b (added 2026-08-08 audit): for "Games"-category apps NOT
    under a steamapps folder (GOG/Epic/standalone installs) —
    verdict.enrichment.steam_local has no local manifest to resolve an
    AppID from for these, so this falls back to SteamGridDB's own name
    search instead. Only ever accepts an EXACT normalized name match
    (see steamgriddb.py's fetch_icon_url_by_name docstring) — a
    near-miss is treated as no result, never a guessed icon presented
    with confidence. Fails closed to False at every step, same as the
    AppID-based tier."""
    from verdict.enrichment.steamgriddb import fetch_icon_url_by_name

    icon_url = fetch_icon_url_by_name(app_name)
    if not icon_url:
        return False

    return _download_image_to_png(icon_url, dest)


def get_icon_path(
    install_path: str | None,
    display_icon: str | None = None,
    app_name: str | None = None,
    *,
    is_game: bool = False,
) -> str | None:
    """Returns a local filesystem path to a PNG of the app's own icon, or
    None if no icon could be resolved through any of the tiers
    (see module docstring) — callers render an explicit generic fallback
    in that case, never a blank slot.

    app_name (optional) improves tier 3's candidate ranking when a
    folder contains several similarly-plausible .exe files — see
    _rank_exe_candidates. Omitting it still works, just with a weaker
    ranking signal (file size + noise-pattern filtering only).

    is_game (added 2026-08-08 audit, optional) enables tier 0b — a
    SteamGridDB name-based lookup for non-Steam-path games (GOG/Epic/
    standalone installs) — see _resolve_from_steamgriddb_by_name.
    Callers only set this when they already know the app's category is
    "Games" (this module has no categorizer dependency of its own);
    omitting it just means tier 0b is never attempted.

    Cache-first: a previously resolved icon is returned immediately
    without touching the filesystem/registry data again.
    """
    if not install_path and not display_icon:
        return None

    cache_path = _cache_path_for(install_path, display_icon)
    if cache_path.is_file():
        return str(cache_path)

    # Tier 0a: Steam/SteamGridDB — only for steamapps-rooted installs.
    is_steam_path = bool(install_path and _is_steam_install(install_path))
    if is_steam_path:
        try:
            if _resolve_from_steamgriddb(install_path, cache_path):  # type: ignore[arg-type]
                return str(cache_path)
        except Exception:
            pass

    # Tier 0b: SteamGridDB by name — only for "Games"-category apps NOT
    # under a steamapps folder (tier 0a already covers Steam installs
    # more reliably, via an unambiguous local AppID — no need to also
    # try a fuzzy name search for those).
    if is_game and not is_steam_path and app_name:
        try:
            if _resolve_from_steamgriddb_by_name(app_name, cache_path):
                return str(cache_path)
        except Exception:
            pass

    # Tier 1: DisplayIcon.
    if display_icon:
        try:
            if _resolve_from_display_icon(display_icon, cache_path):
                return str(cache_path)
        except Exception:
            pass

    if not install_path:
        return None

    # Tier 2: install_path as a direct .exe file.
    direct_path = Path(install_path)
    if direct_path.is_file() and direct_path.suffix.lower() == ".exe":
        try:
            if _extract_icon_to_png(str(direct_path), cache_path):
                return str(cache_path)
        except Exception:
            pass
        return None

    # Tier 3: install_path as a folder — bounded recursive search, try
    # ranked candidates in order until one actually yields a real icon.
    if not direct_path.is_dir():
        return None

    candidates = _find_representative_exes(direct_path, app_name)
    for candidate in candidates[:_MAX_TIER3_CANDIDATES_TRIED]:
        try:
            if _extract_icon_to_png(str(candidate), cache_path):
                return str(cache_path)
        except Exception:
            continue

    return None


# Built with assistance from Claude Code by Anthropic.
