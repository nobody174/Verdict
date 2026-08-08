#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Tests for verdict/ui/home_view.py's build_home_view — a real gap
found while wiring Startup Manager/About: no test file existed for
this module at all, and it turned out to contain a real latent bug
(page.open(SnackBar(...)) called a method that doesn't exist on this
pinned Flet version's Page class — removed along with its last caller
when Startup Manager/About became real features). These tests lock in
that every one of the five front-page buttons is wired to a real,
distinct callback — the exact class of bug (a button silently calling
a nonexistent method) this file didn't previously have any test
coverage against.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import flet as ft

from verdict.ui.home_view import build_home_view


class _FakePage:
    def __init__(self) -> None:
        self.overlay: list[ft.Control] = []

    def update(self) -> None:
        pass


def _find_all_containers(control: ft.Control) -> list[ft.Control]:
    found: list[ft.Control] = []
    if isinstance(control, ft.Container):
        found.append(control)
    for attr_name in ("controls", "content"):
        value = getattr(control, attr_name, None)
        if value is None:
            continue
        children = value if isinstance(value, list) else [value]
        for child in children:
            if isinstance(child, ft.Control):
                found.extend(_find_all_containers(child))
    return found


def _build(**overrides):
    callbacks = {
        "on_scan_software": MagicMock(),
        "on_scan_drivers": MagicMock(),
        "on_settings": MagicMock(),
        "on_startup_manager": MagicMock(),
        "on_about": MagicMock(),
    }
    callbacks.update(overrides)
    view = build_home_view(_FakePage(), **callbacks)
    return view, callbacks


def test_builds_without_raising() -> None:
    view, _ = _build()
    assert view is not None


def test_every_button_click_handler_is_the_callback_passed_in() -> None:
    """Locks in that on_startup_manager/on_about are actually wired to
    real buttons, not silently dropped or left pointing at a dead
    placeholder — the exact regression class this test file didn't
    exist to catch before."""
    view, callbacks = _build()
    containers = _find_all_containers(view)
    on_click_handlers = [c.on_click for c in containers if getattr(c, "on_click", None) is not None]

    assert callbacks["on_scan_software"] in on_click_handlers
    assert callbacks["on_scan_drivers"] in on_click_handlers
    assert callbacks["on_settings"] in on_click_handlers
    assert callbacks["on_startup_manager"] in on_click_handlers
    assert callbacks["on_about"] in on_click_handlers


def test_no_container_calls_a_nonexistent_page_method() -> None:
    """Direct regression test for the actual bug found: no click
    handler anywhere in this view should be a closure that calls
    page.open(...) — that method doesn't exist on this Flet version's
    Page class and would raise AttributeError the moment a user
    clicked the button."""
    view, _ = _build()
    containers = _find_all_containers(view)
    for container in containers:
        handler = getattr(container, "on_click", None)
        if handler is None:
            continue
        # Every handler in this view must be one of the 5 injected
        # callbacks (all MagicMocks) — never an inline closure that
        # might call an unverified Page method.
        assert isinstance(handler, MagicMock)


# Built with assistance from Claude Code by Anthropic.
