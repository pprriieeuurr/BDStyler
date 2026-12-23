"""Burning a disc image: which tool of the system, its command, its environment, its start.

No drive is needed and no burning tool is ever started: the search of the programs and their
start are replaced. The only program really started is Python itself, to see that a tool lives
its own life with the environment it is given.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from bdstyler.burn import system_tool as burner
from bdstyler.burn.system_tool import (
    BurnError,
    BurnTool,
    burn_command,
    find_burn_tool,
    missing_tool_hint,
    restore_library_path,
    restore_qt_paths,
    start_burn,
    system_environment,
    terminal_script,
)

#: The real start of a program, before the fixture that forbids it to the tests replaces it.
REAL_SPAWN = burner._spawn

posix_only = pytest.mark.skipif(os.name != "posix", reason="a shell script: POSIX only")


def programs(*names: str) -> burner.Which:
    """A PATH that holds these programs, in ``/usr/bin``."""
    return lambda name: f"/usr/bin/{name}" if name in names else None


class Spawned:
    """Stands for the start of a program: remembers what it was asked."""

    def __init__(self, error: OSError | None = None) -> None:
        self.calls: list[tuple[list[str], dict[str, str]]] = []
        self._error = error

    def __call__(self, command: Sequence[str], environ: Mapping[str, str]) -> None:
        if self._error is not None:
            raise self._error
        self.calls.append((list(command), dict(environ)))


@pytest.fixture
def image(tmp_path: Path) -> Path:
    path = tmp_path / "Mon disque.iso"
    path.write_bytes(bytes(2048))
    return path


TOOL = BurnTool("Graveur d'essai", Path("graveur"), ("--image={image}",))


class TestFindOnWindows:
    def test_the_disc_image_burner_of_windows(self, tmp_path: Path) -> None:
        program = tmp_path / "System32" / "isoburn.exe"
        program.parent.mkdir()
        program.write_bytes(b"MZ")
        tool = find_burn_tool(platform="win32", environ={"SystemRoot": str(tmp_path)})
        assert tool is not None
        assert (tool.name, tool.program) == ("Graveur d'image disque Windows", program)
        # the window of the tool asks for the drive and waits for "Burn": never /Q
        assert burn_command(tool, Path("D:/disques/film.iso")) == [
            str(program),
            str(Path("D:/disques/film.iso")),
        ]
        assert not tool.starts_at_once and tool.terminal is None
        assert "Vérifier le disque après la gravure" in tool.advice

    def test_a_windows_without_it(self, tmp_path: Path) -> None:
        assert find_burn_tool(platform="win32", environ={"SystemRoot": str(tmp_path)}) is None

    @pytest.mark.skipif(sys.platform != "win32", reason="the tool of Windows itself")
    def test_the_one_of_this_machine_is_a_program_of_the_system(self) -> None:
        tool = find_burn_tool()
        if tool is not None:  # a Windows Server without the desktop tools has none
            assert tool.program.is_file() and tool.program.name.lower() == "isoburn.exe"


class TestFindOnLinux:
    @pytest.mark.parametrize(
        ("desktop", "name"),
        [
            ("ubuntu:GNOME", "Brasero"),
            ("KDE", "K3b"),
            ("XFCE", "Xfburn"),
            ("xfce", "Xfburn"),
            ("X-Cinnamon", "Brasero"),  # no tool of its own: the first of the list
            ("", "Brasero"),
        ],
    )
    def test_the_tool_of_the_desktop_first(self, desktop: str, name: str) -> None:
        tool = find_burn_tool(
            platform="linux",
            environ={"XDG_CURRENT_DESKTOP": desktop},
            which=programs("brasero", "k3b", "xfburn"),
        )
        assert tool is not None and tool.name == name

    @pytest.mark.parametrize(
        ("installed", "command"),
        [
            ("brasero", ["/usr/bin/brasero", "--image=/films/Mon disque.iso"]),
            ("k3b", ["/usr/bin/k3b", "--image", "/films/Mon disque.iso"]),
            ("xfburn", ["/usr/bin/xfburn", "--burn-image=/films/Mon disque.iso"]),
        ],
    )
    def test_each_one_opens_its_dialog_on_the_image(
        self, installed: str, command: list[str]
    ) -> None:
        # the desktop is KDE: its tool is only preferred when it is installed
        tool = find_burn_tool(
            platform="linux", environ={"XDG_CURRENT_DESKTOP": "KDE"}, which=programs(installed)
        )
        assert tool is not None
        image = Path("/films/Mon disque.iso")  # written the way of the system that runs the test
        expected = [
            str(Path(command[0])),
            *(part.replace(image.as_posix(), str(image)) for part in command[1:]),
        ]
        assert burn_command(tool, image) == expected
        assert not tool.starts_at_once and tool.terminal is None

    def test_none_installed(self) -> None:
        assert find_burn_tool(platform="linux", environ={}, which=programs()) is None
        assert "Brasero, K3b ou Xfburn" in missing_tool_hint("linux")


class TestFindElsewhere:
    def test_macos_burns_with_hdiutil_in_a_terminal(self) -> None:
        tool = find_burn_tool(platform="darwin", environ={}, which=programs("hdiutil", "open"))
        assert tool is not None and tool.name == "hdiutil"
        image = Path("/Users/moi/Mon disque.iso")
        assert burn_command(tool, image) == [str(Path("/usr/bin/hdiutil")), "burn", str(image)]
        # hdiutil asks nothing: the caller must ask before
        assert tool.starts_at_once and tool.terminal == Path("/usr/bin/open")

    @pytest.mark.parametrize("installed", [("hdiutil",), ("open",), ()])
    def test_macos_without_what_it_takes(self, installed: tuple[str, ...]) -> None:
        assert find_burn_tool(platform="darwin", environ={}, which=programs(*installed)) is None

    def test_a_system_that_bdstyler_does_not_know(self) -> None:
        everything = programs("brasero", "k3b", "xfburn", "hdiutil", "open")
        assert find_burn_tool(platform="android", environ={}, which=everything) is None
        assert "Brasero" not in missing_tool_hint("android")
        assert "Brasero" not in missing_tool_hint("win32")

    @pytest.mark.skipif(sys.platform != "darwin", reason="the tools of macOS itself")
    def test_this_mac_has_what_it_takes(self) -> None:
        tool = find_burn_tool()
        assert tool is not None and tool.program.is_file() and tool.terminal is not None


class TestCommand:
    def test_only_the_placeholder_is_replaced(self) -> None:
        tool = BurnTool("essai", Path("graveur"), ("-v", "--image={image}", "{image}"))
        image = Path("{image} de {name}.iso")
        assert burn_command(tool, image) == ["graveur", "-v", f"--image={image}", str(image)]


class TestEnvironment:
    BUNDLE = os.path.join(os.sep, "opt", "bdstyler", "_internal")

    def test_the_folders_of_a_packaged_bdstyler_are_removed(self) -> None:
        bundle, sep = self.BUNDLE, os.pathsep
        system = os.path.join(os.sep, "usr", "lib")
        environ = {
            "LD_LIBRARY_PATH": sep.join([bundle, system]),
            "LD_LIBRARY_PATH_ORIG": system,
            "QT_PLUGIN_PATH": os.path.join(bundle, "PySide6", "Qt", "plugins"),
            "QML2_IMPORT_PATH": os.path.join(bundle, "PySide6", "Qt", "qml") + os.sep,
            "PATH": sep.join([bundle + os.sep, os.path.join(os.sep, "usr", "bin")]),
            "HOME": bundle,  # not a search path: left alone
            "LANG": "fr_FR.UTF-8",
        }
        assert system_environment(environ, bundle=bundle) == {
            "LD_LIBRARY_PATH": system,
            "LD_LIBRARY_PATH_ORIG": system,
            "PATH": os.path.join(os.sep, "usr", "bin"),
            "HOME": bundle,
            "LANG": "fr_FR.UTF-8",
        }

    def test_a_folder_that_only_starts_like_it_is_kept(self) -> None:
        neighbor = self.BUNDLE + "-outils"
        environ = {"PATH": neighbor}
        assert system_environment(environ, bundle=self.BUNDLE) == {"PATH": neighbor}

    def test_from_the_sources_nothing_changes(self) -> None:
        environ = {"LD_LIBRARY_PATH": self.BUNDLE, "PATH": self.BUNDLE}
        result = system_environment(environ, bundle="")
        assert result == environ and result is not environ

    def test_by_default_the_environment_of_the_process(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("BDSTYLER_ESSAI", "oui")
        assert system_environment()["BDSTYLER_ESSAI"] == "oui"


class TestLibraryPath:
    """``LD_LIBRARY_PATH`` is taken off the process itself: what it starts has the system's."""

    BUNDLE = os.path.join(os.sep, "opt", "bdstyler", "_internal")

    def test_only_the_library_path_loses_the_folders_of_bdstyler(self) -> None:
        own = os.path.join(os.sep, "usr", "local", "lib")
        other = os.path.join(os.sep, "opt", "cuda", "lib")
        plugins = os.path.join(self.BUNDLE, "PySide6", "Qt", "plugins")
        environ = {
            "LD_LIBRARY_PATH": os.pathsep.join([own, self.BUNDLE, other]),
            "QT_PLUGIN_PATH": plugins,  # BDStyler itself reads it after its start
            "PATH": self.BUNDLE,
        }
        restore_library_path(environ, bundle=self.BUNDLE)
        assert environ == {
            "LD_LIBRARY_PATH": os.pathsep.join([own, other]),
            "QT_PLUGIN_PATH": plugins,
            "PATH": self.BUNDLE,
            "PYINSTALLER_RESET_ENVIRONMENT": "1",
        }

    def test_a_variable_that_only_named_them_is_removed(self) -> None:
        environ = {"LD_LIBRARY_PATH": self.BUNDLE, "LANG": "C"}
        restore_library_path(environ, bundle=self.BUNDLE)
        assert environ == {"LANG": "C", "PYINSTALLER_RESET_ENVIRONMENT": "1"}

    @pytest.mark.parametrize("before", [{}, {"LD_LIBRARY_PATH": os.path.join(os.sep, "usr")}])
    def test_a_path_without_them_is_left_alone(self, before: dict[str, str]) -> None:
        environ = dict(before)
        restore_library_path(environ, bundle=self.BUNDLE)
        assert environ == before

    def test_from_the_sources_nothing_changes(self) -> None:
        environ = {"LD_LIBRARY_PATH": self.BUNDLE}
        restore_library_path(environ, bundle="")
        assert environ == {"LD_LIBRARY_PATH": self.BUNDLE}

    def test_what_a_packaged_bdstyler_starts_has_the_path_of_the_system(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        before = os.environ.get("LD_LIBRARY_PATH")
        # what the start of a PyInstaller application leaves: its folder ahead of the rest
        monkeypatch.setattr(sys, "_MEIPASS", self.BUNDLE, raising=False)
        monkeypatch.setenv("LD_LIBRARY_PATH", os.pathsep.join(filter(None, [self.BUNDLE, before])))
        monkeypatch.setenv("PYINSTALLER_RESET_ENVIRONMENT", "0")  # set below: put back after
        restore_library_path()
        code = (
            "import os; print(os.environ.get('LD_LIBRARY_PATH'));"
            " print(os.environ.get('PYINSTALLER_RESET_ENVIRONMENT'))"
        )
        seen = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        )
        # the second one: a BDStyler among these programs sets its libraries up again
        assert seen.stdout.splitlines() == [str(before or None), "1"]


