#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""QA / Adversarial Reviewer tests for the heuristic categorizer and its
persisted override store. Per UX_SPEC.md 3, the key behavior to lock in:
an unrecognized app must land in 'Uncategorized', never a wrong guess, and
a manual override must always win over the heuristic."""

from __future__ import annotations

import json

import pytest

from verdict.categorization.categorizer import categorize_app, guess_category
from verdict.categorization.overrides import CategoryOverrideStore, override_key
from verdict.models import InstalledApp


def _app(
    name: str,
    *,
    publisher: str | None = None,
    install_path: str | None = None,
    winget_id: str | None = None,
) -> InstalledApp:
    return InstalledApp(
        name=name,
        installed_version="1.0",
        install_path=install_path,
        winget_id=winget_id,
        publisher=publisher,
        registry_hive="HKLM64",
    )


class TestGuessCategory:
    def test_steam_path_is_games(self) -> None:
        app = _app("Cyberpunk 2077", install_path=r"C:\Program Files (x86)\Steam\steamapps\common\Cyberpunk 2077")
        assert guess_category(app) == "Games"

    def test_jetbrains_publisher_is_dev_tools(self) -> None:
        app = _app("PyCharm", publisher="JetBrains s.r.o.")
        assert guess_category(app) == "Development Tools"

    def test_ccleaner_is_utility(self) -> None:
        app = _app("CCleaner 7", publisher="Piriform Software Ltd")
        assert guess_category(app) == "Utilities"

    def test_libreoffice_is_productivity(self) -> None:
        app = _app("LibreOffice 26.2.5.2", publisher="The Document Foundation")
        assert guess_category(app) == "Productivity"

    def test_unrecognized_app_is_uncategorized_not_a_guess(self) -> None:
        """The core Trust Model requirement for this module: no signal
        means 'Uncategorized', never a fabricated low-confidence answer."""
        app = _app("Some Random Obscure Tool XYZ", publisher="Nobody Corp")
        assert guess_category(app) == "Uncategorized"

    def test_missing_publisher_and_path_does_not_crash(self) -> None:
        app = _app("Mystery App", publisher=None, install_path=None)
        assert guess_category(app) == "Uncategorized"

    def test_matching_is_case_insensitive(self) -> None:
        app = _app("some game", install_path=r"D:\STEAMAPPS\common\Something")
        assert guess_category(app) == "Games"


class TestCategoryOverrideStore:
    def test_missing_file_loads_as_empty(self, tmp_path) -> None:
        store = CategoryOverrideStore.load(tmp_path / "does_not_exist.json")
        assert len(store) == 0
        assert store.get("winget:Foo.Bar") is None

    def test_save_and_reload_round_trips(self, tmp_path) -> None:
        path = tmp_path / "overrides.json"
        store = CategoryOverrideStore({})
        store.set("winget:Foo.Bar", "Games")
        store.save(path)

        reloaded = CategoryOverrideStore.load(path)
        assert reloaded.get("winget:Foo.Bar") == "Games"

    def test_corrupted_json_fails_closed_to_empty(self, tmp_path) -> None:
        """A corrupted override file must never crash the app — it should
        behave as if no overrides exist, not raise."""
        path = tmp_path / "overrides.json"
        path.write_text("{not valid json", encoding="utf-8")
        store = CategoryOverrideStore.load(path)
        assert len(store) == 0

    def test_invalid_category_value_is_dropped_on_load(self, tmp_path) -> None:
        """A hand-edited or corrupted file containing a category value
        outside the fixed SoftwareCategory set must not be trusted as-is —
        dropping the bad entry is safer than propagating an invalid label
        into the UI."""
        path = tmp_path / "overrides.json"
        path.write_text(
            json.dumps({"winget:Foo.Bar": "NotARealCategory", "winget:Ok.App": "Games"}),
            encoding="utf-8",
        )
        store = CategoryOverrideStore.load(path)
        assert store.get("winget:Foo.Bar") is None
        assert store.get("winget:Ok.App") == "Games"

    def test_non_dict_json_fails_closed_to_empty(self, tmp_path) -> None:
        path = tmp_path / "overrides.json"
        path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
        store = CategoryOverrideStore.load(path)
        assert len(store) == 0


class TestOverrideKey:
    def test_prefers_winget_id_when_present(self) -> None:
        key = override_key(winget_id="Piriform.CCleaner", app_name="CCleaner 7")
        assert key == "winget:Piriform.CCleaner"

    def test_falls_back_to_normalized_name_when_no_winget_id(self) -> None:
        key = override_key(winget_id=None, app_name="  Some Odd App  ")
        assert key == "name:some odd app"


class TestCategorizeApp:
    def test_override_wins_over_heuristic(self) -> None:
        """The central behavior UX_SPEC.md 3 requires: a manual correction
        must always beat the heuristic guess, even when the heuristic
        would have confidently (and wrongly) classified the app."""
        app = _app(
            "Cyberpunk 2077",
            install_path=r"C:\Steam\steamapps\common\Cyberpunk 2077",
            winget_id="CDProjektRed.Cyberpunk2077",
        )
        # Heuristic alone would say Games.
        assert guess_category(app) == "Games"

        overrides = CategoryOverrideStore({})
        overrides.set(override_key(winget_id=app.winget_id, app_name=app.name), "Utilities")

        assert categorize_app(app, overrides) == "Utilities"

    def test_no_override_falls_back_to_heuristic(self) -> None:
        app = _app("PyCharm", publisher="JetBrains s.r.o.")
        overrides = CategoryOverrideStore({})
        assert categorize_app(app, overrides) == "Development Tools"


# Built with assistance from Claude Code by Anthropic.
