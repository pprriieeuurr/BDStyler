"""Finding ffmpeg and ffprobe: folder put in the PATH, ``bin`` subfolder, inspection."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

from bdstyler.encoders import tools
from bdstyler.encoders.tools import (
    ToolInfo,
    inspect_tool,
    locate_tools_dir,
    system_path,
    use_tools_dir,
)


def fake_tool(folder: Path, name: str) -> Path:
    """File that ``shutil.which`` takes for the tool (it does not start)."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (f"{name}.exe" if sys.platform == "win32" else name)
    path.write_bytes(b"pas un programme")
    path.chmod(0o755)
    return path


class TestPath:
    def test_the_folder_goes_first_then_is_replaced_then_removed(self) -> None:
        environ = {"PATH": os.pathsep.join(["A", "B"])}
        use_tools_dir(Path("X"), environ)
        assert environ["PATH"].split(os.pathsep) == ["X", "A", "B"]
        assert system_path(environ) == os.pathsep.join(["A", "B"])
        use_tools_dir(Path("Y"), environ)
        assert environ["PATH"].split(os.pathsep) == ["Y", "A", "B"]
        use_tools_dir(None, environ)
        assert environ == {"PATH": os.pathsep.join(["A", "B"])}

    def test_a_folder_of_the_user_is_never_removed(self) -> None:
        environ = {"PATH": os.pathsep.join(["X", "A"])}
        use_tools_dir(None, environ)  # "X" comes from the user, not from BDStyler
        assert environ["PATH"] == os.pathsep.join(["X", "A"])

    def test_an_empty_path(self) -> None:
        environ: dict[str, str] = {}
        use_tools_dir(Path("X"), environ)
        assert environ["PATH"] == "X"


class TestLocate:
    def test_the_bin_subfolder_of_an_archive_is_found(self, tmp_path: Path) -> None:
        fake_tool(tmp_path / "ffmpeg-7.1" / "bin", "ffmpeg")
        assert locate_tools_dir(tmp_path / "ffmpeg-7.1") == tmp_path / "ffmpeg-7.1" / "bin"

    def test_a_folder_holding_ffmpeg_is_kept(self, tmp_path: Path) -> None:
        fake_tool(tmp_path, "ffmpeg")
        fake_tool(tmp_path / "bin", "ffmpeg")
        assert locate_tools_dir(tmp_path) == tmp_path

    def test_an_unrelated_folder_is_kept(self, tmp_path: Path) -> None:
        assert locate_tools_dir(tmp_path) == tmp_path


class TestInspect:
    def test_missing_tool(self, tmp_path: Path) -> None:
        info = inspect_tool("ffprobe", tmp_path, environ={"PATH": ""})
        assert info == ToolInfo("ffprobe", problem="introuvable") and not info.usable

    def test_a_file_that_does_not_run(self, tmp_path: Path) -> None:
        path = fake_tool(tmp_path, "ffprobe")
        info = inspect_tool("ffprobe", tmp_path, environ={"PATH": ""})
        assert info.path == path and info.problem is not None
        assert info.problem.startswith("ne se lance pas")

    def test_version_and_x264_are_read(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake_tool(tmp_path, "ffmpeg")
        outputs = {
            "-version": "ffmpeg version 7.1-full_build Copyright (c) 2000-2024\nconfiguration: …",
            "-encoders": " V....D libx264              libx264 H.264 / AVC (codec h264)\n",
        }
        monkeypatch.setattr(tools, "_run", lambda command, timeout: (outputs[command[-1]], None))
        info = inspect_tool("ffmpeg", tmp_path, environ={"PATH": ""})
        assert (info.version, info.libx264, info.problem) == ("7.1-full_build", True, None)

    def test_ffmpeg_without_x264_is_not_usable(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake_tool(tmp_path, "ffmpeg")
        outputs = {"-version": "ffmpeg version 6.0\n", "-encoders": " V....D libopenh264 …\n"}
        monkeypatch.setattr(tools, "_run", lambda command, timeout: (outputs[command[-1]], None))
        info = inspect_tool("ffmpeg", tmp_path, environ={"PATH": ""})
        assert info.libx264 is False and not info.usable
        assert info.problem is not None and "libx264" in info.problem

    @pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not in the PATH")
    def test_the_real_ffmpeg(self) -> None:
        info = inspect_tool("ffmpeg")
        assert info.usable and info.version and info.libx264


class TestLacksLibx264:
    """The question asked before a compilation (Issue #52: an ffmpeg without libx264 stopped in
    the middle on an option that it did not know).
    """

    @pytest.fixture
    def answers(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str | None]]:
        """What the next calls of the program answer, and the commands it received."""
        tools._lacks_libx264.cache_clear()
        outputs: list[tuple[str, str | None]] = []
        self.commands: list[list[str]] = []

        def run(command: list[str], timeout: float) -> tuple[str, str | None]:
            self.commands.append(command)
            return outputs.pop(0)

        monkeypatch.setattr(tools, "_run", run)
        return outputs

    def test_without_the_encoder(
        self, tmp_path: Path, answers: list[tuple[str, str | None]]
    ) -> None:
        path = str(fake_tool(tmp_path, "ffmpeg"))
        answers.append(("Encoders:\n V....D libopenh264          OpenH264 (codec h264)\n", None))
        assert tools.lacks_libx264(path)
        assert self.commands == [[path, "-hide_banner", "-encoders"]]

    def test_with_the_encoder(self, tmp_path: Path, answers: list[tuple[str, str | None]]) -> None:
        path = str(fake_tool(tmp_path, "ffmpeg"))
        answers.append(("Encoders:\n V....D libx264              H.264 (codec h264)\n", None))
        assert not tools.lacks_libx264(path)

    @pytest.mark.parametrize(
        "answer",
        [("", "ne répond pas"), ("", None), ("bonjour", None)],
        ids=["no answer", "nothing said", "not a list of encoders"],
    )
    def test_what_does_not_say_is_not_blocked(
        self, tmp_path: Path, answers: list[tuple[str, str | None]], answer: tuple[str, str | None]
    ) -> None:
        answers.append(answer)
        assert not tools.lacks_libx264(str(fake_tool(tmp_path, "ffmpeg")))

    def test_a_file_that_is_not_there_is_not_run(
        self, tmp_path: Path, answers: list[tuple[str, str | None]]
    ) -> None:
        assert not tools.lacks_libx264(str(tmp_path / "absent" / "ffmpeg"))
        assert self.commands == []

    def test_asked_once_until_the_executable_changes(
        self, tmp_path: Path, answers: list[tuple[str, str | None]]
    ) -> None:
        path = fake_tool(tmp_path, "ffmpeg")
        answers.extend(
            [
                ("Encoders:\n V....D libopenh264\n", None),
                ("Encoders:\n V....D libx264              H.264\n", None),
            ]
        )
        assert tools.lacks_libx264(str(path)) and tools.lacks_libx264(str(path))
        assert len(self.commands) == 1
        path.write_bytes(b"une autre version, avec libx264")  # replaced on the disk
        assert not tools.lacks_libx264(str(path))
        assert len(self.commands) == 2

    @pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not in the PATH")
    def test_the_real_ffmpeg_has_it(self) -> None:
        tools._lacks_libx264.cache_clear()
        found = shutil.which("ffmpeg")
        assert found is not None and not tools.lacks_libx264(found)