class TestQtPaths:
    """``QT_PLUGIN_PATH`` and ``QML2_IMPORT_PATH``, taken off the process once Qt has read them."""

    BUNDLE = os.path.join(os.sep, "opt", "bdstyler", "_internal")

    def test_only_the_paths_of_qt_lose_the_folders_of_bdstyler(self) -> None:
        system = os.path.join(os.sep, "usr", "lib", "qt6", "plugins")
        plugins = os.path.join(self.BUNDLE, "PySide6", "Qt", "plugins")
        environ = {
            "QT_PLUGIN_PATH": os.pathsep.join([plugins, system]),
            "QML2_IMPORT_PATH": os.path.join(self.BUNDLE, "PySide6", "Qt", "qml"),
            "PATH": self.BUNDLE,
        }
        restore_qt_paths(environ, bundle=self.BUNDLE)
        # and nothing for PyInstaller: a BDStyler points these inside itself at each start
        assert environ == {"QT_PLUGIN_PATH": system, "PATH": self.BUNDLE}

    def test_from_the_sources_nothing_changes(self) -> None:
        environ = {"QT_PLUGIN_PATH": self.BUNDLE}
        restore_qt_paths(environ, bundle="")
        assert environ == {"QT_PLUGIN_PATH": self.BUNDLE}


