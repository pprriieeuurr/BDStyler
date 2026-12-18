"""An independent judge of the numbering and the marking of the pictures of an H.264 stream, for the
integration tests of the clip that starts on an IDR picture (``bdmv/idr_start.py``).

It shares nothing with ``bdstyler.bdmv.h264`` and ``h264_headers``, which are what is tested: it
has its own reader of the Annex B stream, of the parameter sets and of the slice header, written
after ITU-T H.264 (7.3, 7.4.3 and 8.2), and its own account of the buffer of reference pictures;
the stream is taken from the clip by ffmpeg. It reads progressive frames, an order of display of
type 0 (or 2) and the marking by sliding window or by operations: what x264 makes.

What it says is what a decoder that starts on the first picture needs to find: an IDR picture
first, a ``frame_num`` that follows the one of the last reference picture, operations that unmark
pictures that the buffer holds, no more reference pictures than the SPS allows, orders of display
that follow the IDR picture and do not repeat.

ffmpeg and ffprobe must be in the PATH.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .copy_support import FFMPEG

_HIGH_PROFILES = {100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135}
#: Arguments (``ue(v)``) of each operation of the marking: 1 and 2 take one picture off the buffer
#: or make it a long-term one, 3 and 6 name a long-term index too, 4 gives a limit, 5 empties.
_OPERATION_ARGUMENTS = {1: 1, 2: 1, 3: 2, 4: 1, 5: 0, 6: 1}
_SLICE, _IDR = 1, 5


class _Bits:
    def __init__(self, data: bytes) -> None:
        self._value = int.from_bytes(data, "big")
        self._size = 8 * len(data)
        self._position = 0

    def u(self, count: int) -> int:
        assert self._position + count <= self._size, "the header is cut"
        self._position += count
        return self._value >> (self._size - self._position) & (1 << count) - 1

    def flag(self) -> bool:
        return bool(self.u(1))

    def ue(self) -> int:
        zeros = 0
        while not self.u(1):
            zeros += 1
        return (1 << zeros) - 1 + self.u(zeros)

    def se(self) -> int:
        number = self.ue()
        return (number + 1) // 2 if number % 2 else -(number // 2)


@dataclass(frozen=True)
class _Sps:
    sps_id: int
    chroma_format: int
    separate_planes: bool
    log2_max_frame_num: int
    poc_type: int
    log2_max_poc_lsb: int
    max_refs: int
    frame_mbs_only: bool


@dataclass(frozen=True)
class _Pps:
    pps_id: int
    sps_id: int
    bottom_poc: bool
    active_default: tuple[int, int]
    weighted: bool
    weighted_bipred: int
    redundant: bool


@dataclass(frozen=True)
class Picture:
    """The first slice of a picture, as far as its numbering and its marking go."""

    idr: bool
    ref_idc: int
    slice_type: int  # 0 P, 1 B, 2 I
    frame_num: int
    poc_lsb: int | None
    #: The operations of the marking, each with its arguments; ``None``: the sliding window.
    operations: tuple[tuple[int, ...], ...] | None


def _unescape(data: bytes) -> bytes:
    return data.replace(b"\x00\x00\x03", b"\x00\x00")


def _skip_scaling_list(bits: _Bits, size: int) -> None:
    last = following = 8
    for _ in range(size):
        if following:
            following = (last + bits.se() + 256) % 256
        last = following or last


def _sps(nal: bytes) -> _Sps:
    bits = _Bits(_unescape(nal[1:]))
    profile = bits.u(8)
    bits.u(16)  # constraint flags, level
    sps_id = bits.ue()
    chroma, separate = 1, False
    if profile in _HIGH_PROFILES:
        chroma = bits.ue()
        if chroma == 3:
            separate = bits.flag()
        bits.ue()  # bit depth of the luma
        bits.ue()  # and of the chroma
        bits.flag()  # lossless
        if bits.flag():  # scaling matrices
            for index in range(8 if chroma != 3 else 12):
                if bits.flag():
                    _skip_scaling_list(bits, 16 if index < 6 else 64)
    log2_frame_num = bits.ue() + 4
    poc_type = bits.ue()
    assert poc_type in (0, 2), "an order of display of type 1 is not read"
    log2_poc = bits.ue() + 4 if poc_type == 0 else 0
    max_refs = bits.ue()
    bits.flag()  # gaps in frame_num allowed
    bits.ue()  # width
    bits.ue()  # height
    return _Sps(sps_id, chroma, separate, log2_frame_num, poc_type, log2_poc, max_refs, bits.flag())


def _pps(nal: bytes) -> _Pps:
    bits = _Bits(_unescape(nal[1:]))
    pps_id, sps_id = bits.ue(), bits.ue()
    bits.flag()  # CABAC
    bottom_poc = bits.flag()
    assert not bits.ue(), "slice groups are not read"
    active = (bits.ue() + 1, bits.ue() + 1)
    weighted, bipred = bits.flag(), bits.u(2)
    for _ in range(3):
        bits.se()  # QP and chroma QP offsets
    bits.flag()  # deblocking filter control
    bits.flag()  # constrained intra prediction
    return _Pps(pps_id, sps_id, bottom_poc, active, weighted, bipred, bits.flag())


def _picture(nal: bytes, sets: dict[int, _Sps], pps_by_id: dict[int, _Pps]) -> tuple[int, Picture]:
    """The first macroblock of a slice, and what the header of the slice says of its picture."""
    ref_idc, kind = nal[0] >> 5 & 3, nal[0] & 31
    bits = _Bits(_unescape(nal[1:400])[:256])  # the header is short; the rest is the picture
    first_mb = bits.ue()
    slice_type = bits.ue() % 5
    assert slice_type in (0, 1, 2), "slices of switching are not read"
    pps = pps_by_id[bits.ue()]
    sps = sets[pps.sps_id]
    assert sps.frame_mbs_only, "fields are not read"
    if sps.separate_planes:
        bits.u(2)
    frame_num = bits.u(sps.log2_max_frame_num)
    if kind == _IDR:
        bits.ue()  # idr_pic_id
    poc_lsb = None
    if sps.poc_type == 0:
        poc_lsb = bits.u(sps.log2_max_poc_lsb)
        if pps.bottom_poc:
            bits.se()
    if pps.redundant:
        bits.ue()
    active = list(pps.active_default)
    if slice_type == 1:
        bits.flag()  # direct_spatial_mv_pred_flag
    if slice_type != 2 and bits.flag():  # num_ref_idx_active_override_flag
        active[0] = bits.ue() + 1
        if slice_type == 1:
            active[1] = bits.ue() + 1
    for _ in range(0 if slice_type == 2 else 1 + (slice_type == 1)):
        if bits.flag():  # ref_pic_list_modification_flag
            while bits.ue() != 3:
                bits.ue()
    if (pps.weighted and slice_type == 0) or (pps.weighted_bipred == 1 and slice_type == 1):
        chroma = sps.chroma_format != 0 and not sps.separate_planes
        bits.ue()  # luma_log2_weight_denom
        if chroma:
            bits.ue()
        for count in active[: 1 + (slice_type == 1)]:
            for _ in range(count):
                if bits.flag():
                    bits.se()
                    bits.se()
                if chroma and bits.flag():
                    for _ in range(4):
                        bits.se()
    operations: list[tuple[int, ...]] | None = None
    if ref_idc:
        if kind == _IDR:
            bits.flag()  # no_output_of_prior_pics_flag
            bits.flag()  # long_term_reference_flag
        elif bits.flag():  # adaptive_ref_pic_marking_mode_flag
            operations = []
            while operation := bits.ue():
                count = _OPERATION_ARGUMENTS[operation]
                operations.append((operation, *(bits.ue() for _ in range(count))))
    picture = Picture(
        kind == _IDR, ref_idc, slice_type, frame_num, poc_lsb,
        None if operations is None else tuple(operations),
    )  # fmt: skip
    return first_mb, picture


def _nal_units(stream: bytes) -> list[bytes]:
    """The NAL units of an Annex B stream, without their start codes and the zeros that end them."""
    starts = [match.end() for match in re.finditer(rb"\x00\x00\x01", stream)]
    ends = [start - 3 for start in starts[1:]] + [len(stream)]
    return [stream[start:end].rstrip(b"\x00") for start, end in zip(starts, ends, strict=True)]


def pictures_of(stream: bytes) -> tuple[_Sps, list[Picture]]:
    """The last sequence parameter set of ``stream`` and its pictures in the order of decoding
    (the first slice of each).
    """
    sps_by_id: dict[int, _Sps] = {}
    pps_by_id: dict[int, _Pps] = {}
    pictures: list[Picture] = []
    for nal in _nal_units(stream):
        kind = nal[0] & 31
        if kind == 7:
            sps = _sps(nal)
            sps_by_id[sps.sps_id] = sps
        elif kind == 8:
            pps = _pps(nal)
            pps_by_id[pps.pps_id] = pps
        elif kind in (_SLICE, _IDR):
            first_mb, picture = _picture(nal, sps_by_id, pps_by_id)
            if not first_mb:
                pictures.append(picture)
    return next(reversed(sps_by_id.values())), pictures


def problems_of(stream: bytes) -> list[str]:
    """What is wrong in the numbering and the marking of the pictures of ``stream``."""
    sps, pictures = pictures_of(stream)
    max_frame_num = 1 << sps.log2_max_frame_num
    max_lsb = 1 << sps.log2_max_poc_lsb
    problems: list[str] = []
    if not pictures or not pictures[0].idr:
        problems.append("the stream does not start with an IDR picture")
    short: list[int] = []  # frame_num of the short-term reference pictures, the oldest first
    previous: int | None = None  # frame_num of the last reference picture
    last_reference = (0, 0)  # PicOrderCntMsb and pic_order_cnt_lsb of the last reference picture
    shown: set[int] = set()
    first_poc: int | None = None  # the order of display of the last IDR picture
    for number, picture in enumerate(pictures):
        where = f"picture {number}"
        if picture.idr:
            short, previous, last_reference, shown = [], 0, (0, 0), set()
            if picture.frame_num:
                problems.append(f"{where}: an IDR picture of frame_num {picture.frame_num}")
        elif previous is not None and picture.frame_num != (previous + 1) % max_frame_num:
            wanted = (previous + 1) % max_frame_num
            problems.append(f"{where}: frame_num {picture.frame_num}, {wanted} expected")
        if picture.poc_lsb is not None:
            last_msb, last_lsb = last_reference
            msb = last_msb
            if picture.poc_lsb < last_lsb and last_lsb - picture.poc_lsb >= max_lsb // 2:
                msb += max_lsb
            elif picture.poc_lsb > last_lsb and picture.poc_lsb - last_lsb > max_lsb // 2:
                msb -= max_lsb
            order = msb + picture.poc_lsb
            if picture.idr:
                first_poc = order
            elif first_poc is not None and order < first_poc:
                problems.append(f"{where}: order of display {order}, before the IDR picture's")
            if order in shown:
                problems.append(f"{where}: order of display {order} used twice")
            shown.add(order)
            if picture.ref_idc:
                last_reference = (msb, picture.poc_lsb)
        if picture.ref_idc and not picture.idr:
            if picture.operations is None and len(short) >= sps.max_refs:  # the sliding window
                short.pop(0)
            for operation, *arguments in picture.operations or ():
                if operation != 1:
                    problems.append(f"{where}: operation {operation} is not read")
                    continue
                target = (picture.frame_num - arguments[0] - 1) % max_frame_num
                if target in short:
                    short.remove(target)
                else:
                    problems.append(f"{where}: an operation unmarks {target}: not in the buffer")
        if picture.ref_idc:
            short.append(picture.frame_num)
            previous = picture.frame_num
            if len(short) > sps.max_refs:
                problems.append(
                    f"{where}: {len(short)} reference pictures ({sps.max_refs} at most)"
                )
    return problems


def last_idr_access_unit(stream: bytes) -> bytes:
    """The bytes of ``stream`` from the access unit delimiter of its last IDR picture to the end
    (a delimiter in front of every picture is bdmvkit's setting).
    """
    idr = max(match.start() for match in re.finditer(rb"\x00\x00\x01[\x25\x45\x65]", stream))
    return stream[stream.rindex(b"\x00\x00\x01\x09", 0, idr) :]


def elementary_stream(clip: Path) -> bytes:
    """The video of ``clip`` as ffmpeg gives it, copied, in an Annex B stream."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip),
        "-map", "0:v:0", "-c", "copy", "-f", "h264", "-",
    ]  # fmt: skip
    return subprocess.run(command, capture_output=True, check=True, timeout=300).stdout


def marking_problems(clip: Path) -> list[str]:
    """What is wrong in the numbering and the marking of the pictures of the video of ``clip``."""
    return problems_of(elementary_stream(clip))


def decoder_complaints(clip: Path) -> list[str]:
    """What the H.264 decoder of ffmpeg says, errors and warnings, while it decodes all the video
    of ``clip`` (the time stamps that the muxer of the null output finds odd are not its business).
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "warning", "-i", str(clip),
        "-map", "0:v:0", "-f", "null", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=300)
    return [line for line in done.stderr.splitlines() if line.startswith("[h264")]
