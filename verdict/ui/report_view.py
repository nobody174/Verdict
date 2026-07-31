#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Basic UI — read-only report view. ARCHITECTURE.md 3.6.

Phase 1 has no Act step (CLAUDE.md's hard rule, ARCHITECTURE.md section
5): this view only ever renders verdicts, it never offers a button that
installs/updates/modifies anything. There is no code path in this module
that writes to disk, registry, or invokes an installer.

Uses Flet (tentative per ARCHITECTURE.md 3 — revisitable, documented
there under Open Questions). Pure presentation logic: this module calls
into the scanners/engine/verdict-logic modules to gather data, but does
no scanning/parsing/comparison itself — keeps the "orchestration + I/O"
concerns separate from "how do we lay this out," per the same
separation-of-concerns discipline used elsewhere in this codebase.
"""

from __future__ import annotations

import os
from pathlib import Path

import flet as ft

from verdict.models import DriverVerdict, Verdict, VerdictLabel
from verdict.pipeline import run_driver_scan, run_full_scan
from verdict.progress.reporter import DRIVER_STAGE_WEIGHTS, SOFTWARE_STAGE_WEIGHTS
from verdict.project_scanner.config import ProjectScannerConfig
from verdict.ui import theme
from verdict.ui.category_grouping import group_driver_verdicts_by_category, group_verdicts_by_category
from verdict.ui.home_view import build_home_view
from verdict.ui.progress_view import ScanProgressView, run_scan_async

_LABEL_COLORS: dict[VerdictLabel, str] = {
    "Safe to Update": ft.Colors.GREEN_700,
    "Proceed with Caution": ft.Colors.AMBER_800,
    "Hold": ft.Colors.BLUE_GREY_700,
    "Dismissed": ft.Colors.GREY_600,
}


def gather_verdicts(project_config: ProjectScannerConfig) -> list[Verdict]:
    """Runs the full read-only pipeline via verdict/pipeline.py: System
    Scan -> Project Scan -> Version Source lookups -> Comparison Engine
    -> Verdict Logic.

    This is the only place in the UI layer that triggers I/O (indirectly,
    through pipeline.run_full_scan) — kept as a single orchestration call
    so the rendering code below stays pure and easily testable without
    mocking the whole pipeline. The actual I/O boundary lives in
    pipeline.py, not here — see that module's docstring.
    """
    return run_full_scan(project_scanner_config=project_config)


def gather_driver_verdicts() -> list[DriverVerdict]:
    """Runs the Phase 2 driver pipeline: WMI Driver Scan -> Driver
    Version Source lookups -> Comparison Engine -> Verdict Logic.

    Takes no arguments (unlike gather_verdicts) because the driver
    pipeline has no equivalent of the Project Scanner's configured-folder
    input — drivers have no pin concept. Uses the default
    NoOpDriverVersionSource per DRIVER_SOURCING.md, so every driver
    currently surfaces an honest 'no version source available' verdict —
    real vendor sourcing is future work gated on Security review, not a
    bug in this UI layer.
    """
    return run_driver_scan()


def _card_border() -> ft.border.Border:
    side = ft.border.BorderSide(width=1, color=ft.Colors.OUTLINE)
    return ft.border.Border(top=side, right=side, bottom=side, left=side)


def _evidence_rows(verdict: Verdict) -> list[ft.Control]:
    """Supporting detail beneath the reason string — "Evidence" per
    TEAM.md's restrained courtroom vocabulary. Shows installed/latest
    versions and, when pinned, every pinning manifest by path, so the
    user can verify the verdict rather than just trust it blindly."""
    record = verdict.comparison
    rows: list[ft.Control] = []

    version_line = f"Installed: {record.installed_version or 'unknown'}"
    if record.version_source_available and record.latest_version:
        version_line += f"   ·   Latest: {record.latest_version}"
    elif not record.version_source_available:
        version_line += "   ·   Latest: couldn't verify"
    rows.append(ft.Text(version_line, size=12, color=ft.Colors.ON_SURFACE_VARIANT))

    for pin in record.pin_matches:
        rows.append(
            ft.Text(
                f"Pinned to {pin.constraint} by {pin.manifest_path} ({pin.manifest_kind})",
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
                italic=True,
            )
        )
    return rows


_CARD_WIDTH = 420
"""Per direct user feedback: cards were spanning the full report width
(one per row); switched to a fixed half-ish width so two sit side by
side instead — see _pair_cards_into_rows below for the row-building."""


def _verdict_card(verdict: Verdict) -> ft.Control:
    color = _LABEL_COLORS.get(verdict.label, ft.Colors.GREY_600)
    return ft.Container(
        padding=16,
        border_radius=8,
        border=_card_border(),
        width=_CARD_WIDTH,
        content=ft.Column(
            spacing=6,
            controls=[
                ft.Row(
                    controls=[
                        ft.Text(verdict.app_name, weight=ft.FontWeight.BOLD, size=16, expand=True),
                        ft.Container(
                            padding=ft.padding.Padding(left=10, right=10, top=4, bottom=4),
                            border_radius=999,
                            bgcolor=color,
                            content=ft.Text(verdict.label, color=ft.Colors.WHITE, size=12, weight=ft.FontWeight.W_600),
                        ),
                    ]
                ),
                ft.Text(verdict.reason, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Column(_evidence_rows(verdict), spacing=2),
            ],
        ),
    )


def _pair_cards_into_rows(cards: list[ft.Control]) -> list[ft.Control]:
    """Lays cards out two per row instead of one full-width card per
    row, per direct user feedback. An odd final card sits alone in its
    row rather than stretching to fill the second slot — Flet's Row
    doesn't need a filler for this to look correct, an unpaired card
    just renders at its own fixed width with empty space beside it."""
    rows: list[ft.Control] = []
    for i in range(0, len(cards), 2):
        pair = cards[i : i + 2]
        rows.append(ft.Row(controls=pair, spacing=16))
    return rows


_SECTION_WIDTH = (_CARD_WIDTH * 2) + 16
"""Matches the expanded content's natural width (two cards side by side
plus their 16px row spacing) exactly, so the collapsed header row isn't
wider than what it expands into — per direct user feedback that the
collapsed section header was stretching to fill the full report width
(ExpansionTile has no width constraint by default, so it was filling its
parent Column)."""


def _category_section(title: str, cards: list[ft.Control]) -> ft.Control:
    """Collapsed by default with a +/- expand toggle, per direct user
    feedback that the original always-expanded flat sections were too
    much to scroll through at once. ExpansionTile's own expanded=False
    default and show_trailing_icon handle both requirements without
    custom state management."""
    return ft.ExpansionTile(
        title=ft.Text(f"{title} ({len(cards)})", size=16, weight=ft.FontWeight.BOLD, color=theme.ACCENT),
        controls=_pair_cards_into_rows(cards),
        controls_padding=ft.Padding.symmetric(vertical=10, horizontal=0),
        expanded=False,
        show_trailing_icon=True,
        width=_SECTION_WIDTH,
    )


def build_report_view(verdicts: list[Verdict]) -> ft.Control:
    """Builds the read-only software report, grouped into category
    sections per UX_SPEC.md 1 (Games / Development Tools / Utilities /
    Productivity / Uncategorized) — replaces the earlier flat undivided
    list. No buttons anywhere in this tree trigger any action. Empty
    state is explicit rather than a blank screen, since a silent empty
    list could otherwise be misread as 'everything is fine' when it might
    mean 'the scan found nothing.'
    """
    if not verdicts:
        return ft.Container(
            padding=24,
            content=ft.Text(
                "No installed applications were found to evaluate. If this is "
                "unexpected, check that Verdict has permission to read the "
                "Windows registry Uninstall keys.",
                italic=True,
            ),
        )

    grouped = group_verdicts_by_category(verdicts)

    return ft.Column(
        spacing=24,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            _category_section(category, [_verdict_card(v) for v in items])
            for category, items in grouped.items()
        ],
    )


def _driver_evidence_rows(verdict: DriverVerdict) -> list[ft.Control]:
    """Driver-domain analog of _evidence_rows — shows installed/latest
    driver version and signing status, since signing is a risk dimension
    the software path has no equivalent of (see verdict_logic.py's
    evaluate_driver docstring)."""
    record = verdict.comparison
    rows: list[ft.Control] = []

    version_line = f"Installed: {record.installed_version or 'unknown'}"
    if record.version_source_available and record.latest_version:
        version_line += f"   ·   Latest: {record.latest_version}"
    elif not record.version_source_available:
        version_line += "   ·   Latest: couldn't verify"
    rows.append(ft.Text(version_line, size=12, color=ft.Colors.ON_SURFACE_VARIANT))

    if record.is_signed is True:
        signing_text = "Signed"
    elif record.is_signed is False:
        signing_text = "Unsigned"
    else:
        signing_text = "Signing status unknown"
    vendor_line = f"Vendor: {record.vendor_hint}   ·   {signing_text}"
    rows.append(ft.Text(vendor_line, size=12, color=ft.Colors.ON_SURFACE_VARIANT, italic=True))

    return rows


def _driver_verdict_card(verdict: DriverVerdict) -> ft.Control:
    color = _LABEL_COLORS.get(verdict.label, ft.Colors.GREY_600)
    return ft.Container(
        padding=16,
        border_radius=8,
        border=_card_border(),
        width=_CARD_WIDTH,
        content=ft.Column(
            spacing=6,
            controls=[
                ft.Row(
                    controls=[
                        ft.Text(verdict.device_name, weight=ft.FontWeight.BOLD, size=16, expand=True),
                        ft.Container(
                            padding=ft.padding.Padding(left=10, right=10, top=4, bottom=4),
                            border_radius=999,
                            bgcolor=color,
                            content=ft.Text(verdict.label, color=ft.Colors.WHITE, size=12, weight=ft.FontWeight.W_600),
                        ),
                    ]
                ),
                ft.Text(verdict.reason, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Column(_driver_evidence_rows(verdict), spacing=2),
            ],
        ),
    )


def build_driver_report_view(verdicts: list[DriverVerdict]) -> ft.Control:
    """Builds the read-only driver report, grouped into hardware-class
    category sections per UX_SPEC.md 1 (Display / Network / Audio /
    Chipset / Storage / Input / Other) — Phase 2 analog of
    build_report_view. Same no-Act-step rule applies: no button anywhere
    in this tree triggers a driver install/update.

    Per DRIVER_SOURCING.md, every driver currently surfaces as Dismissed
    with an honest 'no version source available' reason — this is not
    hidden or specially-cased away; the empty-looking result IS the
    correct, truthful Phase 2 state until a real vendor source ships.
    """
    if not verdicts:
        return ft.Container(
            padding=24,
            content=ft.Text(
                "No drivers were found to evaluate. If this is unexpected, "
                "check that Verdict has permission to query WMI.",
                italic=True,
            ),
        )

    grouped = group_driver_verdicts_by_category(verdicts)

    return ft.Column(
        spacing=24,
        scroll=ft.ScrollMode.AUTO,
        controls=[ft.Text("Drivers", size=20, weight=ft.FontWeight.BOLD)]
        + [
            _category_section(category, [_driver_verdict_card(v) for v in items])
            for category, items in grouped.items()
        ],
    )


def _default_config_path() -> Path:
    """Where the user's configured project-folder list is persisted.
    %APPDATA%\\Verdict\\project_scanner_config.json on Windows, falling
    back to the current directory if APPDATA isn't set (e.g. non-Windows
    dev environment running the test suite). A missing file at this path
    is handled by ProjectScannerConfig.from_json_file itself — it yields
    an empty config (onboarding state), not a crash."""
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "project_scanner_config.json"


def _back_button(on_click) -> ft.Control:
    return ft.TextButton(
        content=ft.Row(
            controls=[ft.Icon(ft.Icons.ARROW_BACK, size=16), ft.Text("Back")],
            spacing=6,
        ),
        on_click=on_click,
    )


def main(page: ft.Page) -> None:
    """Flet entry point. Shows the front-page shell (UX_SPEC.md 2) first
    — no scan runs automatically on launch, per the redesign after the
    first working build's flat-list-on-launch approach proved unusable
    (see PROGRESS.md's Phase 1.5 entry). Scanning is scan-button-
    triggered; results replace the home view and a Back button returns to
    it. No update controls exist anywhere — Phase 1 and Phase 2 both have
    no Act step."""
    page.title = "Verdict — Know before you update."
    page.scroll = ft.ScrollMode.AUTO
    page.bgcolor = theme.BACKGROUND
    page.padding = 0

    project_config = ProjectScannerConfig.from_json_file(_default_config_path())

    def show_home(_: ft.ControlEvent | None = None) -> None:
        page.controls.clear()
        page.add(build_home_view(page, on_scan_software=show_software_report, on_scan_drivers=show_driver_report))
        page.update()

    def show_software_report(_: ft.ControlEvent) -> None:
        """Shows the live scan-progress screen (terminal log + progress
        bar, per direct user request) while the scan runs on a background
        thread, then swaps to the categorized report once it completes —
        see progress_view.py for the threading rationale."""
        progress_view = ScanProgressView(page, "Scanning software...")
        page.controls.clear()
        page.add(
            ft.Column(
                expand=True,
                controls=[
                    ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                    progress_view.control,
                ],
            )
        )
        page.update()

        def on_complete(verdicts: list[Verdict]) -> None:
            page.controls.clear()
            page.add(
                ft.Column(
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                    spacing=16,
                    controls=[
                        ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                        build_report_view(verdicts),
                    ],
                )
            )
            page.update()

        run_scan_async(
            page,
            progress_view,
            SOFTWARE_STAGE_WEIGHTS,
            lambda reporter: run_full_scan(project_scanner_config=project_config, progress=reporter),
            on_complete,
        )

    def show_driver_report(_: ft.ControlEvent) -> None:
        """Driver-domain analog of show_software_report — same live
        progress screen, same background-thread pattern."""
        progress_view = ScanProgressView(page, "Scanning drivers...")
        page.controls.clear()
        page.add(
            ft.Column(
                expand=True,
                controls=[
                    ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                    progress_view.control,
                ],
            )
        )
        page.update()

        def on_complete(verdicts: list[DriverVerdict]) -> None:
            page.controls.clear()
            page.add(
                ft.Column(
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                    spacing=16,
                    controls=[
                        ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                        build_driver_report_view(verdicts),
                    ],
                )
            )
            page.update()

        run_scan_async(
            page,
            progress_view,
            DRIVER_STAGE_WEIGHTS,
            lambda reporter: run_driver_scan(progress=reporter),
            on_complete,
        )

    show_home()


def run() -> None:  # pragma: no cover - thin launcher, exercised manually
    ft.app(target=main)


if __name__ == "__main__":  # pragma: no cover
    run()


# Built with assistance from Claude Code by Anthropic.
