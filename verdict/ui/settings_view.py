#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Settings panel — front page's "Settings" button, previously a "not yet
implemented" placeholder (home_view.py).

Built as an extensible shell: a page-level container holding one or more
section cards, styled to match the "This Computer" panel's card look
(theme.SURFACE/BORDER, per home_view.py). Only one section exists today —
Scan Folders, i.e. the Project Scanner's configured-folder list
(ARCHITECTURE.md 3.2) — but the shell has room for future sections without
restructuring.

Per CLAUDE.md's hard Security rule, the Project Scanner only ever reads
folders the user has explicitly configured — never auto-discovered. This
view's folder picker (ft.FilePicker in "get directory" mode) still honors
that: it is one explicit, user-driven folder selection per click, not a
"scan my whole drive" affordance. Manual path entry remains available too
for a user who already knows the exact path.
"""

from __future__ import annotations

import os
from pathlib import Path

import flet as ft

from verdict.project_scanner.config import ProjectScannerConfig
from verdict.settings.app_settings import AppSettings, DescriptionLength, Theme
from verdict.ui import theme


def _section_card(title: str, content: ft.Control) -> ft.Control:
    """Shared section-card shell so future Settings sections match this
    one's look without re-deriving the styling — same bg/border/radius
    pattern as home_view.py's "This Computer" panel."""
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(title, color=theme.TEXT_PRIMARY, size=18, weight=ft.FontWeight.BOLD),
                ft.Container(height=8),
                content,
            ],
        ),
        bgcolor=theme.SURFACE,
        border=ft.Border.all(1, theme.BORDER),
        border_radius=12,
        padding=20,
        width=676,
    )


