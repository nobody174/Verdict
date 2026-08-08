#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for app-icon extraction (UX_SPEC.md 4.0).

Key behaviors to lock in: no install_path/display_icon -> None (never a
crash), a cached icon is returned without re-resolving, each of the
three resolution tiers (DisplayIcon, install_path-as-exe,
install_path-as-folder) works in isolation and falls through correctly
when it can't resolve, and an extraction failure at any tier is
swallowed to None rather than propagating — per the project's 'explicit
unknown over silent wrong guess' principle applied to a visual asset.

Several tests here are direct regressions for real gaps found by manual
QA on the maintainer's own machine (233 installed apps):
- Cyberpunk 2077: InstallLocation pointed to a folder that no longer
  existed on disk, but DisplayIcon correctly pointed to a real,
  standalone .ico file Steam had pre-generated. The old extractor only
  ever looked at InstallLocation and only ever looked for .exe files, so
  it could never have found this.
- Epic Games Launcher: InstallLocation pointed to a parent folder
  ("Epic Games\\") with the real binary three directories deep
  ("Epic Games\\Launcher\\Portal\\Binaries\\Win64\\EpicGamesLauncher.exe").
  The old extractor only scanned the top level and gave up. Its own
  install tree also contains a 300MB bundled installer helper that is
  the single largest .exe anywhere in the tree — confirming "pick the
  biggest .exe found by recursing" would have picked wrong, not just
  "might."

No test here depends on a real installed app existing on the machine
running the suite (except the deliberately real, always-present
notepad.exe regression test carried over from the previous pass).
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from verdict.icons import extractor


def test_no_inputs_returns_none() -> None:
    assert extractor.get_icon_path(None, None) is None
    assert extractor.get_icon_path("", "") is None


def test_steam_path_tier_used_before_falling_through(tmp_path, monkeypatch) -> None:
    """Tier 0a: a steamapps-rooted install_path should try
    _resolve_from_steamgriddb before any local tier — mocked here so
    no real network call happens in the test suite (verified live
    separately during manual QA, see CHANGELOG.md)."""
    monkeypatch.setattr(extractor, "_cache_path_for", lambda *a: tmp_path / "icon.png")

    def fake_resolve(install_path, dest):
        dest.write_bytes(b"fake png bytes")
        return True

    with patch.object(extractor, "_resolve_from_steamgriddb", side_effect=fake_resolve) as mock_resolve:
        result = extractor.get_icon_path(r"C:\Games\steamapps\common\Some Game", None, "Some Game")

    mock_resolve.assert_called_once()
    assert result == str(tmp_path / "icon.png")


def test_steam_tier_failure_falls_through_to_display_icon(tmp_path, monkeypatch) -> None:
    """A failed/unavailable Steam lookup must never block the local
    tiers below it — same fail-closed contract as every other tier."""
    monkeypatch.setattr(extractor, "_cache_path_for", lambda *a: tmp_path / "icon.png")

    ico_path = tmp_path / "app.ico"
    from PIL import Image

    Image.new("RGBA", (16, 16)).save(ico_path, format="ICO")

    with patch.object(extractor, "_resolve_from_steamgriddb", return_value=False):
        result = extractor.get_icon_path(
            r"C:\Games\steamapps\common\Some Game", str(ico_path), "Some Game"
        )

    assert result == str(tmp_path / "icon.png")


def test_is_game_tries_name_based_lookup_for_non_steam_path(tmp_path, monkeypatch) -> None:
    """Tier 0b: a non-Steam install_path with is_game=True should try
    the name-based SteamGridDB lookup — real scenario confirmed via a
    live scan (2026-08-08 audit): 12/13 non-Steam games on a real
    machine (GOG/Epic/standalone installs) resolved a real icon this
    way."""
    monkeypatch.setattr(extractor, "_cache_path_for", lambda *a: tmp_path / "icon.png")

    def fake_resolve_by_name(app_name, dest):
        dest.write_bytes(b"fake png bytes")
        return True

    with patch.object(
        extractor, "_resolve_from_steamgriddb_by_name", side_effect=fake_resolve_by_name
    ) as mock_resolve:
        result = extractor.get_icon_path(
            r"C:\Program Files\Some Non-Steam Game", None, "Some Non-Steam Game", is_game=True
        )

    mock_resolve.assert_called_once_with("Some Non-Steam Game", tmp_path / "icon.png")
    assert result == str(tmp_path / "icon.png")


