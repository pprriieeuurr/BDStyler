"""ffmpeg and ffprobe of the application, where the core looks for them.

Android only runs programs from the folder where it unpacks the native libraries of the
application (``ApplicationInfo.nativeLibraryDir``): the APK carries them there under library names,
``libffmpeg.so`` and ``libffprobe.so`` (``android/ffmpeg/build.sh``). The core and ``bdmvkit`` look
for ``ffmpeg`` and ``ffprobe`` in the PATH: a folder of the application holds links with these
names, at the head of the PATH. That of the libraries changes at each update of the application,
so the links are made again at each start.
"""

from __future__ import annotations

import os
from pathlib import Path

from bdstyler.encoders.tools import TOOLS, use_tools_dir

#: Folder of the links, once :func:`link_tools` has made them.
_linked: Path | None = None


def linked_dir() -> Path | None:
    """Folder that :func:`link_tools` placed at the head of the PATH; ``None`` before.

    ``inspect_tool`` must be given it: it looks in the PATH *without* the folder placed there.
    """
    return _linked


def library_name(tool: str) -> str:
    """Name of the program ``tool`` in the APK: ``libffmpeg.so`` for ``ffmpeg``."""
    return f"lib{tool}.so"


def link_tools(native_library_dir: Path, bin_dir: Path) -> dict[str, Path | None]:
    """Links ``bin_dir/ffmpeg`` and ``bin_dir/ffprobe`` to the programs of the APK, then places
    ``bin_dir`` at the head of the PATH.

    Answers the program of each tool; ``None`` for one that the APK lacks (built without
    ffmpeg), whose link is removed: the core then says that the tool cannot be found.
    """
    global _linked
    bin_dir.mkdir(parents=True, exist_ok=True)
    programs: dict[str, Path | None] = {}
    for tool in TOOLS:
        program, link = native_library_dir / library_name(tool), bin_dir / tool
        if not program.is_file():
            link.unlink(missing_ok=True)
            programs[tool] = None
            continue
        if not (link.is_symlink() and os.readlink(link) == str(program)):
            fresh = bin_dir / f".{tool}.new"
            fresh.unlink(missing_ok=True)
            fresh.symlink_to(program)
            fresh.replace(link)  # at once: never a moment without the tool
        programs[tool] = program
    use_tools_dir(bin_dir)
    _linked = bin_dir
    return programs
