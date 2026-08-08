#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Basic UI — report view. ARCHITECTURE.md 3.6.

Phase 1/2 have no Act step (CLAUDE.md's hard rule, ARCHITECTURE.md
section 5) — that discipline is unchanged. As of 2026-08-08, software
verdict cards (only "Safe to Update"/"Proceed with Caution" with a real
winget id — see verdict.ui.act_view.is_update_offerable) render a
"Review update" button, per the Security-approved software write-path
in PHASE3_WRITE_PATH_DESIGN.md Section 9. This module still never
performs a write itself — every actual system-modifying call lives in
verdict/act/action_executor.py's RealActionExecutor, invoked only via
verdict/ui/act_view.py's confirmation flow, which this module calls
into but does not implement. Driver verdict cards have no such button
— driver write-paths remain unapproved.

Uses Flet (tentative per ARCHITECTURE.md 3 — revisitable, documented
there under Open Questions). Pure presentation logic: this module calls
into the scanners/engine/verdict-logic modules to gather data, but does
no scanning/parsing/comparison itself — keeps the "orchestration + I/O"
concerns separate from "how do we lay this out," per the same
separation-of-concerns discipline used elsewhere in this codebase.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import flet as ft

from verdict.icons.extractor import get_icon_path
from verdict.models import DescriptionResult, DriverVerdict, Verdict, VerdictLabel
from verdict.pipeline import run_driver_scan, run_full_scan, run_single_app_scan
from verdict.progress.reporter import DRIVER_STAGE_WEIGHTS, SOFTWARE_STAGE_WEIGHTS
from verdict.project_scanner.config import ProjectScannerConfig
from verdict.settings.app_settings import AppSettings, DescriptionLength
from verdict.ui import act_view, theme
from verdict.ui.about_view import build_about_view
from verdict.ui.theme_detection import resolve_theme_setting
from verdict.ui.category_grouping import group_driver_verdicts_by_category, group_verdicts_by_category
from verdict.ui.home_view import build_home_view
from verdict.ui.progress_view import ScanProgressView, run_scan_async
from verdict.ui.settings_view import build_settings_view
from verdict.ui.startup_view import build_startup_manager_view