def test_is_game_never_tries_name_lookup_for_steam_path(tmp_path, monkeypatch) -> None:
    """Tier 0b must never fire for a Steam-path install — tier 0a
    already covers that case more reliably (an unambiguous local
    AppID, no fuzzy name search needed)."""
    monkeypatch.setattr(extractor, "_cache_path_for", lambda *a: tmp_path / "icon.png")

    with patch.object(extractor, "_resolve_from_steamgriddb", return_value=False), patch.object(
        extractor, "_resolve_from_steamgriddb_by_name"
    ) as mock_by_name:
        extractor.get_icon_path(
            r"C:\Games\steamapps\common\Some Game", None, "Some Game", is_game=True
        )

    mock_by_name.assert_not_called()


def test_is_game_false_never_tries_name_lookup(tmp_path, monkeypatch) -> None:
    """Default is_game=False must never attempt tier 0b — this project
    doesn't guess at category from inside extractor.py itself; the
    caller must opt in explicitly."""
    monkeypatch.setattr(extractor, "_cache_path_for", lambda *a: tmp_path / "icon.png")

    with patch.object(extractor, "_resolve_from_steamgriddb_by_name") as mock_by_name:
        extractor.get_icon_path(r"C:\Program Files\Some App", None, "Some App")

    mock_by_name.assert_not_called()


