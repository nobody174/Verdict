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
        display_icon=None,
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


class TestExpandedMarkersFromRealMachineQA:
    """Uses the exact real DisplayName/Publisher strings captured from a
    real 233-app scan during manual QA (2026-08-07) — real data, not
    synthetic examples, since the whole point of this pass was closing
    gaps found on an actual machine. 104/233 apps landed in
    'Uncategorized' before this pass; these assertions lock in the fix
    for the well-known/high-confidence subset of that gap."""

    def test_discord_is_productivity(self) -> None:
        assert guess_category(_app("Discord", publisher="Discord Inc.")) == "Productivity"

    def test_gimp_is_utility(self) -> None:
        assert guess_category(_app("GIMP 3.2.4", publisher="The GIMP Team")) == "Utilities"

    def test_powershell_is_dev_tools(self) -> None:
        assert guess_category(_app("PowerShell 7-x64", publisher="Microsoft Corporation")) == "Development Tools"

    def test_diablo_iv_is_games(self) -> None:
        assert guess_category(_app("Diablo IV", publisher="Blizzard Entertainment")) == "Games"

    def test_baldurs_gate_3_is_games(self) -> None:
        assert guess_category(_app("Baldur's Gate 3", publisher="Larian Studios")) == "Games"

    def test_roblox_player_is_games(self) -> None:
        assert guess_category(_app("Roblox Player for Vartd", publisher="Roblox Corporation")) == "Games"

    def test_minecraft_launcher_is_games(self) -> None:
        assert guess_category(_app("Minecraft Launcher", publisher="Mojang")) == "Games"

    def test_java_jdk_is_dev_tools_not_runtime(self) -> None:
        """'Java(TM) SE Development Kit' has no space after 'Java', so it
        must not accidentally match the pre-existing 'java ' runtime
        marker — a JDK is a development toolchain, distinct from a bare
        JRE runtime."""
        app = _app("Java(TM) SE Development Kit 20.0.2 (64-bit)", publisher="Oracle Corporation")
        assert guess_category(app) == "Development Tools"

    def test_java_runtime_update_is_still_a_utility_runtime(self) -> None:
        """Regression: the pre-existing 'java ' runtime marker must keep
        working for actual runtime entries, unaffected by the new JDK
        marker."""
        app = _app("Java 8 Update 501 (64-bit)", publisher="Oracle Corporation")
        assert guess_category(app) == "Utilities"

    def test_ollama_is_dev_tools(self) -> None:
        assert guess_category(_app("Ollama version 0.20.4", publisher="Ollama")) == "Development Tools"

    def test_godot_engine_is_dev_tools(self) -> None:
        assert guess_category(_app("Godot Engine", publisher="Godot Engine")) == "Development Tools"


class TestSystemComponentsCategory:
    """New category added 2026-08-07 after manual QA found ~35+ vendor
    hardware/driver background entries force-fit into Utilities (NVIDIA
    alone contributed ~18: containers, telemetry, ShadowPlay, PhysX,
    etc.). Distinct from Utilities: background plumbing a user never
    opens directly, not a tool like CCleaner a user deliberately
    launches."""

    def test_nvidia_container_is_system_component(self) -> None:
        assert guess_category(_app("NVIDIA Container", publisher="NVIDIA Corporation")) == "System Components"

    def test_nvidia_app_is_system_component(self) -> None:
        assert guess_category(_app("NVIDIA App 11.0.7.247", publisher="NVIDIA Corporation")) == "System Components"

    def test_amd_chipset_software_is_system_component(self) -> None:
        assert (
            guess_category(_app("AMD Chipset Software", publisher="Advanced Micro Devices, Inc."))
            == "System Components"
        )

    def test_realtek_audio_driver_is_system_component(self) -> None:
        assert (
            guess_category(_app("Realtek Audio Driver", publisher="Realtek Semiconductor Corp."))
            == "System Components"
        )

    def test_ene_hal_is_system_component(self) -> None:
        assert guess_category(_app("ENE RGB HAL", publisher="Ene Tech.")) == "System Components"

    def test_phison_hal_is_system_component(self) -> None:
        assert guess_category(_app("PHISON HAL", publisher="PHISON Electronics Corp.")) == "System Components"

    def test_asus_hal_with_service_word_is_system_component(self) -> None:
        """ASUS is an ambiguous publisher (could plausibly ship a real
        user-facing app) — must be paired with a service-oriented word,
        not matched on publisher name alone."""
        assert guess_category(_app("ASUS Keyboard HAL", publisher="ASUSTek COMPUTER INC.")) == "System Components"

    def test_asus_rog_live_service_is_system_component(self) -> None:
        assert guess_category(_app("ROG Live Service", publisher="ASUSTek COMPUTER INC.")) == "System Components"

    def test_asus_glckio2_driver_is_system_component(self) -> None:
        assert guess_category(_app("ASUS GLCKIO2 Driver", publisher="ASUSTeK Computer Inc.")) == "System Components"

    def test_corsair_icue_is_system_component(self) -> None:
        assert guess_category(_app("Corsair iCUE5 Software", publisher="Corsair")) == "System Components"

    def test_corsair_device_control_service_is_system_component(self) -> None:
        assert (
            guess_category(_app("Corsair Device Control Service", publisher="Corsair"))
            == "System Components"
        )

    def test_ambiguous_publisher_without_service_word_does_not_match(self) -> None:
        """The whole point of the ambiguous-publisher list: an ASUS
        entry with no background/service-oriented word in its name must
        NOT be swept into System Components on publisher name alone — a
        real user-facing ASUS app is plausible and deserves its own
        (possibly Uncategorized, honestly) classification."""
        app = _app("Some Hypothetical ASUS Creative App", publisher="ASUSTek COMPUTER INC.")
        assert guess_category(app) != "System Components"


class TestGenuinelyAmbiguousEntriesStayUncategorized:
    """Locks in that this pass didn't overcorrect into guessing — these
    are real entries from the same machine scan that were deliberately
    NOT added to any marker list, since a wrong guess is worse than an
    honest 'don't know' (this project's core Trust Model principle)."""

    def test_robotic_mower_upgrade_stays_uncategorized(self) -> None:
        app = _app("Robotic Mower Upgrade", publisher="Husqvarna Group")
        assert guess_category(app) == "Uncategorized"

    def test_scanner_driver_stays_uncategorized(self) -> None:
        """Deliberately not classified as System Components in this pass
        — plausible fit, but not confirmed, so left honest per the plan's
        own explicit scoping note rather than guessed."""
        app = _app("ScannerDriver", publisher="Oki Data Corporation")
        assert guess_category(app) == "Uncategorized"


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

    def test_system_components_override_round_trips(self, tmp_path) -> None:
        """Regression: _VALID_CATEGORIES previously fell out of sync with
        SoftwareCategory when 'System Components' was added — a user
        manually overriding an app to that category would silently lose
        the override on the very next load (saved to disk fine, then
        rejected as 'invalid' on reload). Caught by manual inspection
        while touching this file for unrelated work, not by any existing
        test — this locks in the fix and guards against the same class
        of drift the next time SoftwareCategory gains a value."""
        path = tmp_path / "overrides.json"
        store = CategoryOverrideStore({})
        store.set("winget:Nvidia.App", "System Components")
        store.save(path)

        reloaded = CategoryOverrideStore.load(path)
        assert reloaded.get("winget:Nvidia.App") == "System Components"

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
