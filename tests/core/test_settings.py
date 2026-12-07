"""Preferences: location, tolerant reading, recent projects, ffmpeg folder, language,
interface and its main color.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from bdstyler.core.settings import (
    ACCENT_COLORS,
    DEFAULT_ACCENT,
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


class TestInterface:
    def test_the_modern_interface_without_a_choice(self, tmp_path: Path) -> None:
        settings = read_settings(tmp_path / "absent.json")
        assert settings.interface is None
        assert settings.chosen_interface() == MODERN_INTERFACE

    @pytest.mark.parametrize("stored", [LEGACY_INTERFACE, MODERN_INTERFACE])
    def test_a_choice_is_read_back(self, tmp_path: Path, stored: str) -> None:
        path = tmp_path / "settings.json"
        write_settings(Settings(interface=stored), path)
        assert read_settings(path).chosen_interface() == stored

    @pytest.mark.parametrize("stored", ["ribbon", "", 1, ["legacy"], None])
    def test_an_unknown_interface_is_ignored(self, tmp_path: Path, stored: object) -> None:
        path = tmp_path / "settings.json"
        data = {"format": "bdstyler-settings", "interface": stored}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert read_settings(path) == Settings()

    def test_the_store_writes_the_choice(self, tmp_path: Path) -> None:
        path = tmp_path / "settings.json"
        store = SettingsStore(path, environ={"PATH": ""})
        assert store.set_interface(LEGACY_INTERFACE) is None
        assert read_settings(path).interface == LEGACY_INTERFACE

    def test_the_store_refuses_an_unknown_interface(self, tmp_path: Path) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        with pytest.raises(ValueError):
            store.set_interface("ribbon")
        assert store.settings.interface is None and list(tmp_path.iterdir()) == []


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
