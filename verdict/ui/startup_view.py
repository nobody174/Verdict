#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Startup Manager screen — UX_SPEC.md 5.

Lists every discovered startup-sequence entry (Registry Run/RunOnce +
Startup folder + Task Scheduler boot/logon tasks — verdict/startup/
scanner.py) with its editorial text (verdict/startup/known_entries.py,
falling back to an honest "no information available" line, never a
guess) and a per-item enable/disable toggle. Toggling shows a
lightweight inline confirmation dialog before calling the real
executor (verdict/startup/executor.py) — UX_SPEC.md 5 classifies this
as reversible/low-risk, not needing Phase 3's heavier Act-phase
confirmation flow, so a single AlertDialog is enough rather than a
separate confirmation screen.
"""

from __future__ import annotations

import flet as ft

from verdict.models import StartupEntry
from verdict.startup.actions import build_action
from verdict.startup.executor import RealStartupActionExecutor
from verdict.startup.known_entries import get_startup_description
from verdict.startup.scanner import scan_startup_entries
from verdict.ui import theme

_SOURCE_LABELS: dict[str, str] = {
    "registry_run": "Registry (Run)",
    "registry_run_once": "Registry (RunOnce)",
    "startup_folder": "Startup folder",
    "task_scheduler": "Task Scheduler",
}


def _failure_dialog(page: ft.Page, entry: StartupEntry, error: str | None) -> ft.AlertDialog:
    """Shown when RealStartupActionExecutor reports succeeded=False —
    most commonly an HKLM-hive registry entry needing admin elevation
    Verdict doesn't have/request. The real error is always shown
    verbatim, never a generic "something went wrong" — per this
    project's Trust Model. page is captured directly (same pattern
    established elsewhere in this module) rather than read off the
    click event."""

    def on_close(_: ft.ControlEvent) -> None:
        page.pop_dialog()

    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            controls=[
                ft.Icon(ft.Icons.ERROR, color=theme.STATUS_HOLD),
                ft.Text("Couldn't change this entry", color=theme.STATUS_HOLD, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Text(
            f"{entry.name}: {error or '(no error detail available)'}\n\n"
            "This commonly happens for entries under HKEY_LOCAL_MACHINE, "
            "which require running Verdict as an administrator to modify."
        ),
        actions=[ft.Button("Close", on_click=on_close)],
    )


def _entry_description_control(entry: StartupEntry) -> ft.Control:
    description = get_startup_description(entry)
    if description is None:
        return ft.Text(
            "No information available for this entry yet.",
            size=12,
            italic=True,
            color=theme.TEXT_SECONDARY,
        )
    return ft.Column(
        spacing=2,
        controls=[
            ft.Text(description.what_it_is, size=12, color=theme.TEXT_SECONDARY),
            ft.Text(description.editorial_note, size=11, italic=True, color=theme.ACCENT_DIM),
        ],
    )


class StartupManagerView:
    """Owns the entry list and re-scans after every successful toggle,
    so the displayed enabled/disabled state always reflects the real
    underlying registry/file/task state rather than an assumed one —
    same "verify, don't assume" discipline the Settings scheduled-scan
    design calls for."""

    def __init__(self, page: ft.Page) -> None:
        self._page = page
        self._executor = RealStartupActionExecutor()
        self._entries: list[StartupEntry] = []
        self._list_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

        self.control: ft.Control = ft.Container(
            bgcolor=theme.BACKGROUND,
            padding=30,
            expand=True,
            content=ft.Column(
                expand=True,
                controls=[
                    ft.Text("Startup Manager", color=theme.TEXT_PRIMARY, size=28, weight=ft.FontWeight.BOLD),
                    ft.Text(
                        "Items that run automatically when you log in. Disabling an entry "
                        "is reversible — Verdict never deletes anything, it only marks the "
                        "entry as disabled.",
                        color=theme.TEXT_SECONDARY,
                        size=12,
                    ),
                    ft.Container(height=12),
                    self._list_column,
                ],
            ),
        )

        self._reload()

    def _reload(self) -> None:
        self._entries = scan_startup_entries()
        self._render_list()

    def _render_list(self) -> None:
        if not self._entries:
            self._list_column.controls = [
                ft.Text(
                    "No startup entries were found.",
                    color=theme.TEXT_SECONDARY,
                    size=13,
                    italic=True,
                )
            ]
            return

        self._list_column.controls = [self._entry_row(entry) for entry in self._entries]

    def _entry_row(self, entry: StartupEntry) -> ft.Control:
        return ft.Container(
            padding=14,
            border_radius=8,
            bgcolor=theme.SURFACE,
            border=ft.Border.all(1, theme.BORDER),
            content=ft.Row(
                controls=[
                    ft.Column(
                        expand=True,
                        spacing=4,
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Text(entry.name, color=theme.TEXT_PRIMARY, size=14, weight=ft.FontWeight.BOLD),
                                    ft.Container(
                                        padding=ft.Padding.symmetric(vertical=2, horizontal=8),
                                        border_radius=999,
                                        bgcolor=theme.ACCENT_DIM,
                                        content=ft.Text(
                                            _SOURCE_LABELS.get(entry.source, entry.source),
                                            size=10,
                                            color=theme.TEXT_PRIMARY,
                                        ),
                                    ),
                                ],
                                spacing=8,
                            ),
                            ft.Text(entry.command_or_path, size=11, color=theme.TEXT_SECONDARY, max_lines=1),
                            _entry_description_control(entry),
                        ],
                    ),
                    ft.Switch(
                        value=entry.enabled,
                        active_color=theme.ACCENT,
                        on_change=lambda e, entry=entry: self._on_toggle_requested(entry, e.control.value),
                    ),
                ],
            ),
        )

    def _on_toggle_requested(self, entry: StartupEntry, new_state: bool) -> None:
        """Reverts the switch visually until the user confirms — the
        toggle's on_change already flipped e.control.value, so a
        cancelled confirmation must flip it back, never leave the UI
        showing a state that wasn't actually applied."""
        action = build_action(entry, new_state)

        def on_cancel(_: ft.ControlEvent) -> None:
            self._page.pop_dialog()
            self._render_list()
            self._page.update()

        def on_confirm(_: ft.ControlEvent) -> None:
            self._page.pop_dialog()
            result = self._executor.execute(action)
            self._reload()
            self._page.update()
            if not result.succeeded:
                # Confirmed real bug (2026-08-08): a failed toggle —
                # most commonly Access is denied on an HKLM-hive entry,
                # since those require admin elevation Verdict does not
                # request — was previously swallowed entirely. The
                # switch just reverted with zero explanation, which
                # looked indistinguishable from "did nothing." Per this
                # project's Trust Model, a failure must always be shown
                # honestly, never silently absorbed.
                self._page.show_dialog(_failure_dialog(self._page, entry, result.error))
                self._page.update()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"{'Enable' if new_state else 'Disable'} startup entry?"),
            content=ft.Text(action.command_preview),
            actions=[
                ft.TextButton("Cancel", on_click=on_cancel),
                ft.Button("Confirm", on_click=on_confirm),
            ],
        )
        self._page.show_dialog(dialog)


def build_startup_manager_view(page: ft.Page) -> ft.Control:
    """Entry point used by report_view.py's main()."""
    return StartupManagerView(page).control


# Built with assistance from Claude Code by Anthropic.