class SettingsView:
    """Owns the pending (unsaved) folder list and the Flet controls that
    render/edit it. Mirrors ScanProgressView's class-based ownership of
    mutable UI state (progress_view.py) rather than scattering closures
    over page across free functions.
    """

    def __init__(
        self,
        page: ft.Page,
        config: ProjectScannerConfig,
        app_settings: AppSettings,
        *,
        on_save,
        on_app_settings_save,
    ) -> None:
        self._page = page
        self._on_save = on_save
        self._on_app_settings_save = on_app_settings_save
        self._pending_folders: list[str] = [str(folder) for folder in config.folders]
        self._pending_app_settings = app_settings

        self._folder_list_column = ft.Column(spacing=4)
        self._path_field = ft.TextField(
            hint_text=r"e.g. C:\Users\You\Projects\my-app",
            expand=True,
            border_color=theme.BORDER,
        )
        self._status_text = ft.Text("", color=theme.TEXT_SECONDARY, size=12)

        # ft.FilePicker is a Service, not a regular Control, in this
        # Flet version — page.overlay.append(...) (the pattern this
        # code originally used) silently fails to register it and
        # produces a real, user-visible "Unknown control: FilePicker"
        # error box, confirmed via direct manual QA of the packaged
        # build (2026-08-08) and root-caused by reading FilePicker's
        # own source (it subclasses Service) plus the real, breaking
        # API change documented in flet-dev/flet#6040.
        #
        # CORRECTION (found via a second real manual-QA failure,
        # "'list' object has no attribute 'register_service'"): the
        # first fix guessed page.services was a ServiceRegistry object
        # exposing .register_service() — wrong. Reading
        # flet/controls/base_page.py directly (not just Page's own
        # source) shows `services` is a @property returning a plain
        # `list[Service]` backed by the root View's own services list.
        # The correct, verified call is a simple list append, same
        # shape as page.overlay.append(...) — just the right list.
        self._folder_picker = ft.FilePicker()
        page.services.append(self._folder_picker)

        self.control = self._build()
        self._render_folder_list()

    def _build(self) -> ft.Control:
        add_row = ft.Row(
            controls=[
                self._path_field,
                ft.IconButton(
                    icon=ft.Icons.FOLDER_OPEN,
                    icon_color=theme.ACCENT,
                    tooltip="Browse for a folder",
                    on_click=self._on_browse_clicked,
                ),
                ft.IconButton(
                    icon=ft.Icons.ADD,
                    icon_color=theme.ACCENT,
                    tooltip="Add folder",
                    on_click=self._on_add_clicked,
                ),
            ],
        )

        folders_section = _section_card(
            "Scan Folders",
            ft.Column(
                controls=[
                    ft.Text(
                        "Verdict only scans folders you explicitly add here — it never "
                        "browses your drive on its own.",
                        color=theme.TEXT_SECONDARY,
                        size=12,
                    ),
                    ft.Container(height=8),
                    self._folder_list_column,
                    ft.Container(height=8),
                    add_row,
                ],
            ),
        )

        self._theme_dropdown = ft.Dropdown(
            value=self._pending_app_settings.theme,
            options=[
                ft.dropdown.Option("dark", "Dark"),
                ft.dropdown.Option("light", "Light"),
                ft.dropdown.Option("auto", "Match system"),
            ],
            width=280,
            border_color=theme.BORDER,
            on_select=self._on_theme_changed,
        )
        theme_section = _section_card(
            "Theme",
            ft.Column(
                controls=[
                    ft.Text(
                        "Match system follows Windows' own Light/Dark preference "
                        "(Settings > Personalization > Colors) at the moment you save — "
                        "it won't update live if you change that preference while Verdict "
                        "is already open.",
                        color=theme.TEXT_SECONDARY,
                        size=12,
                    ),
                    ft.Container(height=8),
                    self._theme_dropdown,
                ],
            ),
        )

        self._silent_scan_switch = ft.Switch(
            value=self._pending_app_settings.silent_scan,
            active_color=theme.ACCENT,
            on_change=self._on_silent_scan_changed,
        )
        silent_scan_section = _section_card(
            "Scan Display",
            ft.Row(
                controls=[
                    ft.Column(
                        expand=True,
                        controls=[
                            ft.Text("Run scans silently", color=theme.TEXT_PRIMARY, size=14),
                            ft.Text(
                                "Skip the live progress screen and go straight to the report "
                                "once a scan finishes.",
                                color=theme.TEXT_SECONDARY,
                                size=12,
                            ),
                        ],
                    ),
                    self._silent_scan_switch,
                ],
            ),
        )

        self._description_length_dropdown = ft.Dropdown(
            value=self._pending_app_settings.description_length,
            options=[
                ft.dropdown.Option("short", "Short (truncated)"),
                ft.dropdown.Option("full", "Full text"),
            ],
            width=280,
            border_color=theme.BORDER,
            on_select=self._on_description_length_changed,
        )
        description_length_section = _section_card(
            "Description Length",
            ft.Column(
                controls=[
                    ft.Text(
                        "How much of a winget/Steam-sourced description shows on a "
                        "verdict card.",
                        color=theme.TEXT_SECONDARY,
                        size=12,
                    ),
                    ft.Container(height=8),
                    self._description_length_dropdown,
                ],
            ),
        )

        save_row = ft.Row(
            controls=[
                ft.Button("Save", icon=ft.Icons.SAVE, on_click=self._on_save_clicked),
                self._status_text,
            ],
            spacing=12,
        )

        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text("Settings", color=theme.TEXT_PRIMARY, size=28, weight=ft.FontWeight.BOLD),
                    ft.Container(height=16),
                    folders_section,
                    ft.Container(height=16),
                    theme_section,
                    ft.Container(height=16),
                    silent_scan_section,
                    ft.Container(height=16),
                    description_length_section,
                    ft.Container(height=16),
                    save_row,
                ],
            ),
            bgcolor=theme.BACKGROUND,
            padding=30,
            expand=True,
        )

    def _render_folder_list(self) -> None:
        if not self._pending_folders:
            self._folder_list_column.controls = [
                ft.Text("No folders configured yet.", color=theme.TEXT_SECONDARY, size=13, italic=True)
            ]
        else:
            self._folder_list_column.controls = [self._folder_row(index, folder) for index, folder in enumerate(self._pending_folders)]

    def _folder_row(self, index: int, folder: str) -> ft.Control:
        exists = Path(folder).is_dir()
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(
                        ft.Icons.FOLDER if exists else ft.Icons.FOLDER_OFF,
                        color=theme.ACCENT if exists else theme.TEXT_SECONDARY,
                        size=18,
                    ),
                    ft.Text(folder, color=theme.TEXT_PRIMARY, size=13, expand=True),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_color=theme.TEXT_SECONDARY,
                        icon_size=16,
                        tooltip="Remove",
                        on_click=lambda e, i=index: self._on_remove_clicked(i),
                    ),
                ],
            ),
            padding=ft.Padding.symmetric(vertical=4, horizontal=4),
            border=ft.Border.only(bottom=ft.BorderSide(1, theme.BORDER)),
        )

    async def _on_browse_clicked(self, e: ft.ControlEvent) -> None:
        """get_directory_path is a genuinely async method in this Flet
        version — confirmed via inspect.iscoroutinefunction and
        FilePicker's own source (it awaits self._invoke_method
        internally). An earlier version of this code called it
        synchronously, which — combined with the page.overlay
        registration bug fixed alongside this — produced the
        "Unknown control: FilePicker" error found during manual QA of
        the packaged build (2026-08-08). Flet supports async on_click
        handlers directly; no manual event-loop plumbing needed here."""
        picked_path = await self._folder_picker.get_directory_path()
        if picked_path:
            self._add_folder(picked_path)

    def _on_add_clicked(self, e: ft.ControlEvent) -> None:
        typed_path = self._path_field.value.strip() if self._path_field.value else ""
        if typed_path:
            self._add_folder(typed_path)

    def _add_folder(self, folder: str) -> None:
        if folder not in self._pending_folders:
            self._pending_folders.append(folder)
        self._path_field.value = ""
        self._status_text.value = ""
        self._render_folder_list()
        self._page.update()

    def _on_remove_clicked(self, index: int) -> None:
        del self._pending_folders[index]
        self._status_text.value = ""
        self._render_folder_list()
        self._page.update()

    def _on_theme_changed(self, e: ft.ControlEvent) -> None:
        value: Theme = self._theme_dropdown.value  # type: ignore[assignment]
        self._pending_app_settings = AppSettings(
            theme=value,
            silent_scan=self._pending_app_settings.silent_scan,
            description_length=self._pending_app_settings.description_length,
        )

    def _on_silent_scan_changed(self, e: ft.ControlEvent) -> None:
        self._pending_app_settings = AppSettings(
            theme=self._pending_app_settings.theme,
            silent_scan=bool(self._silent_scan_switch.value),
            description_length=self._pending_app_settings.description_length,
        )

    def _on_description_length_changed(self, e: ft.ControlEvent) -> None:
        value: DescriptionLength = self._description_length_dropdown.value  # type: ignore[assignment]
        self._pending_app_settings = AppSettings(
            theme=self._pending_app_settings.theme,
            silent_scan=self._pending_app_settings.silent_scan,
            description_length=value,
        )

    def _on_save_clicked(self, e: ft.ControlEvent) -> None:
        new_config = ProjectScannerConfig(folders=tuple(Path(f) for f in self._pending_folders))
        new_config.to_json_file(_default_config_path())

        self._pending_app_settings.to_json_file(_default_app_settings_path())

        self._status_text.value = "Saved."
        self._page.update()
        self._on_save(new_config)
        self._on_app_settings_save(self._pending_app_settings)


