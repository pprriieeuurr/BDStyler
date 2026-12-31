"""Still pictures (the photos of a slideshow) read by ffmpeg: what a file is, how the camera held
it, and the filters that bring it into a picture of a given size.

The format is told by the first bytes of the file, never by its name, and ffmpeg is given the
demuxer of one picture and the decoder of that format, with nothing left to guess: a file that only
pretends to be a picture (a list of files, a playlist) is refused, and a name with ``%`` or ``*``
is read as it is. The turn that a camera records (EXIF ``Orientation``) is read here and applied by
filters, the same whatever the version of ffmpeg, which is told not to turn the picture itself.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Final, Literal

from bdstyler.i18n import tr
from bdstyler.tasks import ToolError

__all__ = [
    "Picture",
    "PictureError",
    "composition_filters",
    "fit_filters",
    "input_arguments",
    "probe_picture",
]

#: EXIF orientations 2 to 8 as filters that undo them; 1 (or none) needs nothing.
_TURNS: Final = {
    2: "hflip",
    3: "hflip,vflip",
    4: "vflip",
    5: "transpose=0",
    6: "transpose=1",
    7: "transpose=3",
    8: "transpose=2",
}
_ORIENTATION_TAG: Final = 0x0112
_SHORT: Final = 3
#: Bounds on what is read of a file that may be broken or made to mislead.
_MAX_SEGMENTS: Final = 1000
_MAX_ENTRIES: Final = 1000
_MAX_EXIF: Final = 1 << 20


class PictureError(ToolError):
    """A photo that cannot be read: missing, or not a picture that BDStyler reads."""


@dataclass(frozen=True, slots=True)
class Picture:
    """A photo ready to be given to ffmpeg."""

    path: Path
    #: The ffmpeg decoder of its format: ``mjpeg``, ``png``, ``webp``, ``bmp``, ``tiff``, ``gif``.
    codec: str
    #: EXIF orientation, 1 to 8 (1: as it is).
    orientation: int = 1


def probe_picture(path: Path) -> Picture:
    """The format and the orientation of the photo ``path``, from its bytes.

    :class:`PictureError` if it is not there, cannot be read or is no picture BDStyler reads.
    """
    try:
        if not path.is_file():
            raise PictureError(tr("La photo « {path} » est introuvable.").format(path=path))
        with path.open("rb") as stream:
            codec = _codec(stream.read(16))
            if codec is None:
                raise PictureError(
                    tr(
                        "« {path} » n'est pas une image que BDStyler sait lire (JPEG, PNG, WebP, "
                        "BMP, TIFF ou GIF)."
                    ).format(path=path)
                )
            orientation = _orientation(stream, codec)
    except (OSError, ValueError) as exc:  # ValueError: a NUL character in the path
        raise PictureError(
            tr("La photo « {path} » ne peut pas être lue : {error}").format(path=path, error=exc)
        ) from exc
    return Picture(path, codec, orientation)


def input_arguments(picture: Picture) -> list[str]:
    """The ffmpeg arguments that read ``picture``, ``-i`` included."""
    return [
        "-format_whitelist",
        "image2",
        "-f",
        "image2",
        "-pattern_type",
        "none",
        "-c:v",
        picture.codec,
        "-noautorotate",
        "-i",
        str(picture.path.absolute()),
    ]


def composition_filters(picture: Picture, width: int, height: int, fit: str) -> list[str]:
    """The filters that bring ``picture``, turned as the camera held it, into ``width`` x
    ``height``: transparency over black, square pixels, fitted as ``fit`` says (a value of
    ``bdstyler.models.FitMode``, a module that encoders do not import; with "contain", black
    around a picture of another shape). What comes out is still RGBA, its colors already over
    black.
    """
    turn = _TURNS.get(picture.orientation)
    filters = [turn] if turn else []
    # no side data left: nothing further down turns the picture again
    filters += ["sidedata=mode=delete", "format=rgba", "premultiply=inplace=1", "setsar=1"]
    return [*filters, *fit_filters(width, height, fit)]


def fit_filters(width: int, height: int, fit: str) -> list[str]:
    """The filters that fit a picture of square pixels into ``width`` x ``height``, as ``fit``
    says: "stretch", "cover" or "contain" (:func:`composition_filters`).
    """
    if fit == "stretch":
        return [f"scale={width}:{height}"]
    if fit == "cover":
        return [
            f"scale={width}:{height}:force_original_aspect_ratio=increase",
            f"crop={width}:{height}",
        ]
    return [
        f"scale={width}:{height}:force_original_aspect_ratio=decrease",
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black",
    ]


# --------------------------------------------------------------------------- #
# Format and orientation
# --------------------------------------------------------------------------- #
def _codec(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "mjpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"BM"):
        return "bmp"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    return None


def _orientation(stream: BinaryIO, codec: str) -> int:
    """The EXIF orientation of the open file, 1 if it says none or what it says is unreadable."""
    if codec == "tiff":  # the file is itself a TIFF structure

        def read_at(offset: int, size: int) -> bytes:
            stream.seek(offset)
            return stream.read(size)

        return _tiff_orientation(read_at)
    finders: dict[str, Callable[[BinaryIO], bytes | None]] = {
        "mjpeg": _jpeg_exif,
        "png": _png_exif,
        "webp": _webp_exif,
    }
    finder = finders.get(codec)
    exif = None if finder is None else finder(stream)
    if exif is None:
        return 1
    return _tiff_orientation(lambda offset, size: exif[offset : offset + size])


def _jpeg_exif(stream: BinaryIO) -> bytes | None:
    """The TIFF structure of the Exif segment (APP1) of a JPEG, if it comes before the picture."""
    stream.seek(2)
    for _ in range(_MAX_SEGMENTS):
        marker = stream.read(2)
        if len(marker) < 2 or marker[0] != 0xFF:
            return None
        code = marker[1]
        while code == 0xFF:  # fill bytes before a marker
            more = stream.read(1)
            if not more:
                return None
            code = more[0]
        if code == 0x01 or 0xD0 <= code <= 0xD8:  # markers without a length
            continue
        if code in (0xD9, 0xDA):  # the end, or the picture itself
            return None
        length = int.from_bytes(stream.read(2), "big") - 2
        if length < 0:
            return None
        if code != 0xE1:
            stream.seek(length, 1)
            continue
        data = stream.read(length)
        if data.startswith(b"Exif\x00\x00"):
            return data[6:]
    return None


def _png_exif(stream: BinaryIO) -> bytes | None:
    """The data of the ``eXIf`` chunk of a PNG."""
    stream.seek(8)
    for _ in range(_MAX_SEGMENTS):
        header = stream.read(8)
        if len(header) < 8 or header[4:] == b"IEND":
            return None
        length = int.from_bytes(header[:4], "big")
        if header[4:] == b"eXIf":
            return stream.read(min(length, _MAX_EXIF))
        stream.seek(length + 4, 1)  # the data and its checksum
    return None


def _webp_exif(stream: BinaryIO) -> bytes | None:
    """The data of the ``EXIF`` chunk of a WebP."""
    stream.seek(12)
    for _ in range(_MAX_SEGMENTS):
        header = stream.read(8)
        if len(header) < 8:
            return None
        length = int.from_bytes(header[4:], "little")
        if header[:4] == b"EXIF":
            data = stream.read(min(length, _MAX_EXIF))
            return data[6:] if data.startswith(b"Exif\x00\x00") else data
        stream.seek(length + (length & 1), 1)  # padded to an even size
    return None


def _tiff_orientation(read_at: Callable[[int, int], bytes]) -> int:
    """The orientation that the first directory of a TIFF structure gives, else 1."""
    header = read_at(0, 8)
    order: Literal["little", "big"]
    if header[:2] == b"II":
        order = "little"
    elif header[:2] == b"MM":
        order = "big"
    else:
        return 1
    if len(header) < 8 or int.from_bytes(header[2:4], order) != 42:
        return 1
    directory = int.from_bytes(header[4:8], order)
    count = min(int.from_bytes(read_at(directory, 2), order), _MAX_ENTRIES)
    entries = read_at(directory + 2, 12 * count)
    for start in range(0, len(entries) - 11, 12):
        entry = entries[start : start + 12]
        if int.from_bytes(entry[:2], order) == _ORIENTATION_TAG:
            value = int.from_bytes(entry[8:10], order)
            if int.from_bytes(entry[2:4], order) == _SHORT and 1 <= value <= 8:
                return value
            return 1
    return 1
