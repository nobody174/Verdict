#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Front-page shell — UX_SPEC.md 2, styled per design/DESIGN_DIRECTION.md.

Replaces the flat undifferentiated list the first working build shipped
with. This module builds ONLY the shell (hero header, "This Computer"
panel, the 5 buttons) — the two Scan buttons' click handlers wire in the
existing report_view.py pipeline (gather_verdicts / gather_driver_verdicts)
plus the category grouping from verdict/categorization/, not yet done as
of this module's creation. Settings/Startup Manager/About are wired as
placeholder handlers (visibly disabled or a simple "coming soon" — never
a silently broken button) until those features exist, per this project's
Trust Model discipline applied to UI affordances, not just data.
"""

from __future__ import annotations

import flet as ft

from verdict.system_info.summary import get_system_summary
from verdict.ui import theme


def _stat_row(icon: str, label: str, value: str | None) -> ft.Control:
    """One row in the 'This Computer' panel. A None value renders as an
    explicit '(unavailable)' rather than an empty string or the row being
    omitted — per the Trust Model, a query failure must stay visible."""
    display_value = value if value is not None else "(unavailable)"
    value_color = theme.TEXT_PRIMARY if value is not None else theme.TEXT_SECONDARY

    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Row(
                    controls=[
                        ft.Icon(icon, color=theme.ACCENT, size=20),
                        ft.Text(label, color=theme.TEXT_SECONDARY, size=14, width=90),
                    ],
                    spacing=10,
                ),
                ft.Text(display_value, color=value_color, size=14, expand=True),
            ],
        ),
        padding=ft.Padding.symmetric(vertical=10, horizontal=4),
        border=ft.Border.only(bottom=ft.BorderSide(1, theme.BORDER)),
    )


def _this_computer_panel() -> ft.Control:
    summary = get_system_summary()

    ram_display = (
        f"{summary.ram_used_gb:.1f} / {summary.ram_total_gb:.1f} GB"
        if summary.ram_total_gb is not None and summary.ram_used_gb is not None
        else None
    )
    storage_display = (
        f"{summary.storage_model or 'Disk'} — {summary.storage_free_gb:.0f} GB free "
        f"of {summary.storage_total_gb:.0f} GB"
        if summary.storage_total_gb is not None and summary.storage_free_gb is not None
        else summary.storage_model
    )
    os_display = (
        f"{summary.os_version} (Build {summary.os_build})"
        if summary.os_version and summary.os_build
        else summary.os_version
    )

    rows = [
        _stat_row(ft.Icons.LAPTOP, "Device", summary.device_name),
        _stat_row(ft.Icons.MEMORY, "CPU", summary.cpu_model),
        _stat_row(ft.Icons.DEVELOPER_BOARD, "RAM", ram_display),
        _stat_row(ft.Icons.VIDEOGAME_ASSET, "GPU", summary.gpu_model),
        _stat_row(ft.Icons.STORAGE, "Storage", storage_display),
        _stat_row(ft.Icons.DESKTOP_WINDOWS, "OS", os_display),
    ]
    # Remove the bottom border on the last row so the panel doesn't end
    # with a redundant divider immediately against its own outer border.
    rows[-1] = ft.Container(
        content=rows[-1].content,
        padding=rows[-1].padding,
    )

    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.COMPUTER, color=theme.ACCENT, size=22),
                        ft.Text("This Computer", color=theme.TEXT_PRIMARY, size=18, weight=ft.FontWeight.BOLD),
                    ],
                    spacing=10,
                ),
                ft.Container(height=8),
                *rows,
            ],
        ),
        bgcolor=theme.SURFACE,
        border=ft.Border.all(1, theme.BORDER),
        border_radius=12,
        padding=20,
        width=700,
    )


def _primary_button(icon: str, label: str, subtitle: str, on_click) -> ft.Control:
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Icon(icon, color=theme.ACCENT, size=28),
                ft.Text(label, color=theme.TEXT_PRIMARY, size=18, weight=ft.FontWeight.BOLD),
                ft.Text(subtitle, color=theme.TEXT_SECONDARY, size=12),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        ),
        bgcolor=theme.SURFACE,
        border=ft.Border.all(1, theme.ACCENT_DIM),
        border_radius=10,
        padding=20,
        width=330,
        ink=True,
        on_click=on_click,
    )


def _secondary_button(icon: str, label: str, on_click) -> ft.Control:
    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(icon, color=theme.TEXT_SECONDARY, size=18),
                ft.Text(label, color=theme.TEXT_PRIMARY, size=14),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
        ),
        bgcolor=theme.SURFACE,
        border=ft.Border.all(1, theme.BORDER),
        border_radius=8,
        padding=ft.Padding.symmetric(vertical=14, horizontal=10),
        width=216,
        ink=True,
        on_click=on_click,
    )


def _not_yet_implemented_snackbar(page: ft.Page, feature_name: str) -> None:
    """Shared handler for buttons whose feature doesn't exist yet.
    Deliberately visible/honest ('X isn't built yet') rather than a
    silently dead button — per this project's Trust Model applied to UI
    affordances, not just scan data."""
    page.open(
        ft.SnackBar(
            content=ft.Text(f"{feature_name} isn't built yet — coming in a future update."),
            bgcolor=theme.SURFACE,
        )
    )


def build_home_view(
    page: ft.Page,
    *,
    on_scan_software,
    on_scan_drivers,
) -> ft.Control:
    """Builds the front-page shell. on_scan_software/on_scan_drivers are
    required callables (wired by the caller to the real scan pipelines);
    Settings/Startup Manager/About are not yet implemented features and
    use the shared 'not yet implemented' handler until they exist."""

    # A single, compact top-left branding row — icon + wordmark + tagline
    # — matches design/mockups/Verdict_Main.png exactly: that reference
    # has ONE logo moment in the title-bar corner, not a small header plus
    # a second large centered hero block. An earlier version of this file
    # duplicated the branding (compact header AND a big centered hero),
    # which is what pushed "This Computer" much further down the page
    # than the mockup intends — caught via direct user feedback after
    # actually launching and looking at the running app, not a design
    # review in the abstract.
    header = ft.Row(
        controls=[
            ft.Icon(ft.Icons.VERIFIED_USER, color=theme.ACCENT, size=28),
            ft.Column(
                controls=[
                    ft.Text("Verdict", color=theme.TEXT_PRIMARY, size=20, weight=ft.FontWeight.BOLD),
                    ft.Text("Know before you update.", color=theme.TEXT_SECONDARY, size=12),
                ],
                spacing=0,
            ),
        ],
        spacing=10,
    )

    primary_buttons = ft.Row(
        controls=[
            _primary_button(
                ft.Icons.SEARCH,
                "Scan Software",
                "Check for outdated software",
                on_scan_software,
            ),
            _primary_button(
                ft.Icons.SEARCH,
                "Scan Drivers",
                "Check for outdated drivers",
                on_scan_drivers,
            ),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=16,
    )

    secondary_buttons = ft.Row(
        controls=[
            _secondary_button(
                ft.Icons.SETTINGS,
                "Settings",
                lambda e: _not_yet_implemented_snackbar(page, "Settings"),
            ),
            _secondary_button(
                ft.Icons.ROCKET_LAUNCH,
                "Startup Manager",
                lambda e: _not_yet_implemented_snackbar(page, "Startup Manager"),
            ),
            _secondary_button(
                ft.Icons.INFO_OUTLINE,
                "About",
                lambda e: _not_yet_implemented_snackbar(page, "About"),
            ),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=16,
    )

    return ft.Container(
        content=ft.Column(
            controls=[
                header,
                ft.Container(height=20),
                ft.Row([_this_computer_panel()], alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(height=24),
                primary_buttons,
                ft.Container(height=16),
                secondary_buttons,
            ],
        ),
        bgcolor=theme.BACKGROUND,
        padding=30,
        expand=True,
    )


# Built with assistance from Claude Code by Anthropic.
