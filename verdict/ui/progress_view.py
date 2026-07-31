#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Live scan progress screen — terminal-style log + a 0-100% bar filling
green, per direct user request to see per-item scan detail instead of a
blank wait.

The actual scan (verdict/pipeline.py's run_full_scan/run_driver_scan)
runs via page.run_thread() — Flet's own executor-based mechanism for
running a handler as a background thread tied to the page's connection
(verified against this pinned Flet version's actual source; an earlier
draft of this module assumed a page.run_thread_safe() callback-marshaling
method that does not exist in this version — run_thread is the real,
correct primitive). page.update() is called directly from within that
thread's callbacks, which is exactly the pattern run_thread exists to
support.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

import flet as ft

from verdict.progress.reporter import ProgressReporter
from verdict.ui import theme

T = TypeVar("T")

_MAX_LOG_LINES = 500
"""Caps the terminal view's line count — per-item logging on a machine
with hundreds of apps/drivers could otherwise grow unbounded within a
single scan. Oldest lines are dropped first, since the most recent
activity is what a user watching the log actually cares about."""


class ScanProgressView:
    """Builds and owns the progress screen's Flet controls, and exposes
    on_log/on_progress callbacks suitable for ProgressReporter. Callers
    add the .control to the page, then run their scan (via run_scan_async
    below) passing a ProgressReporter built from this view's callbacks.
    """

    def __init__(self, page: ft.Page, title: str) -> None:
        self._page = page
        self._log_lines: list[str] = []

        self._log_view = ft.ListView(
            expand=True,
            spacing=2,
            auto_scroll=True,
        )
        self._progress_bar = ft.ProgressBar(
            value=0,
            bgcolor=theme.SURFACE,
            color=theme.STATUS_SAFE,
            bar_height=10,
            border_radius=6,
        )
        self._percent_text = ft.Text("0%", size=13, color=theme.TEXT_SECONDARY)

        self.control: ft.Control = ft.Container(
            bgcolor=theme.BACKGROUND,
            padding=30,
            expand=True,
            content=ft.Column(
                expand=True,
                spacing=16,
                controls=[
                    ft.Text(title, size=20, weight=ft.FontWeight.BOLD, color=theme.TEXT_PRIMARY),
                    ft.Row(
                        controls=[
                            ft.Container(content=self._progress_bar, expand=True),
                            self._percent_text,
                        ],
                        spacing=12,
                    ),
                    ft.Container(
                        expand=True,
                        bgcolor="#0B0F14",
                        border=ft.Border.all(1, theme.BORDER),
                        border_radius=8,
                        padding=12,
                        content=self._log_view,
                    ),
                ],
            ),
        )

    def on_log(self, message: str) -> None:
        """Called from within the page.run_thread()-launched scan worker
        — see run_scan_async below. Updates the page directly, which is
        the pattern run_thread exists to support."""
        self._log_lines.append(message)
        if len(self._log_lines) > _MAX_LOG_LINES:
            self._log_lines = self._log_lines[-_MAX_LOG_LINES:]
            self._log_view.controls.clear()
            self._log_view.controls.extend(
                ft.Text(line, size=12, color=theme.TEXT_SECONDARY, font_family="Consolas")
                for line in self._log_lines
            )
        else:
            self._log_view.controls.append(
                ft.Text(message, size=12, color=theme.TEXT_SECONDARY, font_family="Consolas")
            )
        self._page.update()

    def on_progress(self, percent: int) -> None:
        """Called from within the run_thread()-launched scan worker —
        see on_log's docstring."""
        self._progress_bar.value = percent / 100
        self._percent_text.value = f"{percent}%"
        self._page.update()


def run_scan_async(
    page: ft.Page,
    view: ScanProgressView,
    stage_weights: dict[str, int],
    scan_fn: Callable[[ProgressReporter], T],
    on_complete: Callable[[T], None],
) -> None:
    """Launches scan_fn via page.run_thread() — Flet's own mechanism for
    running a handler as a background thread tied to the page's
    connection — wiring a ProgressReporter (built from stage_weights) to
    view's callbacks, then calls on_complete(result) once the scan
    finishes. Both the progress callbacks and on_complete run inside that
    same run_thread-managed worker, which is the pattern run_thread
    exists to support (see module docstring for why an earlier draft's
    raw threading.Thread + a nonexistent run_thread_safe() was wrong).
    """

    def worker() -> None:
        reporter = ProgressReporter(
            stage_weights=stage_weights,
            on_log=view.on_log,
            on_progress=view.on_progress,
        )
        result = scan_fn(reporter)
        on_complete(result)

    page.run_thread(worker)


# Built with assistance from Claude Code by Anthropic.