# UX_SPEC.md 4 designates these as "verdict status colors" specifically
# for badge coloring — theme.py's own docstring says so. This module was
# instead using unrelated hardcoded Material colors (ft.Colors.GREEN_700
# etc.), a real drift from theme.py's canonical palette found during the
# 2026-08-08 hardening gauntlet round 4 (Design Critic). "Hold" maps to
# theme.STATUS_HOLD (not a distinct fifth color) since UX_SPEC.md only
# defines four verdict-status colors and Hold/Dismissed were already
# visually similar blue-greys before this fix — STATUS_HOLD's red is a
# deliberate change to make Hold read as more attention-worthy than
# Dismissed, matching every other STATUS_* usage in this codebase (e.g.
# act_view.py's failed-update dialog, which already uses STATUS_HOLD for
# exactly this "needs attention" meaning).
_LABEL_COLORS: dict[VerdictLabel, str] = {
    "Safe to Update": theme.STATUS_SAFE,
    "Proceed with Caution": theme.STATUS_CAUTION,
    "Hold": theme.STATUS_HOLD,
    "Dismissed": theme.STATUS_DISMISSED,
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


def _app_icon(
    install_path: str | None, display_icon: str | None, app_name: str | None, *, is_game: bool = False
) -> ft.Control:
    """UX_SPEC.md 4/4.0: each card leads with the app's own real icon. A
    generic fallback icon (never a blank slot) renders whenever no tier
    of get_icon_path's resolution chain succeeds — orphaned registry
    entry, missing files, unreadable icon resource — per the project's
    'explicit unknown over silently empty' principle applied visually
    rather than to data. app_name improves tier 3's candidate ranking
    when an install folder has several similarly-plausible .exe files —
    see get_icon_path's docstring (confirmed necessary via manual QA on
    JDK-shaped installs, where a bin/ folder has ~30 same-size real
    tools and only name-matching reliably finds the right one).

    is_game (added 2026-08-08 audit) lets get_icon_path try a
    SteamGridDB name-based lookup for non-Steam-path games — the
    category is known here (this function is called from inside
    build_report_view's per-category loop), not inside extractor.py
    itself, which deliberately has no dependency on the categorizer."""
    icon_path = get_icon_path(install_path, display_icon, app_name, is_game=is_game)
    if icon_path is not None:
        return ft.Image(src=icon_path, width=32, height=32, fit=ft.BoxFit.CONTAIN)
    return ft.Icon(ft.Icons.APPS, color=theme.TEXT_SECONDARY, size=32)


_DESCRIPTION_SOURCE_LABELS: dict[str, str] = {
    "winget": "via winget",
    "ai": "AI-identified",
}
"""UX_SPEC.md 4.1: an online/AI-sourced description must never be shown
with the same unlabeled confidence as verified vendor data — every
non-"unavailable" source gets a small visible tag naming where it came
from. No entry for "unavailable" — that source renders its own explicit
fallback line instead of a tag (see _description_row)."""


_SHORT_DESCRIPTION_MAX_CHARS = 90
"""Truncation point for the Settings 'Description Length: Short'
preference (verdict/settings/app_settings.py). Chosen to fit one line
at this card's font size/width without wrapping in the common case —
not a hard data limit, just a display truncation; the full text is
always still in DescriptionResult, never discarded."""


def _truncate_description(text: str) -> str:
    if len(text) <= _SHORT_DESCRIPTION_MAX_CHARS:
        return text
    return text[:_SHORT_DESCRIPTION_MAX_CHARS].rstrip() + "…"


def _description_row(description: DescriptionResult, description_length: DescriptionLength = "short") -> ft.Control:
    """UX_SPEC.md 4 item 3 / 4.1: the 'what is this for' one-line
    description. An unavailable description is shown as an explicit,
    honest line — never a blank gap in the card — per this project's
    Trust Model applied to a data source that (per 4.1's 2026-08-07
    revision) is now sometimes genuinely absent (winget doesn't track
    every app) rather than always present from a hand-curated library.

    description_length is a display-only truncation (Settings' "Short"
    vs "Full" preference) — it never affects what's fetched, cached, or
    stored, only how much of the already-resolved text is shown."""
    if description.source == "unavailable" or not description.text:
        return ft.Text(
            "No description available for this app yet.",
            size=12,
            italic=True,
            color=theme.TEXT_SECONDARY,
        )

    display_text = (
        description.text if description_length == "full" else _truncate_description(description.text)
    )

    source_label = _DESCRIPTION_SOURCE_LABELS.get(description.source)
    controls: list[ft.Control] = [
        ft.Text(display_text, size=12, color=theme.TEXT_SECONDARY, expand=True),
    ]
    if source_label:
        controls.append(ft.Text(source_label, size=10, italic=True, color=theme.ACCENT_DIM))
    return ft.Column(controls=controls, spacing=2)


def _verdict_card(
    verdict: Verdict,
    description_length: DescriptionLength = "short",
    *,
    page: ft.Page | None = None,
    on_action_finished=None,
    is_game: bool = False,
) -> ft.Control:
    """page/on_action_finished are optional so this function stays
    directly testable/constructible without a live Flet session (same
    pattern as the rest of this module's tests) — when both are
    provided (real app usage, see build_report_view), an offerable
    verdict gets a real "Review update" button per
    PHASE3_WRITE_PATH_DESIGN.md Section 9; omitted, the card renders
    exactly as it did before Phase 3 (no button, read-only).

    is_game threads through to _app_icon so a "Games" category verdict
    can try SteamGridDB's name-based icon lookup (2026-08-08 audit) —
    see that function's docstring."""
    color = _LABEL_COLORS.get(verdict.label, ft.Colors.GREY_600)

    header_controls: list[ft.Control] = [
        _app_icon(verdict.comparison.install_path, verdict.comparison.display_icon, verdict.app_name, is_game=is_game),
        ft.Text(verdict.app_name, weight=ft.FontWeight.BOLD, size=16, expand=True),
        ft.Container(
            padding=ft.padding.Padding(left=10, right=10, top=4, bottom=4),
            border_radius=999,
            bgcolor=color,
            content=ft.Text(verdict.label, color=ft.Colors.WHITE, size=12, weight=ft.FontWeight.W_600),
        ),
    ]

    body_controls: list[ft.Control] = [
        ft.Row(controls=header_controls),
        _description_row(verdict.description, description_length),
        ft.Text(verdict.reason, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
        ft.Column(_evidence_rows(verdict), spacing=2),
    ]

    if page is not None and on_action_finished is not None and act_view.is_update_offerable(verdict):
        body_controls.append(
            ft.Button(
                "Review update",
                icon=ft.Icons.SYSTEM_UPDATE_ALT,
                on_click=lambda e, v=verdict: act_view.request_update(page, v, on_finished=on_action_finished),
            )
        )

    return ft.Container(
        padding=16,
        border_radius=8,
        border=_card_border(),
        width=_CARD_WIDTH,
        content=ft.Column(spacing=6, controls=body_controls),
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


def _category_section(title: str, cards: list[ft.Control], *, expanded: bool = False) -> ft.Control:
    """Collapsed by default with a +/- expand toggle, per direct user
    feedback that the original always-expanded flat sections were too
    much to scroll through at once. ExpansionTile's own expanded=False
    default and show_trailing_icon handle both requirements without
    custom state management.

    expanded=True (per the 2026-08-08 audit's UX Reduction Designer
    finding) auto-expands a section that contains at least one
    actionable (non-Dismissed) verdict — once Dismissed verdicts are
    hidden by default, remaining sections are small (the handful of
    apps that actually need a decision), so removing the extra click
    for the now-common case is a real improvement, not just a default
    flip. Sections with nothing actionable (or when the caller doesn't
    know/care, e.g. the driver report, which has no per-item action
    button at all yet) stay collapsed as before.
    """
    return ft.ExpansionTile(
        title=ft.Text(f"{title} ({len(cards)})", size=16, weight=ft.FontWeight.BOLD, color=theme.ACCENT),
        controls=_pair_cards_into_rows(cards),
        controls_padding=ft.Padding.symmetric(vertical=10, horizontal=0),
        expanded=expanded,
        show_trailing_icon=True,
        width=_SECTION_WIDTH,
    )


def build_report_view(
    verdicts: list[Verdict],
    description_length: DescriptionLength = "short",
    *,
    page: ft.Page | None = None,
    on_action_finished=None,
) -> ft.Control:
    """Builds the software report, grouped into category sections per
    UX_SPEC.md 1 (Games / Development Tools / Utilities / Productivity
    / Uncategorized) — replaces the earlier flat undivided list. Empty
    state is explicit rather than a blank screen, since a silent empty
    list could otherwise be misread as 'everything is fine' when it might
    mean 'the scan found nothing.'

    description_length threads through to every card's description line
    — see Settings' "Description Length" preference
    (verdict/settings/app_settings.py).

    page/on_action_finished are optional (see _verdict_card) — when
    both are provided, offerable cards render a real "Review update"
    button per PHASE3_WRITE_PATH_DESIGN.md Section 9; omitted, this
    renders exactly the pre-Phase-3 read-only report.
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
            _category_section(
                category,
                [
                    _verdict_card(
                        v,
                        description_length,
                        page=page,
                        on_action_finished=on_action_finished,
                        is_game=(category == "Games"),
                    )
                    for v in items
                ],
                expanded=any(v.label != "Dismissed" for v in items),
            )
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

    # "couldn't verify" originally read as if Verdict attempted a live
    # lookup and it failed transiently — the honest state (per
    # DRIVER_SOURCING.md, confirmed via direct user feedback 2026-08-08
    # that this read as a bug) is that NO vendor-native driver source
    # is wired up yet for ANY vendor, a permanent, known, already-
    # tracked Phase 2 state (see ROADMAP.md), not a flaky check.
    # verdict.reason already explains this in full for every driver
    # (see verdict_logic.py's evaluate_driver) — this line is now
    # consistent with that, not contradicting it with vaguer wording.
    version_line = f"Installed: {record.installed_version or 'unknown'}"
    if record.version_source_available and record.latest_version:
        version_line += f"   ·   Latest: {record.latest_version}"
    elif not record.version_source_available:
        version_line += "   ·   Latest: not available yet (see reason below)"
    rows.append(ft.Text(version_line, size=12, color=ft.Colors.ON_SURFACE_VARIANT))

    if record.is_signed is True:
        signing_text = "Signed"
    elif record.is_signed is False:
        signing_text = "Unsigned"
    else:
        signing_text = "Signing status unknown"
    # "Vendor: unknown" read as if Verdict failed to identify a real
    # hardware vendor — the honest meaning (per vendor_hints.py) is
    # narrower: this manufacturer isn't one of the 5 vendor families
    # (NVIDIA/AMD/Intel/ASUS/Realtek) this project has a driver-
    # sourcing design for yet, not "vendor unrecognized." Made
    # explicit rather than reusing the raw internal classification tag
    # as user-facing copy.
    vendor_display = (
        record.vendor_hint.upper() if record.vendor_hint != "unknown" else "not a vendor Verdict tracks yet"
    )
    vendor_line = f"Vendor: {vendor_display}   ·   {signing_text}"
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


def _default_app_settings_path() -> Path:
    """Mirrors AppSettings.default_settings_path — duplicated for the
    same reason as _default_config_path (self-contained persistence per
    view module, no circular import)."""
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) if app_data else Path.cwd()
    return base / "Verdict" / "app_settings.json"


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
    page.padding = 0

    # Held in a single-item list (not a plain local) so Settings can
    # replace it at runtime — show_software_report always reads
    # project_config_holder[0] at scan time rather than a value captured
    # once at startup, so a folder-list change takes effect on the very
    # next scan without an app restart.
    project_config_holder = [ProjectScannerConfig.from_json_file(_default_config_path())]
    app_settings_holder = [AppSettings.from_json_file(_default_app_settings_path())]

    # Resolved once at startup from the just-loaded AppSettings (which
    # may be "auto") — set_active_theme() reassigns theme.py's module
    # globals in place, so page.bgcolor above and every UI module's
    # theme.X reads from this point forward reflect the real persisted
    # preference rather than always defaulting to dark on launch.
    theme.set_active_theme(resolve_theme_setting(app_settings_holder[0].theme))
    page.bgcolor = theme.BACKGROUND

    def show_home(_: ft.ControlEvent | None = None) -> None:
        page.controls.clear()
        page.add(
            build_home_view(
                page,
                on_scan_software=show_software_report,
                on_scan_drivers=show_driver_report,
                on_settings=show_settings,
                on_startup_manager=show_startup_manager,
                on_about=show_about,
            )
        )
        page.update()

    def show_startup_manager(_: ft.ControlEvent) -> None:
        page.controls.clear()
        page.add(
            ft.Column(
                expand=True,
                controls=[
                    ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                    build_startup_manager_view(page),
                ],
            )
        )
        page.update()

    def show_about(_: ft.ControlEvent) -> None:
        page.controls.clear()
        page.add(
            ft.Column(
                expand=True,
                controls=[
                    ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                    build_about_view(page),
                ],
            )
        )
        page.update()

    def show_settings(_: ft.ControlEvent) -> None:
        def on_save(new_config: ProjectScannerConfig) -> None:
            project_config_holder[0] = new_config

        def on_app_settings_save(new_app_settings: AppSettings) -> None:
            theme_changed = new_app_settings.theme != app_settings_holder[0].theme
            app_settings_holder[0] = new_app_settings
            if theme_changed:
                # Applies immediately, without an app restart — same
                # "no restart needed" contract every other Settings
                # field already has (Scan Folders, Description Length,
                # etc.). Re-resolves "auto" fresh rather than reusing
                # whatever it last resolved to, so switching TO "auto"
                # picks up the OS preference right away rather than
                # waiting for the next natural resolve point.
                theme.set_active_theme(resolve_theme_setting(new_app_settings.theme))
                page.bgcolor = theme.BACKGROUND
                # Rebuilds the Settings screen itself with the new
                # palette — every ft.Text/Container color literal below
                # was already evaluated against the OLD theme.X values
                # when this closure's page.add() first ran, so only a
                # full rebuild (not a partial .update()) picks up the
                # new colors, per the same "no incremental patching,
                # full page.controls.clear()+page.add() on every screen
                # change" pattern already used throughout this module.
                show_settings(_)

        page.controls.clear()
        page.add(
            ft.Column(
                expand=True,
                controls=[
                    ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                    build_settings_view(
                        page,
                        project_config_holder[0],
                        app_settings_holder[0],
                        on_save=on_save,
                        on_app_settings_save=on_app_settings_save,
                    ),
                ],
            )
        )
        page.update()

    def show_software_report(_: ft.ControlEvent) -> None:
        """Shows the live scan-progress screen (terminal log + progress
        bar, per direct user request) while the scan runs on a background
        thread, then swaps to the categorized report once it completes —
        see progress_view.py for the threading rationale. Unless Settings'
        "Run scans silently" is on, in which case the progress screen is
        skipped entirely and the report appears directly once the scan
        completes — the scan itself runs identically either way, this
        only changes what's displayed while it runs."""
        silent = app_settings_holder[0].silent_scan
        # Per direct user feedback (2026-08-08): most apps are usually
        # already up to date, and showing every "Dismissed" card
        # alongside the ones that actually need attention was reported
        # as clutter. Defaults to hiding them (the common case is
        # fewer things to look at), with an explicit toggle to show
        # them again — never silently dropped from the underlying
        # data, only from what's rendered; render_report always
        # receives the FULL, unfiltered verdict list so re-verification
        # after an update always has every app to search, not just
        # whatever happened to be visible when a card's button was
        # clicked.
        show_dismissed_holder = [False]

        def render_report(current_verdicts: list[Verdict]) -> None:
            # Re-read from app_settings_holder[0] on every render rather
            # than closing over a value captured once in
            # show_software_report — a Devil's Advocate finding
            # (2026-08-08 hardening gauntlet): a user can open Settings
            # and change Description Length while a report is on
            # screen, then trigger a re-render (e.g. via the show/hide
            # toggle or a single-app re-verify) — the render must
            # reflect the current Settings value, not whatever was true
            # when the report was first opened.
            description_length = app_settings_holder[0].description_length

            def on_action_finished(winget_id: str | None) -> None:
                if winget_id is None:
                    # User cancelled before anything ran — nothing
                    # changed, no re-verification needed at all.
                    return

                # A real update was attempted (succeeded or not) — per
                # direct user feedback (2026-08-08), re-running the
                # ENTIRE scan just to confirm one app's outcome was too
                # slow/disruptive. Re-verifies only this one app
                # (run_single_app_scan) — still a genuine re-check
                # against reality, never assuming RealActionExecutor's
                # reported success is the truth, just scoped to the one
                # app that could plausibly have changed. Runs off the
                # UI thread via page.run_task()/executor, same pattern
                # as every other blocking pipeline call in this module
                # (see progress_view.py's run_scan_async) — a single
                # winget call is fast but still real I/O that must
                # never freeze the render surface.
                async def worker() -> None:
                    loop = asyncio.get_event_loop()
                    updated_verdict = await loop.run_in_executor(
                        page.executor, run_single_app_scan, winget_id
                    )
                    if updated_verdict is not None:
                        patched = [
                            updated_verdict if v.comparison.winget_id == winget_id else v
                            for v in current_verdicts
                        ]
                        render_report(patched)
                    else:
                        # App no longer found (e.g. uninstalled as part
                        # of "updating") — drop its card rather than
                        # show stale data for an app that's gone.
                        patched = [v for v in current_verdicts if v.comparison.winget_id != winget_id]
                        render_report(patched)

                page.run_task(worker)

            def on_show_dismissed_toggled(e: ft.ControlEvent) -> None:
                show_dismissed_holder[0] = bool(e.control.value)
                render_report(current_verdicts)

            dismissed_count = sum(1 for v in current_verdicts if v.label == "Dismissed")
            visible_verdicts = (
                current_verdicts
                if show_dismissed_holder[0]
                else [v for v in current_verdicts if v.label != "Dismissed"]
            )

            filter_row = ft.Row(
                controls=[
                    ft.Switch(
                        value=show_dismissed_holder[0],
                        active_color=theme.ACCENT,
                        on_change=on_show_dismissed_toggled,
                    ),
                    ft.Text(
                        f"Show {dismissed_count} up-to-date app(s)"
                        if dismissed_count
                        else "No up-to-date apps to hide",
                        color=theme.TEXT_SECONDARY,
                        size=13,
                    ),
                ],
                spacing=8,
            )

            # If filtering hid every verdict (all apps are up to date),
            # build_report_view's own "no installed applications"
            # empty state would be misleading — that message means the
            # scan genuinely found nothing, not "everything's fine and
            # filtered out." Handled here, not inside
            # build_report_view, since only this caller knows which
            # case it is.
            if current_verdicts and not visible_verdicts:
                report_body: ft.Control = ft.Container(
                    padding=24,
                    content=ft.Text(
                        "All scanned apps are up to date — toggle above to show them.",
                        italic=True,
                        color=theme.TEXT_SECONDARY,
                    ),
                )
            else:
                report_body = build_report_view(
                    visible_verdicts,
                    description_length,
                    page=page,
                    on_action_finished=on_action_finished,
                )

            page.controls.clear()
            page.add(
                ft.Column(
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                    spacing=16,
                    controls=[
                        ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                        ft.Container(filter_row, padding=ft.Padding.only(left=20)),
                        report_body,
                    ],
                )
            )
            page.update()

        def on_complete(verdicts: list[Verdict]) -> None:
            render_report(verdicts)

        # ScanProgressView is still constructed in the silent case — its
        # on_log/on_progress callbacks are what run_scan_async uses to
        # safely hop scan-thread callbacks back onto the event loop (see
        # progress_view.py's module docstring for why calling
        # run_full_scan directly, blocking, on the UI thread is exactly
        # the frozen-render bug that module exists to avoid). Silent mode
        # just never adds the view's .control to the page, so the work
        # still happens the identical, safe way — only the display
        # differs.
        progress_view = ScanProgressView(page, "Scanning software...")
        page.controls.clear()
        if silent:
            page.add(
                ft.Column(
                    expand=True,
                    controls=[
                        ft.Container(
                            content=ft.Text("Scanning...", color=theme.TEXT_SECONDARY, size=14),
                            padding=30,
                        ),
                    ],
                )
            )
        else:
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

        run_scan_async(
            page,
            progress_view,
            SOFTWARE_STAGE_WEIGHTS,
            lambda reporter: run_full_scan(project_scanner_config=project_config_holder[0], progress=reporter),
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

        # Per the 2026-08-08 audit: on a real 152-driver machine, 100%
        # of driver verdicts are Dismissed today (NoOpDriverVersionSource
        # is the only source that exists — see DRIVER_SOURCING.md), so
        # the unfiltered driver report is currently pure noise for every
        # real user. Same hide-toggle pattern as the software report,
        # applied here too — defaults to hiding Dismissed, explicit
        # toggle to show them, never silently dropped from the
        # underlying data.
        driver_show_dismissed_holder = [False]

        def render_driver_report(current_verdicts: list[DriverVerdict]) -> None:
            def on_show_dismissed_toggled(e: ft.ControlEvent) -> None:
                driver_show_dismissed_holder[0] = bool(e.control.value)
                render_driver_report(current_verdicts)

            dismissed_count = sum(1 for v in current_verdicts if v.label == "Dismissed")
            visible_verdicts = (
                current_verdicts
                if driver_show_dismissed_holder[0]
                else [v for v in current_verdicts if v.label != "Dismissed"]
            )

            filter_row = ft.Row(
                controls=[
                    ft.Switch(
                        value=driver_show_dismissed_holder[0],
                        active_color=theme.ACCENT,
                        on_change=on_show_dismissed_toggled,
                    ),
                    ft.Text(
                        f"Show {dismissed_count} driver(s) with no update available"
                        if dismissed_count
                        else "No drivers to hide",
                        color=theme.TEXT_SECONDARY,
                        size=13,
                    ),
                ],
                spacing=8,
            )

            if current_verdicts and not visible_verdicts:
                report_body: ft.Control = ft.Container(
                    padding=24,
                    content=ft.Text(
                        "All scanned drivers have no update available — toggle above to show them.",
                        italic=True,
                        color=theme.TEXT_SECONDARY,
                    ),
                )
            else:
                report_body = build_driver_report_view(visible_verdicts)

            page.controls.clear()
            page.add(
                ft.Column(
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                    spacing=16,
                    controls=[
                        ft.Container(_back_button(show_home), padding=ft.Padding.only(left=20, top=16)),
                        ft.Container(filter_row, padding=ft.Padding.only(left=20)),
                        report_body,
                    ],
                )
            )
            page.update()

        def on_complete(verdicts: list[DriverVerdict]) -> None:
            render_driver_report(verdicts)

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
