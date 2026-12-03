"""Recherche de ffmpeg et ffprobe : dossier placé dans le PATH, sous-dossier ``bin``, inspection."""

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
    """Fichier que ``shutil.which`` prend pour l'outil (il ne se lance pas)."""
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
        use_tools_dir(None, environ)  # « X » vient de l'utilisateur, pas de BDStyler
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

    @pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent du PATH")
    def test_the_real_ffmpeg(self) -> None:
        info = inspect_tool("ffmpeg")
        assert info.usable and info.version and info.libx264
