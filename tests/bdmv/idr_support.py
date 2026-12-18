"""What the tests of ``bdmv/idr_start.py`` share: clips whose pictures are written bit by bit
(``stream_support``), packed into packets (``clip_support``), and read back picture by picture.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from bdstyler.bdmv.h264_headers import SliceHeader

from .clip_support import ClipPicture, VideoUnit, bdav_clip, packets_of, video_units
from .stream_support import Coding, Pic, access_units, headers_of, kinds_of, stand_in

CODING = Coding()  # CABAC, 16 values of frame_num, 6 bits of lsb, 3 reference pictures
#: Ticks of the 90 kHz clock for one unit of ``Pic.poc`` (a picture is two of them).
STEP = 1875
FIRST_PTS = 900_000
#: The first picture of most of the streams: an I picture of order of display 16 (its lsb), which
#: the stream does not say is an IDR picture.
FIRST = Pic("I", poc=16, frame_num=5)


def open_gop(first: int = 16) -> list[Pic]:
    """What a cut at the I picture of an open GOP leaves: that picture (its order of display is
    ``first``), the two B pictures that follow it in the stream and precede it on the screen (the
    leading pictures), then three runs of a P picture and the two B pictures that precede it.
    """
    return [
        Pic("I", poc=first, frame_num=5),
        Pic("B", poc=first - 4, ref=False),
        Pic("B", poc=first - 2, ref=False),
        Pic("P", poc=first + 6),
        Pic("B", poc=first + 2, ref=False),
        Pic("B", poc=first + 4, ref=False),
        Pic("P", poc=first + 12),
        Pic("B", poc=first + 8, ref=False),
        Pic("B", poc=first + 10, ref=False),
        Pic("P", poc=first + 18),
    ]


def bulky(pictures: Sequence[Pic], size: int = 300) -> list[Pic]:
    """``pictures``, each with ``size`` bytes of slice data (a picture of its own): the PES packet
    of each takes several packets of the clip.
    """
    return [dataclasses.replace(pic, data=stand_in(n, size)) for n, pic in enumerate(pictures)]


def with_idr(*, idr_pic_id: int = 1) -> list[Pic]:
    """``open_gop`` followed by an IDR picture (whose order of display starts again) and four
    pictures that follow it.
    """
    return [
        *open_gop(),
        Pic("I", poc=0, idr=True, idr_pic_id=idr_pic_id, sets=True),
        Pic("B", poc=2, ref=False),
        Pic("P", poc=6),
        Pic("B", poc=4, ref=False),
        Pic("P", poc=12),
    ]


class Seen(NamedTuple):
    """A picture of a clip: its PES packet, its NAL unit types, the header of each slice."""

    unit: VideoUnit
    kinds: list[int]
    headers: list[SliceHeader]


@dataclass
class Built:
    """A clip that was written (``path``, which the code under test rewrites), a copy of it as it
    was written (``original``), and what it was written from.
    """

    path: Path
    original: Path
    pictures: list[Pic]
    coding: Coding
    units: list[bytes]

    def old(self) -> list[Seen]:
        return read(self.original, self.coding)

    def new(self) -> list[Seen]:
        return read(self.path, self.coding)

    def old_units(self) -> list[VideoUnit]:
        return video_units(packets_of(self.original))

    def new_units(self) -> list[VideoUnit]:
        return video_units(packets_of(self.path))

    def before(self) -> bytes:
        """The clip as it was written."""
        return self.original.read_bytes()


def timed(
    pictures: Sequence[Pic],
    units: Sequence[bytes],
    scale: int = 1,
    *,
    first_pts: int = FIRST_PTS,
    decoding_times: bool = True,
) -> list[ClipPicture]:
    """The pictures of a clip: the time of each from its order of display and its place in the
    order of decoding (``scale`` times as long) from ``first_pts``, a PCR in the first packet of
    every second one, the random access flag on the I pictures; no decoding time stamp if
    ``decoding_times`` is false. After an IDR picture, whose order of display starts again, the
    time goes on from the pictures that came before.
    """
    clip: list[ClipPicture] = []
    origin = latest = 0
    for number, (pic, unit) in enumerate(zip(pictures, units, strict=True)):
        if pic.idr and number:
            origin = latest + 2 - pic.poc
        latest = max(latest, origin + pic.poc)
        clip.append(
            ClipPicture(
                unit,
                pts=first_pts + (origin + pic.poc) * STEP * scale,
                dts=first_pts - 40_000 + number * 2 * STEP * scale if decoding_times else None,
                pcr=27_000_000 + 1000 * number if number % 2 == 0 else None,
                rai=pic.kind == "I",
            )
        )
    return clip


def build(
    tmp_path: Path,
    pictures: Sequence[Pic],
    coding: Coding = CODING,
    *,
    sets: tuple[bytes, bytes] | None = None,
    edit: Callable[[list[bytes]], None] | None = None,
    stamps: Callable[[list[ClipPicture]], None] | None = None,
    patch: Callable[[bytearray], None] | None = None,
    scale: int = 1,
    first_pts: int = FIRST_PTS,
    decoding_times: bool = True,
    **options: object,
) -> Built:
    """Writes a clip of ``pictures`` in ``tmp_path/work``, and a copy of it in
    ``tmp_path/original``. ``edit`` may change the access units before they are packed, ``stamps``
    the pictures of the clip (their time stamps, PCR and random access flag) before they are
    written, ``patch`` the bytes of the clip after; ``scale``, ``first_pts`` and
    ``decoding_times``: see ``timed``; ``options``: those of ``bdav_clip``.
    """
    units = access_units(pictures, coding, sets=sets)
    if edit:
        edit(units)
    (tmp_path / "work").mkdir()
    (tmp_path / "original").mkdir()
    stamped = timed(pictures, units, scale, first_pts=first_pts, decoding_times=decoding_times)
    if stamps:
        stamps(stamped)
    path = bdav_clip(tmp_path / "work" / "clip.m2ts", stamped, **options)  # type: ignore[arg-type]
    if patch:
        data = bytearray(path.read_bytes())
        patch(data)
        path.write_bytes(data)
    original = tmp_path / "original" / "clip.m2ts"
    original.write_bytes(path.read_bytes())
    return Built(path, original, list(pictures), coding, units)


def read(path: Path, coding: Coding) -> list[Seen]:
    """Each picture of the video of a clip."""
    return [
        Seen(unit, kinds_of(unit.picture), headers_of(unit.picture, coding))
        for unit in video_units(packets_of(path))
    ]


def numbers(path: Path, coding: Coding) -> list[tuple[int, int, int | None]]:
    """(``nal_unit_type``, ``frame_num``, ``pic_order_cnt_lsb``) of the first slice of each
    picture of a clip.
    """
    return [
        (seen.headers[0].nal_unit_type, seen.headers[0].frame_num, seen.headers[0].poc_lsb)
        for seen in read(path, coding)
    ]


def leftovers(path: Path) -> list[str]:
    """The files in the folder of a clip besides it."""
    return sorted(entry.name for entry in path.parent.iterdir() if entry != path)


def rewritten(first: int, pictures: Sequence[Pic], coding: Coding) -> Callable[[list[bytes]], None]:
    """An ``edit`` for :func:`build` that writes the access units from the number ``first`` on
    again, from ``pictures``, with the parameter sets of ``coding``.
    """

    def edit(units: list[bytes]) -> None:
        units[first:] = access_units(pictures, coding)

    return edit


def renumbered(built: Built) -> list[SliceHeader]:
    """The first slice header of each picture of the new clip."""
    return [seen.headers[0] for seen in built.new()]


def weights_of(header: SliceHeader) -> str:
    """The bits of the ``pred_weight_table`` of a slice, as text."""
    bits = bin(int.from_bytes(header.rbsp, "big") | 1 << 8 * len(header.rbsp))[3:]
    return bits[header.weights_at : header.marking_at]
