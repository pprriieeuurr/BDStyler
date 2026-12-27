"""Preferences: location, tolerant reading, recent projects, ffmpeg folder, language,
interface of 1.x, appearance, main color, title bar, what the burn window remembers, the step of
the grid.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from bdstyler.core.settings import (
    ACCENT_COLORS,
    APPEARANCES,
    DEFAULT_ACCENT,
    DEFAULT_APPEARANCE,
    DEFAULT_GRID_STEP,
    GRID_STEPS,
    LEGACY_INTERFACE,
    MODERN_INTERFACE,
    RECENT_LIMIT,
    Settings,
    SettingsStore,
    config_dir,
    forget_project,
    read_settings,
    remember_project,
    write_settings,
)


class TestLocation:
    @pytest.mark.parametrize(
        ("platform", "environ", "expected"),
        [
            (
                "win32",
                {"APPDATA": "C:/Users/u/AppData/Roaming"},
                "C:/Users/u/AppData/Roaming/BDStyler",
            ),
            ("linux", {"XDG_CONFIG_HOME": "/home/u/.config"}, "/home/u/.config/bdstyler"),
            ("win32", {"BDSTYLER_CONFIG_DIR": "D:/portable"}, "D:/portable"),
        ],
    )
    def test_config_dir_follows_the_system(
        self, platform: str, environ: dict[str, str], expected: str
    ) -> None:
        assert config_dir(environ, platform) == Path(expected)

    def test_macos_uses_application_support(self) -> None:
        assert config_dir({}, "darwin").parts[-3:] == ("Library", "Application Support", "BDStyler")


class TestReadWrite:
    def test_round_trip(self, tmp_path: Path) -> None:
        path = tmp_path / "config" / "settings.json"
        settings = Settings(
            tools_dir=tmp_path / "ffmpeg", language="en", recent_projects=[tmp_path / "p.bdstyler"]
        )
        write_settings(settings, path)
        assert read_settings(path) == settings
        assert [p.name for p in path.parent.iterdir()] == ["settings.json"]

    @pytest.mark.parametrize(
        "content",
        [
            b"",
            b"{ pas du json",
            b"\xff\xfe\x00",
            b"[1, 2]",
            b'{"format": "autre chose"}',
            b"[" * 200_000,  # nested without end
            b'{"version": ' + b"9" * 5000 + b"}",  # an integer that Python refuses to read
        ],
    )
    def test_an_unreadable_file_gives_the_defaults(self, tmp_path: Path, content: bytes) -> None:
        path = tmp_path / "settings.json"
        path.write_bytes(content)
        assert read_settings(path) == Settings()

    def test_a_missing_file_gives_the_defaults(self, tmp_path: Path) -> None:
        assert read_settings(tmp_path / "absent.json") == Settings()

    def test_invalid_entries_are_skipped(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        data = {
            "format": "bdstyler-settings",
            "tools_dir": 42,
            "language": ["en"],
            "recent_projects": ["", 7, str(tmp_path / "a.bdstyler"), None],
        }
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path) == Settings(recent_projects=[tmp_path / "a.bdstyler"])

    @pytest.mark.parametrize(("stored", "expected"), [(" en ", "en"), ("", None), (None, None)])
    def test_the_language_is_read_as_written(
        self, tmp_path: Path, stored: str | None, expected: str | None
    ) -> None:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "language": stored}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path).language == expected

    def test_a_file_without_language_follows_the_system(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"  # file written before the language could be set
        path.write_text('{"format": "bdstyler-settings", "version": 1}', encoding="utf-8")
        assert read_settings(path).language is None


class TestRecentProjects:
    def test_most_recent_first_without_duplicates(self, tmp_path: Path) -> None:
        settings = Settings()
        for name in ("a", "b", "a"):
            remember_project(settings, tmp_path / f"{name}.bdstyler")
        assert settings.recent_projects == [tmp_path / "a.bdstyler", tmp_path / "b.bdstyler"]

    def test_the_list_is_bounded(self, tmp_path: Path) -> None:
        settings = Settings()
        for number in range(RECENT_LIMIT + 3):
            remember_project(settings, tmp_path / f"{number}.bdstyler")
        assert len(settings.recent_projects) == RECENT_LIMIT
        assert settings.recent_projects[0] == tmp_path / f"{RECENT_LIMIT + 2}.bdstyler"

    @pytest.mark.skipif(sys.platform != "win32", reason="case ignored by Windows only")
    def test_case_is_ignored_where_the_system_ignores_it(self, tmp_path: Path) -> None:
        settings = Settings()
        remember_project(settings, tmp_path / "Projet.bdstyler")
        forget_project(settings, tmp_path / "PROJET.BDSTYLER")
        assert settings.recent_projects == []


class TestInterfaceOf1x:
    """BDStyler 2.0 has one interface, but 1.x installations share the preferences: the one they
    chose is read and written back.
    """

    def test_none_without_a_choice(self, tmp_path: Path) -> None:
        assert read_settings(tmp_path / "absent.json").interface is None

    @pytest.mark.parametrize("stored", [LEGACY_INTERFACE, MODERN_INTERFACE])
    def test_a_choice_is_read_and_written_back(self, tmp_path: Path, stored: str) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(interface=stored), path)
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_accent("green") is None  # any change saves the whole file
        assert read_settings(path).interface == stored

    @pytest.mark.parametrize("stored", ["ribbon", "", 1, ["legacy"], None])
    def test_an_unknown_interface_is_ignored(self, tmp_path: Path, stored: object) -> None:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "interface": stored}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path) == Settings()


class TestAccent:
    def test_blue_without_a_choice(self, tmp_path: Path) -> None:
        settings = read_settings(tmp_path / "absent.json")
        assert settings.accent is None
        assert settings.chosen_accent() == DEFAULT_ACCENT == "blue"

    @pytest.mark.parametrize("stored", [*ACCENT_COLORS, "#8040c0", "#ABCDEF"])
    def test_a_choice_is_read_back(self, tmp_path: Path, stored: str) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(accent=stored), path)
        assert read_settings(path).chosen_accent() == stored

    @pytest.mark.parametrize("stored", ["mauve", "#12345", "#1234567", "red;", 3, ["red"], None])
    def test_an_unknown_color_is_ignored(self, tmp_path: Path, stored: object) -> None:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "accent": stored}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path) == Settings()

    def test_the_store_writes_the_choice(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_accent("green") is None
        assert read_settings(path).accent == "green"
        assert store.set_accent(None) is None
        assert read_settings(path).accent is None

    def test_the_store_refuses_an_unknown_color(self, tmp_path: Path) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        with pytest.raises(ValueError):
            store.set_accent("mauve")
        assert store.settings.accent is None and list(tmp_path.iterdir()) == []


class TestAppearance:
    def test_the_system_s_without_a_choice(self, tmp_path: Path) -> None:
        settings = read_settings(tmp_path / "absent.json")
        assert settings.appearance is None
        assert settings.chosen_appearance() == DEFAULT_APPEARANCE == "system"
        assert APPEARANCES == ("dark", "light", "system")

    @pytest.mark.parametrize("stored", APPEARANCES)
    def test_a_choice_is_read_back(self, tmp_path: Path, stored: str) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(appearance=stored), path)
        assert read_settings(path).chosen_appearance() == stored
        assert json.loads(path.read_text(encoding="utf-8"))["appearance"] == stored

    @pytest.mark.parametrize("stored", ["sepia", "Light", "", 3, ["dark"], True, None])
    def test_an_unknown_appearance_is_ignored(self, tmp_path: Path, stored: object) -> None:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "appearance": stored}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path) == Settings()

    def test_the_store_writes_the_choice(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_appearance("light") is None
        assert read_settings(path).appearance == "light"
        assert store.set_appearance("system") is None
        assert read_settings(path).appearance == "system"
        assert store.set_appearance(None) is None  # the default again: the system's
        assert read_settings(path).chosen_appearance() == "system"

    def test_the_store_refuses_an_unknown_appearance(self, tmp_path: Path) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        with pytest.raises(ValueError):
            store.set_appearance("sepia")
        assert store.settings.appearance is None and list(tmp_path.iterdir()) == []

    def test_it_is_kept_beside_the_main_color(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        store.set_accent("green")
        store.set_appearance("light")
        assert read_settings(path) == Settings(accent="green", appearance="light")


class TestSystemTitleBar:
    def test_bdstyler_draws_it_without_a_choice(self, tmp_path: Path) -> None:
        assert read_settings(tmp_path / "absent.json").system_title_bar is False

    @pytest.mark.parametrize("stored", [True, False])
    def test_a_choice_is_read_back(self, tmp_path: Path, stored: bool) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(system_title_bar=stored), path)
        assert read_settings(path).system_title_bar is stored

    @pytest.mark.parametrize("stored", ["yes", "true", 1, 0, None, [True]])
    def test_what_is_not_a_boolean_is_ignored(self, tmp_path: Path, stored: object) -> None:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "system_title_bar": stored}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path) == Settings()

    def test_the_store_writes_the_choice_beside_that_of_1x(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(interface=LEGACY_INTERFACE), path)  # as 1.x left it
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_system_title_bar(True) is None
        settings = read_settings(path)
        assert settings.system_title_bar is True and settings.interface == LEGACY_INTERFACE


class TestBurnChoices:
    """The burner, the speed and the ejection of the last burn; the check of the disc is never
    remembered."""

    @staticmethod
    def stored(tmp_path: Path, **choices: object) -> Path:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "version": 1, **choices}
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_nothing_is_remembered_to_begin_with(self, tmp_path: Path) -> None:
        settings = read_settings(tmp_path / "absent.json")
        assert (settings.burn_drive, settings.burn_speed, settings.burn_eject) == (None, None, True)
        assert read_settings(self.stored(tmp_path)) == Settings()  # a file from before them

    def test_the_choices_are_written_and_read_back(self, tmp_path: Path) -> None:
        path = tmp_path / "config" / "settings.json"
        settings = Settings(burn_drive="D:", burn_speed=8992, burn_eject=False)
        write_settings(settings, path)
        assert read_settings(path) == settings
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["version"] == 1  # nothing in the file asks for a new version
        assert (data["burn_drive"], data["burn_speed"], data["burn_eject"]) == ("D:", 8992, False)

    def test_the_automatic_speed_and_no_drive_are_written_as_null(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert (data["burn_drive"], data["burn_speed"], data["burn_eject"]) == (None, None, True)

    @pytest.mark.parametrize("stored", ["D:", "/dev/sr0", "HL-DT-ST BD-RE BU40N"])
    def test_a_drive_is_read_as_written(self, tmp_path: Path, stored: str) -> None:
        assert read_settings(self.stored(tmp_path, burn_drive=stored)).burn_drive == stored

    def test_a_drive_is_read_without_the_spaces_around_it(self, tmp_path: Path) -> None:
        assert read_settings(self.stored(tmp_path, burn_drive="  D:  ")).burn_drive == "D:"

    @pytest.mark.parametrize("stored", [7, "", "   ", ["D:"], {"name": "D:"}, True, None])
    def test_a_drive_that_is_not_a_name_is_ignored(self, tmp_path: Path, stored: object) -> None:
        assert read_settings(self.stored(tmp_path, burn_drive=stored)).burn_drive is None

    @pytest.mark.parametrize("stored", [8992, 1, 26976, 1_000_000])
    def test_a_speed_is_read_as_written(self, tmp_path: Path, stored: int) -> None:
        assert read_settings(self.stored(tmp_path, burn_speed=stored)).burn_speed == stored

    @pytest.mark.parametrize(
        "stored", ["fast", "8992", 0, -5, True, False, 2.5, 8992.0, [8992], {"x": 1}, None]
    )
    def test_a_speed_that_is_not_one_is_ignored(self, tmp_path: Path, stored: object) -> None:
        assert read_settings(self.stored(tmp_path, burn_speed=stored)).burn_speed is None

    @pytest.mark.parametrize("stored", [True, False])
    def test_the_ejection_is_read_as_written(self, tmp_path: Path, stored: bool) -> None:
        assert read_settings(self.stored(tmp_path, burn_eject=stored)).burn_eject is stored

    @pytest.mark.parametrize("stored", ["yes", "false", 0, 1, None, [False], {}])
    def test_an_ejection_that_is_not_a_boolean_is_the_default_one(
        self, tmp_path: Path, stored: object
    ) -> None:
        assert read_settings(self.stored(tmp_path, burn_eject=stored)).burn_eject is True

    def test_what_is_invalid_leaves_the_other_preferences_alone(self, tmp_path: Path) -> None:
        path = self.stored(
            tmp_path,
            language="en",
            interface="legacy",
            accent="green",
            burn_drive=7,
            burn_speed="fast",
            burn_eject="yes",
        )
        assert read_settings(path) == Settings(language="en", interface="legacy", accent="green")

    def test_the_check_of_the_disc_is_not_remembered(self, tmp_path: Path) -> None:
        path = self.stored(tmp_path, burn_drive="D:", burn_verify=False)
        settings = read_settings(path)
        assert settings == Settings(burn_drive="D:")  # the unknown key is not read…
        write_settings(settings, path)
        assert "burn_verify" not in json.loads(path.read_text(encoding="utf-8"))  # …nor kept

    def test_the_store_writes_the_choices_and_a_new_store_finds_them(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_burn_choices("D:", 17984, False) is None
        reopened = SettingsStore(path, environ={"PATH": ""})
        settings = reopened.settings
        assert (settings.burn_drive, settings.burn_speed, settings.burn_eject) == (
            "D:",
            17984,
            False,
        )
        assert reopened.set_burn_choices(None, None, True) is None  # back to automatic
        assert read_settings(path) == Settings()

    def test_the_store_leaves_the_other_preferences_alone(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        store.set_language("de")
        store.set_accent("pink")
        store.set_burn_choices("/dev/sr0", None, True)
        assert read_settings(path) == Settings(language="de", accent="pink", burn_drive="/dev/sr0")
        store.set_language("fr")
        assert read_settings(path).burn_drive == "/dev/sr0"  # a later change keeps them

    def test_the_store_keeps_a_drive_without_the_spaces_around_it(self, tmp_path: Path) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        store.set_burn_choices("  D:  ", None, True)
        assert store.settings.burn_drive == "D:"
        store.set_burn_choices("   ", None, True)  # a drive that has no name is no drive
        assert store.settings.burn_drive is None

    @pytest.mark.parametrize("speed", [0, -1, True, 2.5, "fast"])
    def test_the_store_refuses_a_speed_that_is_not_one(self, tmp_path: Path, speed: object) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        with pytest.raises(ValueError):
            store.set_burn_choices("D:", speed, True)  # type: ignore[arg-type]
        assert store.settings == Settings() and list(tmp_path.iterdir()) == []

    def test_nothing_is_written_when_nothing_changes(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_burn_choices(None, None, True) is None  # the defaults: nothing to say
        assert not path.exists()
        store.set_burn_choices("D:", 8992, True)
        path.unlink()  # a second write would bring the file back
        assert store.set_burn_choices("D:", 8992, True) is None
        assert store.set_burn_choices(" D: ", 8992, True) is None
        assert not path.exists()
        store.set_burn_choices("D:", 8992, False)  # one thing changes: written
        assert read_settings(path).burn_eject is False

    def test_without_a_file_nothing_is_written(self, tmp_path: Path) -> None:
        store = SettingsStore(environ={"PATH": ""})
        assert store.set_burn_choices("D:", 8992, False) is None
        assert store.settings.burn_drive == "D:" and list(tmp_path.iterdir()) == []

    def test_a_write_failure_is_reported_and_the_choices_kept(self, tmp_path: Path) -> None:
        blocked = tmp_path / "settings.json"
        blocked.mkdir()  # a folder instead of the file: writing fails
        store = SettingsStore(blocked, environ={"PATH": ""})
        error = store.set_burn_choices("D:", 8992, False)
        assert error is not None and error.startswith("Préférences non enregistrées")
        settings = store.settings
        assert (settings.burn_drive, settings.burn_speed, settings.burn_eject) == (
            "D:",
            8992,
            False,
        )


class TestGridStep:
    """The step of the grid of the menu editor: one of four, ten until another is chosen."""

    @staticmethod
    def stored(tmp_path: Path, **choices: object) -> Path:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "version": 1, **choices}
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_the_steps_on_offer(self) -> None:
        assert GRID_STEPS == (5, 10, 20, 40) and DEFAULT_GRID_STEP == 10

    def test_ten_pixels_to_begin_with(self, tmp_path: Path) -> None:
        assert Settings().grid_step == 10
        assert read_settings(tmp_path / "absent.json").grid_step == 10
        assert read_settings(self.stored(tmp_path)) == Settings()  # a file from before it

    @pytest.mark.parametrize("step", GRID_STEPS)
    def test_a_step_is_written_and_read_back(self, tmp_path: Path, step: int) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(grid_step=step), path)
        assert json.loads(path.read_text(encoding="utf-8"))["grid_step"] == step
        assert read_settings(path).grid_step == step

    @pytest.mark.parametrize(
        "stored", [7, 0, -10, 15, 80, 10**9, "20", "", True, False, None, 20.0, 5.5, [20], {}]
    )
    def test_a_step_that_is_not_one_is_ignored(self, tmp_path: Path, stored: object) -> None:
        assert read_settings(self.stored(tmp_path, grid_step=stored)).grid_step == 10

    def test_what_is_invalid_leaves_the_other_preferences_alone(self, tmp_path: Path) -> None:
        path = self.stored(tmp_path, grid_step=7, language="de", accent="pink", burn_speed=17984)
        assert read_settings(path) == Settings(language="de", accent="pink", burn_speed=17984)

    def test_a_step_is_read_with_the_other_preferences(self, tmp_path: Path) -> None:
        path = self.stored(tmp_path, grid_step=40, language="de", burn_eject=False)
        assert read_settings(path) == Settings(language="de", burn_eject=False, grid_step=40)

    def test_the_store_writes_the_step_and_a_new_store_finds_it(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_grid_step(20) is None
        assert store.settings.grid_step == 20
        assert SettingsStore(path, environ={"PATH": ""}).settings.grid_step == 20

    def test_the_store_leaves_the_other_preferences_alone(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        store.set_language("de")
        store.set_grid_step(5)
        store.set_accent("pink")
        assert read_settings(path) == Settings(language="de", accent="pink", grid_step=5)

    @pytest.mark.parametrize("step", [7, 0, True, "20", None, 20.0])
    def test_the_store_refuses_a_step_that_is_not_one(self, tmp_path: Path, step: object) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        with pytest.raises(ValueError):
            store.set_grid_step(step)  # type: ignore[arg-type]
        assert store.settings.grid_step == 10 and list(tmp_path.iterdir()) == []

    def test_nothing_is_written_when_nothing_changes(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_grid_step(10) is None  # the default one: nothing to say
        assert not path.exists()
        store.set_grid_step(40)
        path.unlink()  # a second write would bring the file back
        assert store.set_grid_step(40) is None
        assert not path.exists()
        store.set_grid_step(5)  # a change: written
        assert read_settings(path).grid_step == 5

    def test_without_a_file_nothing_is_written(self, tmp_path: Path) -> None:
        store = SettingsStore(environ={"PATH": ""})
        assert store.set_grid_step(20) is None
        assert store.settings.grid_step == 20 and list(tmp_path.iterdir()) == []

    def test_a_write_failure_is_reported_and_the_step_kept(self, tmp_path: Path) -> None:
        blocked = tmp_path / "blocked"
        blocked.write_text("a file where a folder should be", encoding="utf-8")
        store = SettingsStore(blocked / "settings.json", environ={"PATH": ""})
        error = store.set_grid_step(20)
        assert error is not None and "settings.json" in error
        assert store.settings.grid_step == 20


class TestStore:
    def test_without_a_file_nothing_is_written(self, tmp_path: Path) -> None:
        store = SettingsStore(environ={"PATH": ""})
        assert store.remember(tmp_path / "p.bdstyler") is None
        assert store.settings.recent_projects == [tmp_path / "p.bdstyler"]
        assert list(tmp_path.iterdir()) == []

    def test_each_change_is_written(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        store.remember(tmp_path / "p.bdstyler")
        assert read_settings(path).recent_projects == [tmp_path / "p.bdstyler"]
        store.clear_recent()
        assert read_settings(path).recent_projects == []

    def test_the_tools_folder_goes_first_in_the_path(self, tmp_path: Path) -> None:
        environ = {"PATH": os.pathsep.join(["A", "B"])}
        store = SettingsStore(tmp_path / "settings.json", environ=environ)
        assert store.set_tools_dir(tmp_path / "ffmpeg") is None
        assert environ["PATH"].split(os.pathsep) == [str(tmp_path / "ffmpeg"), "A", "B"]
        reopened = SettingsStore(tmp_path / "settings.json", environ={"PATH": "C"})
        assert reopened.settings.tools_dir == tmp_path / "ffmpeg"
        store.set_tools_dir(None)
        assert environ["PATH"].split(os.pathsep) == ["A", "B"]

    def test_the_language_is_written(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_language("en") is None
        assert read_settings(path).language == "en"
        store.set_language(None)
        assert read_settings(path).language is None

    def test_a_write_failure_is_reported_and_the_change_kept(self, tmp_path: Path) -> None:
        blocked = tmp_path / "settings.json"
        blocked.mkdir()  # a folder instead of the file: writing fails
        environ = {"PATH": "A"}
        store = SettingsStore(blocked, environ=environ)
        error = store.set_tools_dir(tmp_path / "ffmpeg")
        assert error is not None and error.startswith("Préférences non enregistrées")
        assert environ["PATH"].split(os.pathsep)[0] == str(tmp_path / "ffmpeg")


class TestOutputChoices:
    """The folder chosen for the compiled discs, and "Create an ISO image"."""

    def test_nothing_is_chosen_to_begin_with(self, tmp_path: Path) -> None:
        settings = read_settings(tmp_path / "absent.json")
        assert (settings.output_dir, settings.compile_iso) == (None, True)

    def test_the_choices_are_written_and_read_back(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(output_dir=tmp_path / "discs", compile_iso=False), path)
        settings = read_settings(path)
        assert (settings.output_dir, settings.compile_iso) == (tmp_path / "discs", False)

    @pytest.mark.parametrize(
        ("folder", "iso"), [("discs", "no"), ("", 0), (12, None), (["x"], [False])]
    )
    def test_what_makes_no_sense_is_ignored(
        self, tmp_path: Path, folder: object, iso: object
    ) -> None:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "output_dir": folder, "compile_iso": iso}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path) == Settings()

    def test_the_store_keeps_them(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_output_dir(tmp_path) is None
        assert store.set_compile_iso(False) is None
        assert read_settings(path) == Settings(output_dir=tmp_path, compile_iso=False)
        with pytest.raises(ValueError):
            store.set_output_dir(Path("discs"))  # would mean another folder at each run
        assert store.set_output_dir(None) is None
        assert read_settings(path).output_dir is None

    def test_nothing_is_written_when_nothing_changes(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_output_dir(None) is None and store.set_compile_iso(True) is None
        assert not path.exists()


class TestNamesList:
    """The list of names that a project made from a template takes (issue 42)."""

    def test_nothing_is_chosen_to_begin_with(self, tmp_path: Path) -> None:
        settings = read_settings(tmp_path / "absent.json")
        assert (settings.names_file, settings.use_names_file) == (None, False)

    @pytest.mark.parametrize(("path", "use"), [("noms.txt", True), ("", "yes"), (3, 1)])
    def test_what_makes_no_sense_is_ignored(
        self, tmp_path: Path, path: object, use: object
    ) -> None:
        file = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "names_file": path, "use_names_file": use}
        file.write_text(json.dumps(data), encoding="utf-8")
        read = read_settings(file)
        assert read.names_file is None
        assert read.use_names_file is (use is True)

    def test_the_store_keeps_it(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_names_file(None, False) is None
        assert not path.exists()  # nothing changes, nothing is written
        assert store.set_names_file(tmp_path / "noms.txt", True) is None
        settings = read_settings(path)
        assert (settings.names_file, settings.use_names_file) == (tmp_path / "noms.txt", True)
        with pytest.raises(ValueError):
            store.set_names_file(Path("noms.txt"), True)
        assert store.set_names_file(None, True) is None
        settings = read_settings(path)
        assert (settings.names_file, settings.use_names_file) == (None, False)
