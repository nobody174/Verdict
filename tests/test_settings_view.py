#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for the Settings panel (verdict/ui/settings_view.py).

Uses a lightweight fake in place of a real ft.Page — ft.Page requires a
live session object to construct (verified: ft.Page() alone raises
TypeError), so these tests follow the same "no real window/session"
headless-unit-testing spirit as test_report_view.py, just with a stub
standing in for the handful of Page attributes SettingsView actually
touches (overlay, update()) rather than Flet Controls being plain Python
objects on their own as report_view's tests rely on.

Per CLAUDE.md's hard Security rule, these tests also lock in that Save
persists exactly the pending in-memory folder list — no filesystem
walking, no folders added beyond what the test explicitly adds.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import flet as ft

from verdict.project_scanner.config import ProjectScannerConfig
from verdict.settings.app_settings import AppSettings
from verdict.ui.settings_view import SettingsView


class _FakePage:
    def __init__(self) -> None:
        self.overlay: list[ft.Control] = []
        # page.services is a plain list[Service] in real Flet
        # (flet/controls/base_page.py's `services` property) — an
        # earlier version of this fixture stubbed a fake object with a
        # .register_service() method instead, which meant this test
        # suite could not have caught the real mismatch (confirmed via
        # a second real manual-QA failure: "'list' object has no
        # attribute 'register_service'"). Using a real plain list here
        # is what makes this fixture actually verify the real
        # page.services.append(...) call settings_view.py now makes.
        self.services: list[ft.Control] = []
        self.update_calls = 0

    def update(self) -> None:
        self.update_calls += 1


def _make_view(
    page,
    config: ProjectScannerConfig,
    *,
    app_settings: AppSettings | None = None,
    on_save=lambda c: None,
    on_app_settings_save=lambda s: None,
) -> SettingsView:
    """Shared constructor helper so every test doesn't need to spell out
    the app_settings/on_app_settings_save params it doesn't care about —
    same "irrelevant-args helper" pattern as this file's other tests
    focus on one thing at a time."""
    return SettingsView(
        page,
        config,
        app_settings if app_settings is not None else AppSettings(),
        on_save=on_save,
        on_app_settings_save=on_app_settings_save,
    )


def _flatten_text(control: ft.Control) -> str:
    chunks: list[str] = []
    if isinstance(control, ft.Text) and control.value:
        chunks.append(control.value)
    for attr_name in ("controls", "content"):
        value = getattr(control, attr_name, None)
        if value is None:
            continue
        children = value if isinstance(value, list) else [value]
        for child in children:
            if isinstance(child, ft.Control):
                chunks.append(_flatten_text(child))
    return " ".join(chunks)


def test_empty_config_shows_no_folders_configured_message() -> None:
    view = _make_view(_FakePage(), ProjectScannerConfig(folders=()))
    text = _flatten_text(view.control)
    assert "no folders configured" in text.lower()


def test_existing_folders_are_listed() -> None:
    config = ProjectScannerConfig(folders=(Path("C:/projects/one"), Path("C:/projects/two")))
    view = _make_view(_FakePage(), config)
    text = _flatten_text(view.control)
    assert "C:\\projects\\one" in text or "C:/projects/one" in text
    assert "C:\\projects\\two" in text or "C:/projects/two" in text


def test_add_folder_via_text_field_appends_to_pending_list() -> None:
    view = _make_view(_FakePage(), ProjectScannerConfig(folders=()))
    view._path_field.value = "C:/projects/new-one"
    view._on_add_clicked(None)
    assert "C:/projects/new-one" in view._pending_folders


def test_add_blank_text_field_is_a_no_op() -> None:
    view = _make_view(_FakePage(), ProjectScannerConfig(folders=()))
    view._path_field.value = "   "
    view._on_add_clicked(None)
    assert view._pending_folders == []


def test_add_duplicate_folder_is_not_duplicated() -> None:
    config = ProjectScannerConfig(folders=(Path("C:/projects/one"),))
    view = _make_view(_FakePage(), config)
    view._add_folder("C:/projects/one")
    assert view._pending_folders.count("C:/projects/one") == 1


def test_remove_folder_removes_from_pending_list() -> None:
    config = ProjectScannerConfig(folders=(Path("C:/projects/one"), Path("C:/projects/two")))
    view = _make_view(_FakePage(), config)
    view._on_remove_clicked(0)
    assert view._pending_folders == [str(Path("C:/projects/two"))]


