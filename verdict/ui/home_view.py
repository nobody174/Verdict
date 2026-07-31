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
        # Width matches the two primary Scan buttons' combined width
        # exactly (330 + 16 spacing + 330 = 676), per the user's annotated
        # screenshot showing the panel's right edge should align with
        # Scan Drivers' right edge below it. If _primary_button's width or
        # primary_buttons' spacing ever changes, this must be updated to
        # match — not derived automatically, since Flet doesn't expose a
        # clean way to measure a sibling Row's rendered width at build
        # time.
        width=676,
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

    # Logo block: plain floating icon+text, no border/card — per direct
    # user correction, the red square in the annotated screenshot
    # (design/mockups/2026-07-31 21 05 01.png) was a marker pointing at
    # the logo to show where it should move, not a request for a bordered
    # box around it. The whole logo+panel pair still moves to the page's
    # left edge, per that same annotation's leftward arrows.
    logo_block = ft.Container(
        content=ft.Column(
            controls=[
                # Sized up from an earlier pass per direct user feedback
                # after seeing it rendered — it read as small/lonely in
                # the large empty left column next to the taller "This
                # Computer" panel.
                ft.Icon(ft.Icons.VERIFIED_USER, color=theme.ACCENT, size=80),
                ft.Text("Verdict", color=theme.TEXT_PRIMARY, size=44, weight=ft.FontWeight.BOLD),
                ft.Text("Know before you update.", color=theme.TEXT_SECONDARY, size=15),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        ),
        padding=24,
        width=260,
        alignment=ft.Alignment.CENTER,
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
        spacing=16,
    )

    # spacing=0 is deliberate: ft.Row defaults to spacing=10 between
    # children when unset, which was silently adding ~20px of
    # unaccounted width (10px logo-to-spacer, 10px spacer-to-panel) on
    # top of the explicit 24px spacer container below — the actual bug
    # behind a real alignment mismatch the user caught by annotating a
    # screenshot with two red reference lines. All gap control here is
    # via the explicit spacer Container, not Row's own spacing.
    top_band = ft.Row(
        controls=[
            logo_block,
            ft.Container(width=24),
            _this_computer_panel(),
        ],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    # Both button rows (676px each — same width as the "This Computer"
    # panel) are indented by the panel's left offset (logo 260px + spacer
    # 24px = 284px) so they land centered directly under the panel, edges
    # matching — per direct user correction: NOT flush against the page's
    # left edge under the logo, which an earlier version had wrong.
    _panel_left_offset = 260 + 24

    return ft.Container(
        content=ft.Column(
            controls=[
                top_band,
                ft.Container(height=24),
                ft.Container(content=primary_buttons, padding=ft.Padding.only(left=_panel_left_offset)),
                ft.Container(height=16),
                ft.Container(content=secondary_buttons, padding=ft.Padding.only(left=_panel_left_offset)),
            ],
        ),
        bgcolor=theme.BACKGROUND,
        padding=30,
        expand=True,
    )


# Built with assistance from Claude Code by Anthropic.
