"""The video format of a disc as its files declare it: index, clips, PlayLists and menus.

A disc that is not 1920 × 1080 (a 720 disc, EXPERIMENTAL: no player has been tried on one) must
say so everywhere the format is written, and everywhere the same: the application info of
``index.bdmv``, the program stream attributes of each clip (CLPI), the stream attributes of each
PlayList item (MPLS) and the frame rate code of the interactive composition of each menu. The
files write them as one byte, the video format code in its high four bits and the frame rate code
in its low four (``0x56``: format 5, rate 6), the codes of the libbluray enumerations
(``bd_video_format_e`` and ``bd_video_rate_e`` of ``bluray.h``): format 5 is 720p, rates 1, 6 and
7 are 23.976, 50 and 59.94 pictures a second. 24 (code 2) is a rate of the format too, which the
writer does not make: the table here lists the ones it does.

The table is this module's own, as everything of the judges is: it is compared with the one of
the writer's library by a test, not by an import. The format of 1080 is not judged yet (a 1080
disc has always been checked for its plane only), so :func:`expected_video` has nothing to say
for it and the checks of such a disc are the ones they were.

The clip of a pop-up menu (:mod:`.popup`) has no video to declare; the rate code of its menu is
judged as that of the others.

Nothing but the standard library, as the other judges.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from bdstyler.diagnostics.popup import MENU_CLIP

__all__ = ["FRAME_RATES_720", "VIDEO_FORMAT_720", "check_video_format", "expected_video"]

#: The video format code of 1280 × 720 progressive (``BD_VIDEO_FORMAT_720P``).
VIDEO_FORMAT_720 = 5
#: The frame rate codes of the rates that a 720 disc is made at, by (numerator, denominator):
#: 23.976 (``BD_VIDEO_RATE_24000_1001``), 50 and 59.94 (``BD_VIDEO_RATE_50`` and ``_60000_1001``).
FRAME_RATES_720 = {(24000, 1001): 1, (50, 1): 6, (60000, 1001): 7}
#: Coding types of a video stream in the files (MPEG-2, H.264, VC-1, MVC): the streams whose
#: attribute starts with the video format and the frame rate.
_VIDEO_CODINGS = frozenset({"0x02", "0x1B", "0xEA", "0x20"})

#: A video format and a frame rate code; the rate is ``None`` when the project's own rate has none.
Video = tuple[int, int | None]


def expected_video(frame: tuple[int, int], rate: tuple[int, int]) -> Video | None:
    """The codes a disc of this ``frame`` (width, height) at ``rate`` (numerator, denominator)
    must declare, ``None`` for a frame whose format is not judged (1920 × 1080). The rate code is
    ``None`` for a rate that the format does not have: no disc can declare it.
    """
    if frame != (1280, 720):
        return None
    return VIDEO_FORMAT_720, FRAME_RATES_720.get(rate)


def _declared(attributes: str | None) -> tuple[int, int] | None:
    """(video format, frame rate) of the attributes of a video stream, as hexadecimal text;
    ``None``: the stream has none to read.
    """
    if attributes is None or len(attributes) < 2:
        return None
    first = int(attributes[:2], 16)
    return first >> 4, first & 15


def _names(found: set[tuple[int, int] | None]) -> str:
    return ", ".join(
        "no attribute" if codes is None else f"format {codes[0]} rate {codes[1]}"
        for codes in sorted(found, key=lambda codes: (-1, -1) if codes is None else codes)
    )


def check_video_format(wanted: Video, disc: Mapping[str, Any]) -> list[tuple[bool, str]]:
    """Whether ``disc`` (a result of :func:`.bdparse.read_disc`) declares the codes ``wanted``
    everywhere: (passed, text) for the index, each clip, each PlayList and each menu.
    """
    video_format, rate = wanted
    if rate is None:
        return [
            (False, "video format: the frame rate of the project is not one of the 720 format's")
        ]
    want = (video_format, rate)
    target = f"format {video_format} rate {rate}"
    checks: list[tuple[bool, str]] = []
    info = disc["index"].get("app_info") or {}
    index = (info.get("video_format"), info.get("frame_rate"))
    checks.append(
        (
            index == want,
            f"index.bdmv: video format {index[0]} rate {index[1]} (expected {target})",
        )
    )
    for name, clip in disc["clips"].items():
        if (clip.get("clip_info") or {}).get("application_type") == MENU_CLIP:
            continue  # a pop-up menu alone: it has no video
        found = {
            _declared(stream.get("attr"))
            for program in clip.get("programs", ())
            for stream in program["streams"]
            if stream.get("coding") in _VIDEO_CODINGS
        } or {None}
        checks.append(
            (found == {want}, f"clip {name}: video attributes {_names(found)} (expected {target})")
        )
    for name, playlist in disc["playlists"].items():
        found = {
            _declared(stream.get("attr"))
            for item in playlist["items"]
            for stream in item["streams"]
            if stream.get("kind") == "video"
        } or {None}
        checks.append(
            (found == {want}, f"{name}.mpls: video attributes {_names(found)} (expected {target})")
        )
    for name, stream in disc["streams"].items():
        ics = (stream.get("ig") or {}).get("ics")
        if ics is not None:
            code = ics.get("frame_rate_code")
            checks.append(
                (code == rate, f"clip {name}: menu frame rate code {code} (expected {rate})")
            )
    return checks