def test_save_persists_pending_list_and_calls_on_save(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    config = ProjectScannerConfig(folders=())
    saved: list[ProjectScannerConfig] = []

    view = _make_view(_FakePage(), config, on_save=saved.append)
    view._add_folder("C:/projects/new-one")
    view._on_save_clicked(None)

    assert len(saved) == 1
    assert saved[0].folders == (Path("C:/projects/new-one"),)

    persisted_path = tmp_path / "Verdict" / "project_scanner_config.json"
    reloaded = ProjectScannerConfig.from_json_file(persisted_path)
    assert reloaded.folders == (Path("C:/projects/new-one"),)


def test_save_never_adds_folders_beyond_what_was_explicitly_added(tmp_path, monkeypatch) -> None:
    """Locks in the Security-mandated constraint (CLAUDE.md hard rule):
    Settings only ever persists folders the user explicitly added/kept —
    never anything discovered by walking the filesystem."""
    monkeypatch.setenv("APPDATA", str(tmp_path))
    config = ProjectScannerConfig(folders=())
    saved: list[ProjectScannerConfig] = []

    with patch("os.walk") as mock_walk, patch("pathlib.Path.iterdir") as mock_iterdir:
        view = _make_view(_FakePage(), config, on_save=saved.append)
        view._add_folder(str(tmp_path / "only-this-one"))
        view._on_save_clicked(None)

    mock_walk.assert_not_called()
    mock_iterdir.assert_not_called()
    assert saved[0].folders == (Path(str(tmp_path / "only-this-one")),)


def test_theme_section_shows_current_value() -> None:
    view = _make_view(_FakePage(), ProjectScannerConfig(folders=()), app_settings=AppSettings(theme="light"))
    assert view._theme_dropdown.value == "light"


def test_silent_scan_section_shows_current_value() -> None:
    view = _make_view(
        _FakePage(), ProjectScannerConfig(folders=()), app_settings=AppSettings(silent_scan=True)
    )
    assert view._silent_scan_switch.value is True


def test_description_length_section_shows_current_value() -> None:
    view = _make_view(
        _FakePage(),
        ProjectScannerConfig(folders=()),
        app_settings=AppSettings(description_length="full"),
    )
    assert view._description_length_dropdown.value == "full"


def test_save_persists_app_settings_and_calls_on_app_settings_save(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    saved_app_settings: list[AppSettings] = []

    view = _make_view(
        _FakePage(),
        ProjectScannerConfig(folders=()),
        on_app_settings_save=saved_app_settings.append,
    )
    view._theme_dropdown.value = "light"
    view._on_theme_changed(None)
    view._silent_scan_switch.value = True
    view._on_silent_scan_changed(None)
    view._description_length_dropdown.value = "full"
    view._on_description_length_changed(None)
    view._on_save_clicked(None)

    assert len(saved_app_settings) == 1
    assert saved_app_settings[0] == AppSettings(theme="light", silent_scan=True, description_length="full")

    persisted_path = tmp_path / "Verdict" / "app_settings.json"
    reloaded = AppSettings.from_json_file(persisted_path)
    assert reloaded == AppSettings(theme="light", silent_scan=True, description_length="full")


def test_file_picker_is_registered_as_a_service_not_added_to_overlay() -> None:
    """Regression test for two real, sequential bugs found via manual
    QA of the packaged build (2026-08-08): ft.FilePicker is a Service
    in this Flet version, not a regular Control —
    page.overlay.append(...) (the original code) silently fails to
    register it ("Unknown control: FilePicker"). A first fix guessed
    page.services exposed a .register_service() method — wrong, and
    the user hit a second real crash ("'list' object has no attribute
    'register_service'") because of it. The verified-correct call
    (confirmed by reading flet/controls/base_page.py directly) is a
    plain list append: page.services is a @property returning
    list[Service], same shape as page.overlay."""
    page = _FakePage()
    view = _make_view(page, ProjectScannerConfig(folders=()))

    assert view._folder_picker in page.services
    assert view._folder_picker not in page.overlay


def test_browse_clicked_awaits_get_directory_path_and_adds_the_result() -> None:
    """Regression test for the second half of the same real bug:
    get_directory_path() is a genuinely async method in this Flet
    version — a synchronous call (the original code) would not return
    the picked path at all. Confirms _on_browse_clicked is itself
    async and correctly awaits the picker."""
    view = _make_view(_FakePage(), ProjectScannerConfig(folders=()))
    view._folder_picker.get_directory_path = AsyncMock(return_value="C:/picked/folder")

    asyncio.run(view._on_browse_clicked(None))

    assert "C:/picked/folder" in view._pending_folders


def test_browse_clicked_handles_a_cancelled_dialog() -> None:
    """A cancelled dialog returns None — must not add a bogus entry."""
    view = _make_view(_FakePage(), ProjectScannerConfig(folders=()))
    view._folder_picker.get_directory_path = AsyncMock(return_value=None)

    asyncio.run(view._on_browse_clicked(None))

    assert view._pending_folders == []


# Built with assistance from Claude Code by Anthropic.