class TestStart:
    def test_the_tool_is_started_on_the_image(self, image: Path) -> None:
        spawn = Spawned()
        start_burn(TOOL, image, spawn=spawn, environ={"LANG": "fr_FR.UTF-8"})
        assert spawn.calls == [(["graveur", f"--image={image}"], {"LANG": "fr_FR.UTF-8"})]

    def test_a_relative_image_is_given_in_full(
        self, image: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(image.parent)
        spawn = Spawned()
        start_burn(TOOL, Path(image.name), spawn=spawn, environ={})
        assert spawn.calls[0][0] == ["graveur", f"--image={image}"]

    def test_an_image_that_does_not_exist(self, tmp_path: Path) -> None:
        spawn = Spawned()
        with pytest.raises(BurnError, match="introuvable"):
            start_burn(TOOL, tmp_path / "absente.iso", spawn=spawn, environ={})
        with pytest.raises(BurnError, match="introuvable"):
            start_burn(TOOL, tmp_path, spawn=spawn, environ={})  # a folder is no image
        assert spawn.calls == []

    def test_a_tool_that_does_not_start(self, image: Path) -> None:
        spawn = Spawned(PermissionError(13, "Accès refusé"))
        with pytest.raises(BurnError, match="Impossible de lancer « Graveur d'essai » : Accès"):
            start_burn(TOOL, image, spawn=spawn, environ={})

    def test_without_a_spawn_of_its_own_the_guard_of_the_tests_sees_it(
        self, image: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What keeps a test from opening the tool of the machine (``no_burning_tool``)."""
        seen: list[list[str]] = []
        monkeypatch.setattr(burner, "_spawn", lambda command, environ: seen.append(list(command)))
        start_burn(TOOL, image, environ={})
        assert seen == [["graveur", f"--image={image}"]]

    def test_a_program_really_started_lives_its_own_life(self, tmp_path: Path) -> None:
        marker = tmp_path / "vu.txt"
        code = (
            "import os, sys; "
            "open(sys.argv[1], 'w', encoding='utf-8').write(os.environ.get('BDSTYLER_ESSAI', '?'))"
        )
        environ = {**os.environ, "BDSTYLER_ESSAI": "transmis"}
        REAL_SPAWN([sys.executable, "-c", code, str(marker)], environ)  # returns at once
        deadline = time.monotonic() + 30
        while not (marker.is_file() and marker.read_text(encoding="utf-8")):
            assert time.monotonic() < deadline, "the program did not run"
            time.sleep(0.05)
        assert marker.read_text(encoding="utf-8") == "transmis"


class TestTerminal:
    MAC = BurnTool(
        "hdiutil", Path("/usr/bin/hdiutil"), ("burn", "{image}"), True, Path("/usr/bin/open")
    )

    def test_the_script_is_what_the_terminal_opens(self, image: Path, tmp_path: Path) -> None:
        scripts = tmp_path / "scripts"
        scripts.mkdir()
        spawn = Spawned()
        start_burn(self.MAC, image, spawn=spawn, environ={}, script_dir=scripts)
        [script] = scripts.iterdir()
        assert spawn.calls == [([str(Path("/usr/bin/open")), str(script)], {})]
        assert script.suffix == ".command"  # what the Terminal of macOS runs
        text = script.read_bytes().decode("utf-8")
        assert text.startswith("#!/bin/sh\n") and "\r" not in text
        assert "Gravure terminée." in text and "La gravure a échoué" in text
        if os.name == "posix":
            assert os.access(script, os.X_OK)

    def test_a_script_that_cannot_be_written(self, image: Path, tmp_path: Path) -> None:
        spawn = Spawned()
        with pytest.raises(BurnError, match="Impossible de lancer « hdiutil »"):
            start_burn(self.MAC, image, spawn=spawn, environ={}, script_dir=tmp_path / "absent")
        assert spawn.calls == []

    def test_every_word_is_quoted(self) -> None:
        text = terminal_script(
            ["/usr/bin/hdiutil", "burn", "/Volumes/Mes films/l'été $HOME.iso"],
            done="C'est fait.",
            failed="Échec.",
        )
        lines = text.splitlines()
        assert lines[1] == 'rm -f -- "$0"'  # the script serves once
        assert lines[3] == "/usr/bin/hdiutil burn '/Volumes/Mes films/l'\"'\"'été $HOME.iso'"
        assert "'C'\"'\"'est fait.'" in text

    @posix_only
    @pytest.mark.parametrize("code", [0, 3])
    def test_run_by_a_shell_it_gives_the_tool_its_exact_words(
        self, code: int, tmp_path: Path
    ) -> None:
        received = tmp_path / "reçu.txt"
        tool = tmp_path / "faux hdiutil"
        tool.write_text(
            f"#!/bin/sh\nfor word in \"$@\"; do printf '%s\\n' \"$word\"; done > '{received}'\n"
            f"exit {code}\n",
            encoding="utf-8",
        )
        tool.chmod(0o755)
        image = '/Volumes/Mes films/l\'été "2026" $HOME `date` \\n.iso'
        script = tmp_path / "graver.command"
        command = [str(tool), "burn", image]
        script.write_text(
            terminal_script(command, done="C'est fait.", failed="Échec."), encoding="utf-8"
        )
        script.chmod(0o700)
        done = subprocess.run(
            [str(script)], capture_output=True, encoding="utf-8", check=False, timeout=30
        )
        assert done.returncode == code
        assert received.read_text(encoding="utf-8").splitlines() == ["burn", image]
        assert done.stdout.rstrip().endswith("C'est fait." if code == 0 else "Échec.")
        assert done.stdout.startswith(shlex.join(command))  # shown before it runs
        assert not script.exists()  # it removed itself
