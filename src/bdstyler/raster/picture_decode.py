"""The pictures that the menus show, read by ffmpeg, once for each picture and size of a drawing.

A menu is drawn with several pictures, and some are asked for again: the three states of a button
show the picture that they share, and the pages of a disc the same background. ffmpeg runs for
each picture it is asked, so what it gave is kept in a dictionary that whoever draws the menus
makes for that drawing and hands to what draws; nothing is kept from one drawing to the next.
"""

from __future__ import annotations

import shutil
import stat
import subprocess
from pathlib import Path

from bdstyler.encoders.console import NO_WINDOW
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.i18n import tr
from bdstyler.models import FitMode
from bdstyler.tasks import BackendUnavailableError

__all__ = ["Decoded", "decode"]

#: What ffmpeg gave of the pictures asked of it, by file (name, date of the last change, size),
#: fit and size of the picture: its pixels, four bytes each, the colors multiplied by the opacity;
#: ``None`` for a picture that it could not read.
Decoded = dict[tuple[str, int, int, FitMode, int, int], bytes | None]

#: The filters of ffmpeg that fit a picture to a frame.
FITS = {
    FitMode.STRETCH: "scale={w}:{h}",
    FitMode.COVER: "scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
    FitMode.CONTAIN: "scale={w}:{h}:force_original_aspect_ratio=decrease,"
    "pad={w}:{h}:-1:-1:color=black@0",
}
#: The bytes of the pictures that a drawing keeps; those beyond are read again when they are asked
#: for again.
BUDGET = 128 * 1024 * 1024
#: Seconds that a picture may take to be read. The application of a phone draws the menus while
#: nothing else of it can: a file that ffmpeg never ends reading is one that it cannot read.
TIMEOUT_S = 30.0


def decode(
    path: Path | None, fit: FitMode, width: int, height: int, kept: Decoded | None = None
) -> bytes | None:
    """The picture in the file ``path`` fitted to ``width`` × ``height`` pixels, four bytes a
    pixel, the colors multiplied by the opacity; ``None`` if there is no such file or ffmpeg
    cannot read it, or does not in time.

    ``kept``: what a drawing keeps of the pictures that it asked for (see :data:`Decoded`), to
    be given again for each one; ``None`` keeps nothing. A file whose status cannot be read is
    never kept: it is a file that is not there.

    :class:`~bdstyler.tasks.BackendUnavailableError` if there is a file and no ffmpeg.
    """
    if path is None or width < 1 or height < 1:
        return None
    try:
        status = path.stat()
    except (OSError, ValueError):  # a name that cannot be one (a null character) is no file
        return None
    if not stat.S_ISREG(status.st_mode):
        return None
    key = (str(path), status.st_mtime_ns, status.st_size, fit, width, height)
    if kept is not None and key in kept:
        return kept[key]
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise BackendUnavailableError(
            tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
        )
    filters = f"format=gbrap,premultiply=inplace=1,{FITS[fit]}".format(w=width, h=height)
    try:
        pixels = _read(ffmpeg, path, filters, width, height, as_sequence=True)
        if pixels is None and "%" in str(path):
            # ffmpeg takes ``a%d.png`` for the first of a numbered sequence of files, which is
            # not there: asked to take it for one file, it reads it.
            pixels = _read(ffmpeg, path, filters, width, height, as_sequence=False)
    except subprocess.TimeoutExpired:
        pixels = None
    if kept is not None:
        held = sum(len(each or b"") for each in kept.values())
        if held + len(pixels or b"") <= BUDGET:
            kept[key] = pixels
    return pixels


def _read(
    ffmpeg: str, path: Path, filters: str, width: int, height: int, *, as_sequence: bool
) -> bytes | None:
    """What one run of ffmpeg gives of the file, or ``None`` if it fails; ``as_sequence`` is
    whether it may take the name of the file for the pattern of a sequence of files.
    :class:`subprocess.TimeoutExpired` if it takes too long."""
    command = [ffmpeg, "-v", "error", "-nostdin", "-noautorotate"]
    if not as_sequence:
        command += ["-f", "image2", "-pattern_type", "none"]
    command += [
        "-i", str(path), "-vf", filters, "-frames:v", "1",
        "-f", "rawvideo", "-pix_fmt", "rgba", "-",
    ]  # fmt: skip
    done = subprocess.run(
        command, capture_output=True, check=False, timeout=TIMEOUT_S, creationflags=NO_WINDOW
    )
    if done.returncode or len(done.stdout) != 4 * width * height:
        return None
    return done.stdout
