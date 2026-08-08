#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

import asyncio

import flet as ft

from verdict.ui.about_view import _read_version, build_about_view


class _FakePage:
    def __init__(self) -> None:
        self.services: list[ft.Control] = []


def _flatten_text(control: ft.Control) -> str:
    chunks: list[str] = []
    if isinstance(control, ft.Text) and control.value:
        chunks.append(control.value)
    for attr_name in ("controls", "content"):
        value = getattr(control, attr_name, None)
        if value is None:
            continue
        children = value if isinstance(value, list) else [value]
        for child in children:
            if isinstance(child, ft.Control):
                chunks.append(_flatten_text(child))
    return " ".join(chunks)


def test_reads_real_installed_package_version() -> None:
    """Locks in that this reads verdict's own installed package
    metadata (importlib.metadata) rather than a hardcoded/duplicated
    version string, or a direct pyproject.toml file read that would
    break inside a packaged/frozen build (confirmed real risk during
    Phase 4 packaging research — see about_view.py's module
    docstring)."""
    version = _read_version()
    assert version != "unknown"
    assert version[0].isdigit()


def test_missing_package_metadata_fails_closed_to_unknown(monkeypatch) -> None:
    from importlib import metadata as importlib_metadata

    def _raise(*args, **kwargs):
        raise importlib_metadata.PackageNotFoundError()

    monkeypatch.setattr(importlib_metadata, "version", _raise)
    from verdict.ui.about_view import _read_version as read_version_again

    assert read_version_again() == "unknown"


def test_build_about_view_shows_version_and_author() -> None:
    text = _flatten_text(build_about_view(_FakePage()))
    assert "Version" in text
    assert "nobody174" in text


def test_build_about_view_shows_license_notice() -> None:
    text = _flatten_text(build_about_view(_FakePage()))
    assert "2026" in text
    assert "rights reserved" in text.lower()


def _find_containers(control: ft.Control) -> list[ft.Control]:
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
                found.extend(_find_containers(child))
    return found


def test_url_launcher_service_is_registered_on_the_page() -> None:
    """ft.UrlLauncher is a Service in this Flet version (same
    registration requirement as ft.FilePicker, see
    settings_view.py's fix) — must be appended to page.services, not
    left unregistered."""
    page = _FakePage()
    build_about_view(page)

    launchers = [s for s in page.services if isinstance(s, ft.UrlLauncher)]
    assert len(launchers) == 1


def test_github_link_click_launches_the_real_url(monkeypatch) -> None:
    """Regression test for TWO real, sequential bugs found via manual
    QA (2026-08-08): the links didn't work at all, twice. First fix
    (ink=True on the Container) was necessary but not sufficient — the
    real remaining bug was that page.launch_url is a genuinely async
    method (confirmed via its __wrapped__ function; the @deprecated
    decorator masks this from a naive inspect check), and the original
    on_click called it synchronously, creating and discarding a
    coroutine without ever awaiting it. Also deprecated in favor of
    UrlLauncher — fixed to use that Service directly, with an async
    on_click that's actually run (not just called and its return value
    ignored) here, so this test could not pass the same way the
    original broken code's naive sync test did."""
    launched: list[str] = []

    async def fake_launch_url(self, url, **kwargs):
        launched.append(url)

    monkeypatch.setattr(ft.UrlLauncher, "launch_url", fake_launch_url)

    page = _FakePage()
    view = build_about_view(page)

    clickable_containers = [c for c in _find_containers(view) if getattr(c, "on_click", None) is not None]
    assert len(clickable_containers) == 2  # GitHub + Patreon

    for container in clickable_containers:
        assert container.ink is True
        asyncio.run(container.on_click(None))

    assert "https://github.com/nobody174/Verdict" in launched
    assert "https://www.patreon.com/c/Nobody174" in launched


# Built with assistance from Claude Code by Anthropic.