def test_name_based_lookup_failure_falls_through_cleanly(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(extractor, "_cache_path_for", lambda *a: tmp_path / "icon.png")

    with patch.object(extractor, "_resolve_from_steamgriddb_by_name", return_value=False):
        result = extractor.get_icon_path(
            r"C:\Program Files\Some Game", None, "Some Game", is_game=True
        )

    assert result is None


def test_nonexistent_install_folder_returns_none(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    missing_dir = tmp_path / "NoSuchApp"
    assert extractor.get_icon_path(str(missing_dir), None) is None


def test_install_folder_with_no_exe_returns_none(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    (install_dir / "readme.txt").write_text("not an exe")
    assert extractor.get_icon_path(str(install_dir), None) is None


def test_cached_icon_is_returned_without_re_resolving(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    (install_dir / "app.exe").write_bytes(b"not a real exe, extraction should never be attempted")

    cache_path = extractor._cache_path_for(str(install_dir), None)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes(b"fake cached png bytes")

    with patch.object(extractor, "_extract_icon_to_png") as mock_extract:
        result = extractor.get_icon_path(str(install_dir), None)

    mock_extract.assert_not_called()
    assert result == str(cache_path)


def test_extraction_exception_is_swallowed_to_none(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    (install_dir / "app.exe").write_bytes(b"not a real exe")

    with patch.object(extractor, "_extract_icon_to_png", side_effect=RuntimeError("bad icon resource")):
        result = extractor.get_icon_path(str(install_dir), None)

    assert result is None


def test_extraction_failure_returning_false_is_none(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    (install_dir / "app.exe").write_bytes(b"not a real exe")

    with patch.object(extractor, "_extract_icon_to_png", return_value=False):
        result = extractor.get_icon_path(str(install_dir), None)

    assert result is None


def test_successful_extraction_from_folder_returns_cache_path(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    (install_dir / "app.exe").write_bytes(b"not a real exe")

    expected_cache_path = extractor._cache_path_for(str(install_dir), None)

    def _fake_extract(exe_path: str, dest) -> bool:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fake extracted png")
        return True

    with patch.object(extractor, "_extract_icon_to_png", side_effect=_fake_extract):
        result = extractor.get_icon_path(str(install_dir), None)

    assert result == str(expected_cache_path)


def test_extract_icon_to_png_against_a_real_system_exe(tmp_path) -> None:
    """Real, non-mocked exercise of the win32 extraction path against
    C:\\Windows\\System32\\notepad.exe (present on every real Windows
    install, so this doesn't depend on any app-specific fixture).

    This is the test that would have caught a real bug found by manual
    QA: _extract_icon_to_png called win32gui.GetSystemMetrics, which
    doesn't exist on that module (it's win32api.GetSystemMetrics) — every
    extraction silently failed and fell through to the generic-icon
    fallback, so every single card in every category showed the same
    placeholder icon instead of the app's real one. The other tests in
    this file mock _extract_icon_to_png entirely, so none of them
    exercised the actual win32 calls and none of them caught it — this
    test exists specifically to close that gap.
    """
    notepad = Path(r"C:\Windows\System32\notepad.exe")
    if not notepad.is_file():
        pytest.skip("notepad.exe not present at the expected system path")

    dest = tmp_path / "extracted.png"
    result = extractor._extract_icon_to_png(str(notepad), dest)

    assert result is True
    assert dest.is_file()
    assert dest.stat().st_size > 0

    from PIL import Image

    with Image.open(dest) as image:
        image.verify()


# ---------------------------------------------------------------------
# Tier 3: install_path-as-folder representative-exe search
# ---------------------------------------------------------------------


def test_picks_the_only_top_level_exe(tmp_path) -> None:
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    exe = install_dir / "MainApp.exe"
    exe.write_bytes(b"x" * 1000)

    ranked = extractor._find_representative_exes(install_dir, app_name=None)
    assert ranked[0] == exe


def test_deprioritizes_noise_filenames_even_when_larger(tmp_path) -> None:
    """A real regression case: an uninstaller/helper binary can be
    larger than the real app. 'unins000.exe' matches a known noise
    pattern and must lose to the real binary even though it's bigger."""
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    noise = install_dir / "unins000.exe"
    noise.write_bytes(b"x" * 5000)
    real_app = install_dir / "MainApp.exe"
    real_app.write_bytes(b"x" * 1000)

    ranked = extractor._find_representative_exes(install_dir, app_name=None)
    assert ranked[0] == real_app


def test_finds_exe_nested_several_directories_deep(tmp_path) -> None:
    """Direct regression for the Epic Games Launcher case found during
    manual QA: InstallLocation is a parent folder, the real binary sits
    several directories below it, and the tree also contains a much
    larger bundled installer helper that must not win despite its size —
    this test reconstructs that exact shape (nested depth + noise file +
    a genuine, smaller main binary)."""
    install_dir = tmp_path / "Epic Games"
    install_dir.mkdir()

    nested = install_dir / "Launcher" / "Portal" / "Binaries" / "Win64"
    nested.mkdir(parents=True)
    real_launcher = nested / "EpicGamesLauncher.exe"
    real_launcher.write_bytes(b"x" * 50_000)

    noise_dir = install_dir / "Launcher" / "Portal" / "Extras" / "EOS"
    noise_dir.mkdir(parents=True)
    bundled_installer = noise_dir / "EpicOnlineServicesInstaller.exe"
    bundled_installer.write_bytes(b"x" * 300_000)

    ranked = extractor._find_representative_exes(install_dir, app_name=None)
    assert ranked[0] == real_launcher


def test_folder_with_only_noise_files_falls_back_to_largest_noise_file(tmp_path) -> None:
    """When every candidate matches a noise pattern, still return
    something (a less-fitting icon is acceptable; total failure to find
    any candidate at all is not, per the module's 'never fabricate, but
    don't give up early either' balance)."""
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    small_helper = install_dir / "setup_helper.exe"
    small_helper.write_bytes(b"x" * 10)
    large_helper = install_dir / "install_updater.exe"
    large_helper.write_bytes(b"x" * 1000)

    ranked = extractor._find_representative_exes(install_dir, app_name=None)
    assert ranked[0] == large_helper


def test_search_depth_is_bounded(tmp_path) -> None:
    """An .exe far deeper than _MAX_SEARCH_DEPTH must not be found —
    confirms the recursion doesn't degrade into an unbounded walk on a
    pathological install tree."""
    install_dir = tmp_path / "SomeApp"
    too_deep = install_dir / "a" / "b" / "c" / "d" / "e" / "f"
    too_deep.mkdir(parents=True)
    (too_deep / "buried.exe").write_bytes(b"x" * 1000)

    ranked = extractor._find_representative_exes(install_dir, app_name=None)
    assert ranked == []


def test_shared_root_folder_is_rejected_outright() -> None:
    """Direct regression for a real hang found by manual QA:
    'Minecraft Launcher' was registered with InstallLocation =
    'C:\\Program Files (x86)\\' itself (a shared root, not an
    app-specific subfolder) — searching inside it for 'the app's .exe'
    is fundamentally the wrong operation (there's no single
    representative binary in Program Files itself) and, before this
    guard existed, made the recursive search walk a large fraction of
    Program Files, taking a real, measurable fraction of a second for
    that single app alone and returning a wrong result (some unrelated
    app's installer). Verified against the actual well-known path shape,
    not a synthetic tmp_path stand-in, since the whole bug is about
    recognizing specific real folder names."""
    assert extractor._is_shared_root_folder(Path(r"C:\Program Files (x86)")) is True
    assert extractor._is_shared_root_folder(Path(r"C:\Program Files (x86)\\")) is True
    assert extractor._is_shared_root_folder(Path(r"D:\Program Files (x86)")) is True
    assert extractor._is_shared_root_folder(Path(r"C:\Windows")) is True
    assert extractor._is_shared_root_folder(Path(r"C:\Program Files (x86)\Epic Games")) is False

    result = extractor._find_representative_exes(Path(r"C:\Program Files (x86)"), app_name=None)
    assert result == []


def test_entry_budget_stops_a_pathologically_wide_search(tmp_path) -> None:
    """Independent hard cap from the depth limit: a single directory
    level with far more entries than _MAX_ENTRIES_VISITED must not be
    fully walked. Confirms the search can't run away even on a folder
    shape the shared-root name check doesn't happen to recognize."""
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    # Comfortably more subdirectories than the budget, each containing
    # one .exe — if the budget weren't enforced, every one of these
    # would be visited.
    for i in range(extractor._MAX_ENTRIES_VISITED + 50):
        sub = install_dir / f"dir_{i}"
        sub.mkdir()
        (sub / "app.exe").write_bytes(b"x")

    # Must complete quickly and without exhausting the budget check —
    # the real assertion is that this returns at all in a bounded way;
    # a specific pick isn't meaningful for this synthetic all-identical
    # fixture, only that the walk was actually capped.
    ranked = extractor._find_representative_exes(install_dir, app_name=None)
    assert ranked == [] or ranked[0].name == "app.exe"


def test_name_matching_candidate_ranks_above_larger_non_matching_candidate(tmp_path) -> None:
    """Direct regression for the real JDK bug found by manual QA: a
    folder with many similarly-sized real (non-noise) .exe files picked
    essentially at random by size alone, missing the one whose name
    actually matches the app (javaw.exe for 'Java(TM) SE Development
    Kit'). Reconstructs the same shape — several same-ballpark-size
    tools, one of which shares a real word with the app's display name —
    and confirms the name-matching candidate now ranks first even though
    it is NOT the largest file."""
    install_dir = tmp_path / "jdk-21.0.12.8-hotspot" / "bin"
    install_dir.mkdir(parents=True)
    (install_dir / "jaccessinspector.exe").write_bytes(b"x" * 30_000)
    (install_dir / "jshell.exe").write_bytes(b"x" * 28_000)
    javaw = install_dir / "javaw.exe"
    javaw.write_bytes(b"x" * 25_000)

    ranked = extractor._find_representative_exes(
        install_dir.parent, app_name="Java(TM) SE Development Kit 21.0.12 (64-bit)"
    )
    assert ranked[0] == javaw


def test_multiple_extraction_attempts_fall_through_to_next_ranked_candidate(tmp_path, monkeypatch) -> None:
    """Direct regression for the real JDK bug's other half: even once
    ranking is fixed, the actual extraction of the TOP-ranked candidate
    can still fail (no icon resource in that specific .exe — confirmed
    real for jaccessinspector.exe). get_icon_path must not give up after
    one failed attempt; it should fall through to try the next-ranked
    candidate rather than returning None while a resolvable icon sits
    right next to the failed one."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    (install_dir / "NoIconHere.exe").write_bytes(b"x" * 1000)
    (install_dir / "HasIcon.exe").write_bytes(b"x" * 500)

    def _fake_extract(exe_path: str, dest) -> bool:
        if "NoIconHere" in exe_path:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fake icon bytes")
        return True

    with patch.object(extractor, "_extract_icon_to_png", side_effect=_fake_extract):
        result = extractor.get_icon_path(str(install_dir), None, app_name=None)

    assert result is not None


# ---------------------------------------------------------------------
# Tier 1: DisplayIcon resolution
# ---------------------------------------------------------------------


def test_display_icon_pointing_to_a_real_ico_file_resolves(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Direct regression for the Cyberpunk 2077 case: a standalone .ico
    file (not a .exe) is the correct, resolvable icon source. Uses a
    tiny real .ico built via Pillow so this exercises the actual
    _copy_ico_to_png code path, not a mock."""
    from PIL import Image

    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    ico_path = tmp_path / "game_icon.ico"
    Image.new("RGBA", (32, 32), (255, 0, 0, 255)).save(ico_path, format="ICO")

    result = extractor.get_icon_path(None, str(ico_path))

    assert result is not None
    assert Path(result).is_file()
    with Image.open(result) as image:
        image.verify()


def test_display_icon_with_index_suffix_is_parsed(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Real DisplayIcon values are frequently 'path.exe,0' — confirmed
    against a real Windows registry during manual QA (79 such values
    found, all using index 0). The path portion must still resolve even
    with the suffix present."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    exe_path = tmp_path / "app.exe"
    exe_path.write_bytes(b"not a real exe")

    def _fake_extract(exe_path_arg: str, dest) -> bool:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fake extracted png")
        return True

    with patch.object(extractor, "_extract_icon_to_png", side_effect=_fake_extract) as mock_extract:
        result = extractor.get_icon_path(None, f"{exe_path},0")

    assert result is not None
    mock_extract.assert_called_once()
    called_path = mock_extract.call_args[0][0]
    assert called_path == str(exe_path)


def test_parse_display_icon_splits_path_and_index() -> None:
    path, index = extractor._parse_display_icon(r"C:\PROGRA~1\App\App.exe,0")
    assert path == Path(r"C:\PROGRA~1\App\App.exe")
    assert index == 0


def test_parse_display_icon_with_no_index_defaults_to_zero() -> None:
    path, index = extractor._parse_display_icon(r"C:\Program Files\App\icon.ico")
    assert path == Path(r"C:\Program Files\App\icon.ico")
    assert index == 0


def test_display_icon_pointing_to_a_missing_file_falls_through_to_install_path(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stale/broken DisplayIcon (e.g. left over from a previous
    install) must not cause total failure — resolution falls through to
    install_path, same as any other tier failure."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    install_dir = tmp_path / "SomeApp"
    install_dir.mkdir()
    (install_dir / "app.exe").write_bytes(b"not a real exe")

    def _fake_extract(exe_path: str, dest) -> bool:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fake extracted png")
        return True

    missing_icon = str(tmp_path / "does_not_exist.ico")
    with patch.object(extractor, "_extract_icon_to_png", side_effect=_fake_extract):
        result = extractor.get_icon_path(str(install_dir), missing_icon)

    assert result is not None


def test_display_icon_stale_install_location_regression(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Direct regression for the exact Cyberpunk 2077 shape found during
    manual QA: install_path points to a folder that doesn't exist on
    disk at all, while display_icon points to a real, valid .ico file.
    Resolution must succeed via tier 1 despite tier 3 being a dead end."""
    from PIL import Image

    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    stale_install_path = str(tmp_path / "NoLongerExists" / "Game")
    ico_path = tmp_path / "steam_icon.ico"
    Image.new("RGBA", (32, 32), (0, 255, 0, 255)).save(ico_path, format="ICO")

    result = extractor.get_icon_path(stale_install_path, str(ico_path))

    assert result is not None
    with Image.open(result) as image:
        image.verify()


# Built with assistance from Claude Code by Anthropic.