def _default_config_path() -> Path:
    """Same %APPDATA%\\Verdict\\project_scanner_config.json path as
    report_view.py's _default_config_path — duplicated rather than
    imported to avoid a circular import (report_view already imports from
    this module's sibling home_view; keeping this view's persistence
    self-contained matches how config.py itself has no knowledge of the
    UI layer). Both must be kept in sync if the path pattern ever changes.
    """
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "project_scanner_config.json"


def _default_app_settings_path() -> Path:
    """Mirrors AppSettings.default_settings_path — duplicated rather than
    imported for the same reason as _default_config_path above (keeps
    this view's persistence self-contained, no circular import risk)."""
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "app_settings.json"


def build_settings_view(
    page: ft.Page,
    config: ProjectScannerConfig,
    app_settings: AppSettings,
    *,
    on_save,
    on_app_settings_save,
) -> ft.Control:
    """Entry point used by report_view.py's main(). Returns the root
    control; on_save is called with the newly persisted
    ProjectScannerConfig, on_app_settings_save with the newly persisted
    AppSettings, so the caller can update its in-memory references
    without a full app restart. Back-navigation is handled by the caller's
    own _back_button, same pattern as the scan-progress/report views."""
    return SettingsView(
        page,
        config,
        app_settings,
        on_save=on_save,
        on_app_settings_save=on_app_settings_save,
    ).control


# Built with assistance from Claude Code by Anthropic.
