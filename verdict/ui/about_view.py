#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""About panel — UX_SPEC.md 6. Version, author, GitHub/Patreon links,
license notice. Version string is read via importlib.metadata against
the installed `verdict` package's own metadata (the standard,
PyInstaller-safe way to read a package's own version — works
identically in a dev checkout and inside a packaged build, see
PACKAGING.md) rather than duplicated as a separate constant that could
drift out of sync with a real release.

An earlier version of this module read pyproject.toml directly off
disk relative to this file's own location — confirmed during Phase 4
packaging research (2026-08-08) that this would silently break (fail
closed to "unknown") in a real packaged build, since pyproject.toml
doesn't ship next to a frozen exe's _internal folder. Fixed before it
ever shipped in a real build.
"""

from __future__ import annotations

from importlib import metadata

import flet as ft

from verdict.ui import theme

_GITHUB_URL = "https://github.com/nobody174/Verdict"
_PATREON_URL = "https://www.patreon.com/c/Nobody174"


def _read_version() -> str:
    """Reads verdict's own installed package version via
    importlib.metadata — works in a dev checkout (resolves against the
    editable-install's dist-info/egg-info) and, once verdict's own
    dist-info is bundled by the packaging build, inside a frozen exe
    too. Falls back to an explicit "unknown" rather than a fabricated
    placeholder if package metadata can't be found — per this
    project's Trust Model, even a cosmetic version string must fail
    closed to a visible unknown state, not a guess."""
    try:
        return metadata.version("verdict")
    except metadata.PackageNotFoundError:
        return "unknown"


def _link_row(url_launcher: ft.UrlLauncher, icon: str, label: str, url: str) -> ft.Control:
    # ink=True matches every other clickable Container in this codebase
    # (home_view.py's _primary_button/_secondary_button) — found via
    # manual QA (2026-08-08) that these links didn't work without it.
    #
    # CORRECTION (found via a second real manual-QA failure — the
    # links still didn't work after the ink=True fix): page.launch_url
    # is a genuinely async method in this Flet version (confirmed via
    # its __wrapped__ function — the @deprecated decorator masks this
    # from a naive inspect.iscoroutinefunction check) — the original
    # on_click called it synchronously, which creates a coroutine
    # object and immediately discards it without ever awaiting it, so
    # nothing actually happens. page.launch_url is also deprecated in
    # favor of UrlLauncher().launch_url() as of Flet 0.90.0. Fixed to
    # use an explicit ft.UrlLauncher Service (same Service-registration
    # requirement as ft.FilePicker — see settings_view.py's fix) with
    # an async on_click handler that awaits it.
    async def _on_click(e: ft.ControlEvent) -> None:
        await url_launcher.launch_url(url)

    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(icon, color=theme.ACCENT, size=18),
                ft.Text(label, color=theme.ACCENT, size=14),
            ],
            spacing=8,
        ),
        ink=True,
        on_click=_on_click,
    )


def build_about_view(page: ft.Page) -> ft.Control:
    version = _read_version()

    url_launcher = ft.UrlLauncher()
    page.services.append(url_launcher)

    return ft.Container(
        bgcolor=theme.BACKGROUND,
        padding=30,
        expand=True,
        content=ft.Column(
            controls=[
                ft.Text("About Verdict", color=theme.TEXT_PRIMARY, size=28, weight=ft.FontWeight.BOLD),
                ft.Container(height=16),
                ft.Text(f"Version {version}", color=theme.TEXT_PRIMARY, size=16),
                ft.Text("Author: nobody174", color=theme.TEXT_SECONDARY, size=13),
                ft.Container(height=16),
                _link_row(url_launcher, ft.Icons.CODE, "GitHub repository", _GITHUB_URL),
                ft.Container(height=8),
                _link_row(url_launcher, ft.Icons.FAVORITE_BORDER, "Support on Patreon", _PATREON_URL),
                ft.Container(height=16),
                ft.Text(
                    "All rights reserved © 2026 nobody174.",
                    color=theme.TEXT_SECONDARY,
                    size=12,
                    italic=True,
                ),
            ],
        ),
    )


# Built with assistance from Claude Code by Anthropic.
