#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Phase 3 Act UI — the confirmation dialog + result display for a
single software update action. PHASE3_WRITE_PATH_DESIGN.md Section 4
(flow) and Section 9 (Security sign-off, 2026-08-08).

This is the first UI in this codebase that can genuinely modify the
user's system. Everything here follows the approved flow exactly:
per-item only (no bulk affordance exists anywhere in this module), the
exact command shown verbatim before it runs, explicit confirmation,
and an honest success/failure result — a failed update is never shown
as if it succeeded, and winget's own output is always visible, never
replaced with a generic message (the Section 9 sign-off's explicit
requirement for exactly this reason).

A real `winget upgrade` call can legitimately take a long time (up to
RealActionExecutor's own 600s timeout) — run via page.run_task(), same
async-safe pattern as verdict/ui/progress_view.py's run_scan_async, so
the confirmed action never freezes the desktop window's render surface
while it's running (the exact bug that module's own docstring
describes at length from an earlier session).
"""

from __future__ import annotations

import asyncio

import flet as ft

from verdict.act.action_executor import RealActionExecutor
from verdict.act.confirmation_flow import NotAnUpdateCandidateError, build_action_for_verdict
from verdict.act.models import ActionResult, MalformedWingetIdError
from verdict.models import Verdict
from verdict.ui import theme


def is_update_offerable(verdict: Verdict) -> bool:
    """True only for verdicts where build_action_for_verdict would
    succeed — used by report_view.py to decide whether to render a
    'Review update' button at all, so a Hold/Dismissed card, or a
    winget-id-less Safe-to-Update edge case, never shows a button that
    would immediately raise if clicked. MalformedWingetIdError (added
    2026-08-08, Security Auditor finding) is treated the same as "not
    offerable" — a defensively-rejected winget_id should never show a
    button either, same fail-closed contract."""
    try:
        build_action_for_verdict(verdict)
    except (NotAnUpdateCandidateError, MalformedWingetIdError):
        return False
    return True


def _running_dialog() -> ft.AlertDialog:
    return ft.AlertDialog(
        modal=True,
        title=ft.Text("Updating…"),
        content=ft.Row(
            controls=[
                ft.ProgressRing(width=20, height=20, stroke_width=2),
                ft.Text("Running winget upgrade — this can take a few minutes."),
            ],
            spacing=12,
        ),
    )


def _result_dialog(result: ActionResult, *, on_close) -> ft.AlertDialog:
    status_text = "Update succeeded" if result.succeeded else "Update failed"
    status_color = theme.STATUS_SAFE if result.succeeded else theme.STATUS_HOLD

    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            controls=[
                ft.Icon(
                    ft.Icons.CHECK_CIRCLE if result.succeeded else ft.Icons.ERROR,
                    color=status_color,
                ),
                ft.Text(status_text, color=status_color, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Column(
            tight=True,
            controls=[
                ft.Text(f"Exit code: {result.exit_code if result.exit_code is not None else '(none)'}", size=12),
                ft.Container(height=8),
                ft.Text("winget output:", size=12, weight=ft.FontWeight.BOLD),
                ft.Container(
                    bgcolor="#0B0F14",
                    border=ft.Border.all(1, theme.BORDER),
                    border_radius=6,
                    padding=10,
                    content=ft.Text(
                        result.output or "(no output)",
                        size=11,
                        font_family="Consolas",
                        selectable=True,
                    ),
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
            width=440,
            height=260,
        ),
        actions=[ft.Button("Close", on_click=on_close)],
    )


def request_update(page: ft.Page, verdict: Verdict, *, on_finished) -> None:
    """Entry point used by report_view.py's card action button. Shows
    the Section 4 confirmation dialog for exactly this one verdict;
    if confirmed, runs RealActionExecutor asynchronously and then shows
    an honest result dialog.

    on_finished(winget_id: str | None) is called once the whole flow
    ends. winget_id is the app's real winget_id if a real update was
    actually attempted (regardless of success/failure — a failed
    attempt can still have changed something worth re-checking), or
    None if the user cancelled before anything ran. Per direct user
    feedback (2026-08-08): re-running the ENTIRE scan just to confirm
    one app's update was too slow/disruptive — the caller uses this
    winget_id to re-verify only that one app
    (verdict.pipeline.run_single_app_scan) instead.

    Never called for a Hold/Dismissed verdict or one without a real
    command to build — see is_update_offerable, which report_view.py
    is expected to check before ever rendering a button that calls
    this.
    """
    try:
        action = build_action_for_verdict(verdict)
    except (NotAnUpdateCandidateError, MalformedWingetIdError):
        # Defensive: report_view.py is expected to have already
        # checked is_update_offerable before rendering the button that
        # reaches here, but this function must never assume that
        # invariant holds — same "independently verify, don't trust
        # the caller" discipline as confirmation_flow.py itself.
        # MalformedWingetIdError (2026-08-08, Security Auditor finding)
        # gets the same fail-closed treatment as any other reason an
        # action can't be built.
        on_finished(None)
        return

    def on_cancel(_: ft.ControlEvent) -> None:
        page.pop_dialog()
        on_finished(None)

    def on_confirm(_: ft.ControlEvent) -> None:
        page.pop_dialog()
        page.show_dialog(_running_dialog())
        page.update()
        _run_update_async(page, action, on_finished)

    # Added 2026-08-08 (hardening gauntlet, Project Reviewer finding):
    # PHASE3_WRITE_PATH_DESIGN.md Section 4's approved flow (the exact
    # flow Section 9's Security sign-off references) specifies an
    # "explicit checkbox: 'I understand this will modify my system'"
    # — this was missing from the original implementation, a real gap
    # between the approved design and what shipped. confirm_button
    # starts disabled and only enables once the checkbox is checked,
    # so clicking Confirm always requires the explicit acknowledgment
    # gesture the sign-off called for, not just a single click.
    confirm_button = ft.Button("Confirm update", on_click=on_confirm, disabled=True)

    def on_acknowledgment_changed(e: ft.ControlEvent) -> None:
        confirm_button.disabled = not bool(e.control.value)
        # page.update(), not confirm_button.update() — matches this
        # codebase's established pattern elsewhere (startup_view.py)
        # and, confirmed via a real test failure during the hardening
        # gauntlet, is also the more robust call: a single control's
        # own .update() requires it to already be attached to a live
        # page tree, which isn't guaranteed at the exact moment this
        # handler fires from a dialog that may not be fully mounted
        # yet in every Flet control-tree shape.
        page.update()

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Review update"),
        content=ft.Column(
            tight=True,
            controls=[
                ft.Text(f"{action.target_name}: {action.installed_version} → {action.target_version}"),
                ft.Container(height=8),
                ft.Text("This will run:", size=12, weight=ft.FontWeight.BOLD),
                ft.Container(
                    bgcolor="#0B0F14",
                    border=ft.Border.all(1, theme.BORDER),
                    border_radius=6,
                    padding=10,
                    content=ft.Text(action.command_preview, size=12, font_family="Consolas", selectable=True),
                ),
                ft.Container(height=8),
                ft.Text(
                    "This will modify your system. Verdict does not automatically "
                    "roll back a software update — see the version shown above if "
                    "you need to reinstall it manually.",
                    size=11,
                    italic=True,
                    color=theme.TEXT_SECONDARY,
                ),
                ft.Container(height=8),
                ft.Checkbox(
                    label="I understand this will modify my system",
                    value=False,
                    on_change=on_acknowledgment_changed,
                ),
            ],
            width=420,
        ),
        actions=[
            ft.TextButton("Cancel", on_click=on_cancel),
            confirm_button,
        ],
    )
    page.show_dialog(dialog)


def _run_update_async(page: ft.Page, action, on_finished) -> None:
    async def worker() -> None:
        loop = asyncio.get_event_loop()
        executor = RealActionExecutor()
        result = await loop.run_in_executor(page.executor, executor.execute, action)

        page.pop_dialog()  # dismiss the "Updating…" dialog

        def on_close(_: ft.ControlEvent) -> None:
            page.pop_dialog()
            on_finished(action.winget_id)

        page.show_dialog(_result_dialog(result, on_close=on_close))
        page.update()

    page.run_task(worker)


# Built with assistance from Claude Code by Anthropic.
