"""Clips of H.264 pictures written one by one, for the tests of the examination of a video that is
copied (``bdmv/video_copy.py``): the clock of a picture, a second of a stream, a clip of pictures
described by letters. The streams themselves come from ``avc`` (tests/bdmv/conftest.py).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from bdstyler.bdmv.video_copy import VideoScan, scan_video
from bdstyler.models import FPS_23_976, FrameRate

START = 126_000  # PTS of the first picture, as ffmpeg starts a clip (1.4 s)
#: One second of a Blu-ray stream from x264 (keyint 24): an IDR picture, then B and P pictures.
GOP = "D" + "BBP" * 7 + "BP"
#: What the pictures that are key pictures but not IDR pictures (the letters of :func:`write_clip`
#: other than D) carry ahead of their slices: (kind of slice, recovery point SEI message, SPS,
#: PPS). O: the first picture of an open GOP as a decoder can start there; R: as x264 writes it
#: into a Matroska or MP4 file (no parameter sets, which are in the header of the file); H: with
#: the sets and no message; I: with nothing; S and T: with the message and one set only (the SPS,
#: the PPS); J: an SI picture; Q: a P picture, as an intra refresh makes them.
OPEN_GOP = {
    "O": ("I", True, True, True),
    "R": ("I", True, False, False),
    "H": ("I", False, True, True),
    "I": ("I", False, False, False),
    "S": ("I", True, True, False),
    "T": ("I", True, False, True),
    "J": ("SI", True, True, True),
    "Q": ("P", True, True, True),
}


def pts(number: int, rate: FrameRate = FPS_23_976, *, milliseconds: bool = False) -> int:
    """PTS of picture ``number`` at ``rate``; ``milliseconds``: rounded to the millisecond, as the
    timestamps of a Matroska file are.
    """
    if milliseconds:
        return START + 90 * round(number * 1000 * rate.denominator / rate.numerator)
    return START + round(number * 90_000 * rate.denominator / rate.numerator)


def gop(pictures: int) -> str:
    """One second of ``pictures`` pictures: an IDR picture, then B and P pictures."""
    return "D" + ("BBP" * pictures)[: pictures - 1]


def write_clip(
    avc: SimpleNamespace,
    path: Path,
    letters: str,
    *,
    slices: int = 4,
    aud: bool = True,
    sps: bytes | None = None,
    extra: dict[int, bytes] | None = None,
    rate: FrameRate = FPS_23_976,
    milliseconds: bool = False,
    field_pic: bool | None = None,
    twice: bool = False,
    offsets: dict[int, int] | None = None,
) -> Path:
    """A clip of pictures in decode order: D an IDR picture (with the SPS), the letters of
    :data:`OPEN_GOP` other key pictures, P and B the others, timed one after the other at
    ``rate``; ``extra``: bytes added to a picture; ``field_pic``: what the slices say of their
    pictures (``avc.slice``); ``twice``: the parameter sets of the pictures that have them written
    twice (``avc.access_unit``); ``offsets``: ticks added to the PTS of a picture (a picture that
    is shown after those that follow it in the stream, as the first of an open GOP is).
    """
    parameters = sps if sps is not None else avc.Sps().nal()
    units = []
    for number, letter in enumerate(letters):
        if letter == "D":
            unit = avc.access_unit(
                "I",
                idr=True,
                slices=slices,
                aud=aud,
                sps=parameters,
                field_pic=field_pic,
                twice=twice,
            )
        elif letter in OPEN_GOP:
            kind, recovery, with_sps, with_pps = OPEN_GOP[letter]
            unit = avc.access_unit(
                kind,
                slices=slices,
                aud=aud,
                sps=parameters if with_sps else None,
                pps=with_pps,
                recovery=recovery,
                field_pic=field_pic,
                twice=twice,
            )
        else:
            unit = avc.access_unit(letter, slices=slices, aud=aud, field_pic=field_pic)
        entry = letter == "D" or letter in OPEN_GOP
        units.append(
            (
                unit + (extra or {}).get(number, b""),
                pts(number, rate, milliseconds=milliseconds) + (offsets or {}).get(number, 0),
                entry,
            )
        )
    return avc.clip(path, units, audio_every=5)


def scan_of(
    avc: SimpleNamespace, tmp_path: Path, letters: str = GOP * 3, **options: object
) -> VideoScan:
    return scan_video(write_clip(avc, tmp_path / "clip.m2ts", letters, **options))  # type: ignore[arg-type]
