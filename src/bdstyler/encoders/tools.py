"""Where ffmpeg and ffprobe are, and which ones: search, version, presence of libx264.

BDStyler looks for its tools with ``shutil.which``, and so does ``bdmvkit`` (encoding of the
menus, reading of the images). The folder chosen in the preferences is therefore placed **at
the head of the process PATH** (:func:`use_tools_dir`): our calls and those of the library
find the same executable, and the programs started inherit it. The folder placed there is
remembered in an environment variable, to be replaced or removed cleanly.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Final

from bdstyler.encoders.console import NO_WINDOW
from bdstyler.i18n import tr, tr_noop

__all__ = [
    "SERVICE_NAME",
    "SOUND_FORMATS",
    "SOUND_INPUT",
    "TOOLS",
    "TOOL_HINT",
    "VIDEO_FORMATS",
    "VIDEO_INPUT",
    "ToolInfo",
    "inspect_tool",
    "lacks_libx264",
    "locate_tools_dir",
    "system_path",
    "use_tools_dir",
]

#: Required external tools, in the order they are presented.
TOOLS = ("ffmpeg", "ffprobe")
#: What to do when a tool is missing (message shared by the whole application).
TOOL_HINT = tr_noop(
    "installez ffmpeg, puis indiquez son dossier dans les Préférences ou ajoutez-le au PATH"
)
#: The formats that hold their sound themselves (the names of ffmpeg's readers), the only ones
#: that ffmpeg may open for the music of a menu. A file can be named like a sound, begin like one,
#: and be a playlist or a manifest (HLS, DASH, concat): ffmpeg would then read the other files or
#: addresses that it names, and the music of a template received from someone else would hold
#: them. A video file with sound can be a music too (mp4, mkv, avi, MPEG, FLV).
SOUND_FORMATS: Final = (
    "mp3,aac,flac,ogg,ac3,eac3,matroska,asf,wav,w64,mov,aiff,caf,au,amr,ape,wv,tta,mpc,mpc8,"
    "dts,dtshd,truehd,mlp,loas,voc,tak,shn,dsf,iff,oma,rm,nut,avi,mpeg,mpegts,flv"
)
#: Given to ffmpeg or ffprobe before the input that is the music of a menu.
SOUND_INPUT: Final = ("-format_whitelist", SOUND_FORMATS)
#: The same for the video behind a menu (since 2.8.0): containers that hold their pictures
#: themselves, and GIF. No playlist, no manifest, no sequence of pictures, which would make ffmpeg
#: read other files.
VIDEO_FORMATS: Final = "mov,matroska,avi,mpegts,mpeg,flv,asf,ogg,rm,nut,gif"
#: Given to ffmpeg or ffprobe before each input that is the video behind a menu.
VIDEO_INPUT: Final = ("-format_whitelist", VIDEO_FORMATS)
#: Given to ffmpeg with the output of a clip that it writes from a file of the user: the name of the
#: service in the table that describes the clip (SDT). Without it, ffmpeg takes the title of its
#: first input and refuses one longer than 255 bytes ("Too long service or provider name").
SERVICE_NAME: Final = ("-metadata", "service_name=BDStyler")
#: Environment variable: folder that BDStyler placed at the head of the PATH.
_MARK = "BDSTYLER_TOOLS_DIR"
_VERSION = re.compile(r"\bversion\s+(\S+)")
_X264 = re.compile(r"^\s*V\S*\s+libx264\s", re.MULTILINE)


@dataclass(frozen=True, slots=True)
class ToolInfo:
    """What BDStyler will use for a tool, with these settings."""

    name: str
    #: Executable found; ``None``: not found.
    path: Path | None = None
    #: Announced version number (``7.1``, ``N-118000-g…``); ``None``: unknown.
    version: str | None = None
    #: ffmpeg only: does its ``libx264`` encoder exist? (``None``: not applicable or unknown)
    libx264: bool | None = None
    #: What is wrong, in plain words; ``None``: usable.
    problem: str | None = None

    @property
    def usable(self) -> bool:
        return self.path is not None and self.problem is None


def system_path(environ: Mapping[str, str] | None = None) -> str:
    """PATH of the process without the folder BDStyler placed in it."""
    env = os.environ if environ is None else environ
    entries = env.get("PATH", "").split(os.pathsep)
    mark = env.get(_MARK)
    if mark and entries and entries[0] == mark:
        entries = entries[1:]
    return os.pathsep.join(entries)


def use_tools_dir(tools_dir: Path | None, environ: MutableMapping[str, str] | None = None) -> None:
    """Places ``tools_dir`` at the head of the PATH; ``None`` removes the one placed before."""
    env = os.environ if environ is None else environ
    base = system_path(env)
    if tools_dir is None:
        env.pop(_MARK, None)
        env["PATH"] = base
        return
    entry = str(tools_dir)
    env[_MARK] = entry
    env["PATH"] = os.pathsep.join([entry, base]) if base else entry


def locate_tools_dir(folder: Path) -> Path:
    """Folder that really contains ffmpeg: ``folder`` itself or its ``bin`` subfolder.

    The ffmpeg archives for Windows store the executables in ``bin``: choosing the unpacked
    folder is enough.
    """
    nested = folder / "bin"
    if shutil.which("ffmpeg", path=str(folder)) is None and (
        shutil.which("ffmpeg", path=str(nested)) is not None
    ):
        return nested
    return folder


def inspect_tool(
    name: str,
    tools_dir: Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    timeout: float = 10.0,
) -> ToolInfo:
    """Executable that BDStyler will use for ``name`` with ``tools_dir``, and what it is worth.

    The tool is looked for in ``tools_dir`` then in the system PATH, as after
    :func:`use_tools_dir`. It is run (``-version``, and ``-encoders`` for ffmpeg): this function
    takes a few tenths of a second.
    """
    search = system_path(environ)
    if tools_dir is not None:
        search = os.pathsep.join([str(tools_dir), search]) if search else str(tools_dir)
    found = shutil.which(name, path=search)
    if found is None:
        return ToolInfo(name, problem=tr("introuvable"))
    path = Path(found)
    output, problem = _run([found, "-version"], timeout)
    if problem is not None:
        return ToolInfo(name, path, problem=problem)
    first = next((line for line in output.splitlines() if line.strip()), "")
    match = _VERSION.search(first)
    version = match.group(1) if match else None
    if name != "ffmpeg":
        return ToolInfo(name, path, version)
    encoders, problem = _run([found, "-hide_banner", "-encoders"], timeout)
    if problem is not None:
        return ToolInfo(name, path, version, problem=problem)
    if _X264.search(encoders) is None:
        return ToolInfo(
            name,
            path,
            version,
            libx264=False,
            problem=tr(
                "construit sans l'encodeur libx264 : les films ne pourraient pas être encodés"
            ),
        )
    return ToolInfo(name, path, version, libx264=True)


def lacks_libx264(ffmpeg: str) -> bool:
    """Whether the ffmpeg at ``ffmpeg`` answers with its list of encoders and has no libx264, which
    every compilation needs: ``False`` for one that has it, or that does not say.

    Asked before each compilation, and each time the compile dialog looks at the project again:
    the answer is kept for the executable as it is on disk (its date and size).
    """
    try:
        found = os.stat(ffmpeg)
    except OSError:
        return False
    return _lacks_libx264(ffmpeg, found.st_mtime_ns, found.st_size)


@lru_cache(maxsize=16)
def _lacks_libx264(ffmpeg: str, mtime_ns: int, size: int) -> bool:
    encoders, problem = _run([ffmpeg, "-hide_banner", "-encoders"], 10.0)
    return problem is None and "Encoders:" in encoders and _X264.search(encoders) is None


def _run(command: list[str], timeout: float) -> tuple[str, str | None]:
    """Standard output of a short program, or what prevented it from answering."""
    try:
        done = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return "", tr("ne répond pas (plus de {timeout:g} s)").format(timeout=timeout)
    except OSError as exc:
        return "", tr("ne se lance pas ({error})").format(error=exc.strerror or exc)
    if done.returncode != 0:
        return "", tr("a échoué (code {returncode})").format(returncode=done.returncode)
    return done.stdout, None
