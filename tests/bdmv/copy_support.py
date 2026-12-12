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
) -> Path:
    """A clip of pictures in decode order: D an IDR picture (with the SPS), I another key picture,
    P and B the others, timed one after the other at ``rate``; ``extra``: bytes added to a
    picture; ``field_pic``: what the slices say of their pictures (``avc.slice``).
    """
    parameters = sps if sps is not None else avc.Sps().nal()
    units = []
    for number, letter in enumerate(letters):
        if letter == "D":
            unit = avc.access_unit(
                "I", idr=True, slices=slices, aud=aud, sps=parameters, field_pic=field_pic
            )
        else:
            kind = "I" if letter == "I" else letter
            unit = avc.access_unit(kind, slices=slices, aud=aud, field_pic=field_pic)
        entry = letter in "DI"
        units.append(
            (
                unit + (extra or {}).get(number, b""),
                pts(number, rate, milliseconds=milliseconds),
                entry,
            )
        )
    return avc.clip(path, units, audio_every=5)


def scan_of(
    avc: SimpleNamespace, tmp_path: Path, letters: str = GOP * 3, **options: object
) -> VideoScan:
    return scan_video(write_clip(avc, tmp_path / "clip.m2ts", letters, **options))  # type: ignore[arg-type]
