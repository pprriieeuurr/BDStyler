"""Makes the first picture of a copied video an IDR picture, without encoding it again.

A video copied as it is (``bdmv/video_copy.py``) may start on an I picture that is not an IDR
picture: an encoder that codes *open* GOPs (x264's ``open-gop``) puts such pictures at every key
point, and a film cut there starts on one. A clip must start on an IDR picture: the disc places
its first chapter mark there, and a player starts decoding there (``VideoScan.starts_with_idr``).

What this module does is the cheapest change that makes the picture an IDR picture, and no more
(§ 7.4.1.2.4, 7.4.3, 8.2.1 and 8.2.5 of ITU-T H.264):

* the slices of the first picture (all I slices of a reference picture) become IDR slices: NAL
  unit type 5, an ``idr_pic_id``, ``frame_num`` 0, the order of display 0, the marking of an IDR
  picture;
* the pictures that follow it in the stream but precede it in the order of display (the *leading*
  pictures, which refer to what the cut removed and cannot be shown) are left out;
* the numbers of the pictures that follow are made again, up to the next IDR picture (or to the end
  of the video): ``frame_num`` goes on from 0 over the pictures that are kept, ``pic_order_cnt_lsb``
  counts from the first picture, and the operations that name pictures (the marking, the reordering
  of the reference lists) are rewritten for the new numbers;
* from the next IDR picture on, the clip is copied as it is.

The slice data is never decoded or changed (a CABAC slice keeps its bytes, a CAVLC slice is shifted
by the bits that its header gained or lost, if they make whole bytes: the samples of an I_PCM
macroblock, which the module cannot find without decoding, are padded up to a byte): the pictures
that remain are the very pictures of the source. What the module cannot prove it refuses, and the
clip is then left as it was: it takes whole frames (no fields, no MBAFF) of a video that is not
flagged as interlaced, an order of display of type 0, one set of parameters, no gap in
``frame_num``, marking by sliding window or by operations of type 1, no leading picture that a
picture which stays depends on, and, if it is coded in CAVLC, headers whose length changes by whole
bytes only (:class:`IdrStartRefused` says which).

A decoder (``ffmpeg`` given to :func:`make_first_picture_idr`) then shows the pictures of the clip
and of the new clip, which must be the same: a net for what the planner got wrong, not a proof of
every picture. It looks at the first seconds and at windows spread over the pictures that were
numbered again, each from an I picture (see ``_verify``); where the video gives it none to start
from, a window shows nothing of either clip and is left out.

Whatever the module refuses, it refuses with one error, :class:`IdrStartRefused`: a stream that
cannot be read, a header that does not parse and a check that fails or cannot run are all refusals,
and the only other errors that come out are those of the disk (:class:`OSError`) and of the
``check`` callback (a cancellation). A caller that copies a clip handles that one error by its name.

The clip is read once, one picture at a time (the memory that it takes does not depend on the
length of the clip), and written to a file next to it that replaces it when all is done. The time
stamps, the PCR and the random access flags of the pictures that stay are kept, the video
continuity counters are counted again, the other streams are copied as they are, and the clip
stays a whole number of 6144-byte units (32 source packets): what a disc needs.

The PCR that the leading pictures carried go with them: after the first picture, the next PCR is
the one of the first picture that stays that carries one, so that the time between two PCR grows
there by what the dropped pictures lasted. Measured on twelve real x264 films (2 to 13 pictures
dropped), the longest time between two PCR was 0.083 to 0.125 s in the clip that ffmpeg made, and
0.125 to 0.21 s with 2 or 3 pictures dropped, 0.29 s with 5 and 0.63 s with 13 in the clip made
here. A packet of its own that carried the PCR of a dropped picture was tried and not kept: it
brings the PCR back, but on the films whose first PCR after the IDR picture sits several pictures
later it makes the arrival times that the PCR give to the pictures that stay worse (a peak of 147
against 87 Mbit/s over 100 ms in one film, 208 against 85 in another). Not tried on a player.
"""

from __future__ import annotations

import io
import os
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from bdstyler.bdmv.h264 import (
    H264Error,
    NalType,
    Pps,
    SliceType,
    Sps,
    nal_units,
    parse_pps,
    parse_sps,
)
from bdstyler.bdmv.h264_headers import (
    MisalignedSlice,
    Modification,
    Operation,
    SliceHeader,
    parse_slice_header,
    rewrite_slice,
    sei_messages,
    sei_nal,
)
from bdstyler.bdmv.video_copy import VIDEO_PID
from bdstyler.encoders.runner import run_capture
from bdstyler.i18n import tr
from bdstyler.tasks import ToolError

__all__ = [
    "IdrStartRefused",
    "IdrStartResult",
    "first_picture_problem",
    "first_picture_refusal",
    "make_first_picture_idr",
]

_PACKET = 192  # source packet: 4 bytes of ATS, then 188 bytes of transport
_HEADER = 8  # the ATS and the header of the transport packet
_PAYLOAD = _PACKET - _HEADER
_SYNC = 0x47
_RANDOM_ACCESS = 0x40  # ``random_access_indicator``, in the flags of an adaptation field
_CHUNK_PACKETS = 16_384  # ≈ 3 MiB read at once
#: What is held in memory at once, a chunk of the clip apart. A picture is held whole, as one PES
#: packet: a longer one is not a picture (the buffer of a decoder, 30 MB at the highest level,
#: holds no more) and would not stream. Working on one takes eleven to twelve times its size,
#: whatever it holds (measured with tracemalloc on pictures of 4 and 12 MiB of data, CABAC and
#: CAVLC, made of zeros, which call for a byte of 3 at every other byte, or of start codes: 10.9 to
#: 12.3 times the PES packet): 350 to 400 MiB at this limit. The packets of
#: the other streams that wait for the next picture are held up to the same size, and the NAL
#: units of a picture (a slice for each row of macroblocks, 68 at 1080p, and a few more) up to a
#: number that no picture comes near.
_MAX_PICTURE = 32 << 20
_MAX_NAL_UNITS = 1 << 14
_ALIGNMENT = 32  # a clip is a whole number of units of 32 source packets (6144 bytes)
_NULL_PACKET = bytes((_SYNC, 0x1F, 0xFF, 0x10)) + b"\xff" * _PAYLOAD
_TICKS = 90_000  # PTS clock
#: The new clip is written next to the clip, under another name, and replaces it.
_SUFFIX = ".idr"
#: The share of the work that the writing of the new clip is, when it is then checked.
_REWRITE_SHARE = 0.9
#: The NAL units that a picture of the copy may hold (a slice, or what comes with it).
_SLICES = (NalType.SLICE, NalType.IDR)
_KNOWN = frozenset(
    {*_SLICES, NalType.SEI, NalType.SPS, NalType.PPS, NalType.AUD, NalType.END_OF_SEQUENCE}
    | {NalType.END_OF_STREAM, NalType.FILLER, NalType.SPS_EXTENSION}
)
#: The SEI messages that no longer say what is true of the picture of the copy: the recovery point
#: (7.4 of annex D: where a decoder may start, which the IDR picture now is) of the first picture,
#: and the marking that a picture repeats, in the numbers that it had.
_RECOVERY_POINT, _MARKING_REPETITION = 6, 7
_FIRST_SEI = frozenset({_RECOVERY_POINT, _MARKING_REPETITION})
_SEI = frozenset({_MARKING_REPETITION})
#: What the check decodes: windows of that many seconds, the first at the start of the video and,
#: where the pictures that were numbered again last more than two windows, up to ``_SAMPLES`` others
#: spread over them, each at an I picture (a decoder can only start at one, and ``ffmpeg`` seeks to
#: about the time that it is given, not to a picture: a window at any time shows nothing in a video
#: whose I pictures are further apart than the window is long); ``_LEAD``: how long before the I
#: picture a window starts, so that it starts before the picture in the order of decoding too (and
#: before it in the new clip, which starts later than the old one by the leading pictures).
#: ``ffmpeg`` may take ``_DECODE_TIMEOUT`` seconds to decode one.
_WINDOW = 3.0
_SAMPLES = 4
_LEAD = 0.5
_DECODE_TIMEOUT = 300.0

#: Leading pictures that a clip may have: a cut sits on the key picture of a GOP, and a GOP does
#: not hold more pictures that precede it in the order of display than the buffer holds pictures
#: (``MaxDpbFrames``, 16 at most). More means that the order of display was not derived right.
_MAX_LEADING = 16


class IdrStartRefused(ValueError):
    """The first picture of the clip cannot be made an IDR picture; ``reason`` says why, in words
    (the clip is left as it was).

    It is a ``ValueError`` of its own, like ``AtsError`` and ``PgsError``, and neither a
    ``VideoCopyError`` (the file is no BDAV stream) nor an ``FfmpegError`` (the tools of the check
    are folded into it): a caller that handles those two names this one too, and shows ``reason``,
    which is also ``str(error)``.

    ``parameters``: the first picture has no parameter sets (SPS, PPS) in front of it, which a
    video from a Matroska or an MP4 file does not (they are in the header of the file) and a
    second copy of it, with the sets written ahead of its key pictures, would have.

    ``already_idr``: the first picture is an IDR picture already. A clip whose examination says
    that it does not start on one (``VideoScan.starts_with_idr``) is then one whose first
    transport packet does not say that a player may start there (no random access indicator):
    nothing was wrong with the picture, and a caller must not say that it cannot become one.
    """

    def __init__(self, reason: str, *, parameters: bool = False, already_idr: bool = False) -> None:
        super().__init__(reason)
        self.reason = reason
        self.parameters = parameters
        self.already_idr = already_idr


@dataclass(frozen=True, slots=True)
class IdrStartResult:
    """What :func:`make_first_picture_idr` did."""

    #: Leading pictures that the new clip leaves out.
    dropped: int
    #: Pictures whose numbers were made again: the first, which became an IDR picture, and those
    #: that follow it up to the next IDR picture.
    renumbered: int
    #: Seconds from the first picture to the next IDR picture, where the numbers stop being made
    #: again; ``None``: the video has none, all of it was.
    until: float | None
    #: Seconds that the work took.
    seconds: float


# --------------------------------------------------------------------------- #
# The new numbers of the pictures
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class _Ref:
    """A short-term reference picture of the decoded picture buffer, in the numbers of the source.

    ``new_frame_num`` is the ``frame_num`` it has in the copy; ``None``: the copy leaves it out.
    """

    frame_num: int
    #: Order of display, counted from the first picture of the clip.
    poc: int
    new_frame_num: int | None


@dataclass(frozen=True, slots=True)
class _Numbers:
    """What the header of a slice of the copy says where the one of the source says something else
    (the arguments of :func:`bdstyler.bdmv.h264_headers.rewrite_slice`).
    """

    frame_num: int
    poc_lsb: int
    idr_pic_id: int | None = None
    modifications: tuple[tuple[Modification, ...], tuple[Modification, ...]] | None = None
    operations: tuple[Operation, ...] | None = None


def _msb(lsb: int, previous: tuple[int, int], max_lsb: int) -> int:
    """``PicOrderCntMsb`` of a picture, from the one and the ``pic_order_cnt_lsb`` of the previous
    reference picture (§ 8.2.1.1).
    """
    previous_msb, previous_lsb = previous
    if lsb < previous_lsb and previous_lsb - lsb >= max_lsb // 2:
        return previous_msb + max_lsb
    if lsb > previous_lsb and lsb - previous_lsb > max_lsb // 2:
        return previous_msb - max_lsb
    return previous_msb


def _check_parameter_sets(sps: Sps, pps: Pps) -> None:
    """Refuses the streams whose slice headers the copy does not know how to renumber."""
    if not sps.frame_mbs_only:
        raise IdrStartRefused(tr("vidéo signalée entrelacée (trames, MBAFF ou images entières)"))
    if sps.poc_type != 0:
        raise IdrStartRefused(
            tr("ordre d'affichage de type {kind} (seul le type 0 est géré)").format(
                kind=sps.poc_type
            )
        )
    if sps.gaps_in_frame_num_allowed:
        raise IdrStartRefused(tr("numérotation des images qui admet des trous"))
    if sps.separate_colour_plane:
        raise IdrStartRefused(tr("plans de couleur codés séparément"))
    if pps.num_slice_groups != 1:
        raise IdrStartRefused(tr("groupes de tranches (FMO)"))


def _picture_of(headers: Sequence[SliceHeader]) -> SliceHeader:
    """The first slice of a picture, once all its slices are known to belong to the same picture
    and to use nothing that the copy cannot rewrite.
    """
    head = headers[0]
    for header in headers:
        if header.slice_type in (SliceType.SP, SliceType.SI):
            raise IdrStartRefused(tr("tranches de commutation (SP ou SI)"))
        if header.redundant_pic_cnt:
            raise IdrStartRefused(tr("images redondantes"))
        if header.delta_poc_bottom:
            raise IdrStartRefused(tr("ordre d'affichage propre à la trame du bas"))
        if _picture_key(header) != _picture_key(head):
            raise _several()
    return head


def _already_idr() -> IdrStartRefused:
    return IdrStartRefused(tr("la première image est déjà une image IDR"), already_idr=True)


def _several() -> IdrStartRefused:
    return IdrStartRefused(
        tr("tranches qui ne vont pas ensemble, ou plusieurs images dans une même unité")
    )


def _picture_key(header: SliceHeader) -> tuple[object, ...]:
    """What the slices of a picture have in common (§ 7.4.1.2.4)."""
    return (
        header.frame_num,
        header.poc_lsb,
        header.nal_unit_type,
        bool(header.nal_ref_idc),
        header.idr_pic_id,
        header.adaptive_marking,
        header.operations,
    )


class _Renumbering:
    """The numbers of the pictures of the copy, from its first picture to the next IDR picture,
    worked out one picture at a time as the source comes (:meth:`start`, then :meth:`follow` for
    each picture, then :meth:`stop`).

    What it follows is the buffer of reference pictures *as the source has it* (``_dpb``: the first
    picture, the leading pictures that are left out, the pictures that stay, until the marking of
    the source removes them), and the copy has exactly the pictures of that buffer that stay: when
    the source takes one of them off, the copy does the same, by an operation of its own where the
    sliding window of the copy would not (the buffer of the copy holds fewer pictures, a window
    that is full for the source is not for the copy). That is what keeps each list of reference
    pictures of the copy what the source's was.
    """

    def __init__(self, sps: Sps, pps: Pps) -> None:
        _check_parameter_sets(sps, pps)
        self._max_frame_num = 1 << sps.log2_max_frame_num
        self._max_lsb = 1 << sps.log2_max_poc_lsb
        self._max_refs = max(sps.max_num_ref_frames, 1)
        self._cabac = pps.cabac
        #: ``idr_pic_id`` of the first picture of the copy.
        self._idr_pic_id = 0
        #: Pictures seen, in the order of the stream; leading pictures left out; pictures kept.
        self.pictures = 0
        self.dropped = 0
        self.kept = 0
        self._dpb: list[_Ref] = []
        #: The source: ``frame_num`` of the last reference picture, and what the order of display
        #: of the next one is counted from (``PicOrderCntMsb`` and ``pic_order_cnt_lsb`` of the
        #: last reference picture).
        self._frame_num = 0
        self._previous = (0, 0)
        #: The same for the copy.
        self._new_frame_num = 0
        self._new_previous = (0, 0)
        #: ``pic_order_cnt_lsb`` of the first picture, which the order of display is counted from.
        self._first_lsb = 0

    def start(self, headers: Sequence[SliceHeader]) -> list[_Numbers]:
        """The first picture, which becomes an IDR picture: the numbers of each of its slices."""
        head = _picture_of(headers)
        self.pictures = self.kept = 1
        if head.is_idr:
            raise _already_idr()
        if not head.nal_ref_idc:
            raise IdrStartRefused(tr("la première image n'est pas une image de référence"))
        if any(header.slice_type is not SliceType.I for header in headers):
            raise IdrStartRefused(tr("la première image n'est pas entièrement codée en I"))
        # the pictures that its marking takes off are before the cut: the IDR picture takes
        # everything off. Any other operation (a long-term picture, this one made long-term, all
        # pictures taken off) changes what the pictures that follow read, and is not carried over.
        self._unmarked(head)
        assert head.poc_lsb is not None  # order of display of type 0 (checked)
        self._first_lsb = head.poc_lsb
        self._previous = (0, head.poc_lsb)
        self._frame_num = head.frame_num
        self._dpb = [_Ref(head.frame_num, 0, 0)]
        self._idr_pic_id = self._first_idr_pic_id(head)
        return [_Numbers(frame_num=0, poc_lsb=0, idr_pic_id=self._idr_pic_id) for _ in headers]

    def _first_idr_pic_id(self, head: SliceHeader) -> int:
        """``idr_pic_id`` of the first picture of the copy. Its header gains that code and the two
        bits of the marking of an IDR picture, and loses the bits of the marking that it had. CABAC
        data does not care; CAVLC data moves with the end of the header, by whole bytes only (the
        slices are written so: see :func:`rewrite_slice`), so the first identifier whose code makes
        the header grow by whole bytes is taken: 7 for a marking by sliding window, which is one
        bit. Where there is none (a marking by operations has an even number of bits, the code of
        an identifier an odd one) it is 0, and the slices are refused when they are written.
        """
        if self._cabac:
            return 0
        marking = head.rest_at - head.marking_at
        for size in range(17):  # the first identifier that a code of 2 * size + 1 bits is for
            if (2 * size + 3 - marking) % 8 == 0:
                return (1 << size) - 1
        return 0

    def follow(self, headers: Sequence[SliceHeader]) -> list[_Numbers] | None:
        """A picture of the stream that is not an IDR picture: the numbers of each of its slices;
        ``None`` for a leading picture, which the copy leaves out.
        """
        head = _picture_of(headers)
        self.pictures += 1
        if head.frame_num != (self._frame_num + 1) % self._max_frame_num:
            raise IdrStartRefused(self._where(tr("trou dans la numérotation des images")))
        assert head.poc_lsb is not None  # order of display of type 0 (checked)
        msb = _msb(head.poc_lsb, self._previous, self._max_lsb)
        poc = msb + head.poc_lsb - self._first_lsb
        reference = bool(head.nal_ref_idc)
        self._frame_num = head.frame_num if reference else self._frame_num
        if reference:
            self._previous = (msb, head.poc_lsb)
        if poc < 0:
            self._leave_out(head, poc)
            return None
        return self._keep(headers, head, poc)

    def stop(self, idr_pic_id: int | None) -> None:
        """The next IDR picture of the stream, which the copy leaves as it is; ``idr_pic_id`` is
        its identifier, which matters if nothing but the first picture lies between the two.
        """
        # two IDR pictures in a row must tell themselves apart
        if self.kept == 1 and idr_pic_id == self._idr_pic_id:
            raise IdrStartRefused(tr("deux images IDR de suite portant le même identifiant"))

    # ------------------------------------------------------------------ pictures left out
    def _leave_out(self, head: SliceHeader, poc: int) -> None:
        self.dropped += 1
        if self.dropped > _MAX_LEADING:
            raise IdrStartRefused(
                tr("plus de {count} images avant la première dans l'ordre d'affichage").format(
                    count=_MAX_LEADING
                )
            )
        if not head.nal_ref_idc:
            return
        if any(ref.new_frame_num is not None for ref in self._mark(head)):
            raise IdrStartRefused(
                self._where(tr("une image retirée libère une image qui reste en mémoire"))
            )
        self._dpb.append(_Ref(head.frame_num, poc, None))

    # ------------------------------------------------------------------ pictures kept
    def _keep(self, headers: Sequence[SliceHeader], head: SliceHeader, poc: int) -> list[_Numbers]:
        reference = bool(head.nal_ref_idc)
        frame_num = (self._new_frame_num + 1) % self._max_frame_num
        lsb = poc % self._max_lsb
        msb = _msb(lsb, self._new_previous, self._max_lsb)
        if msb + lsb != poc:  # the order of display must come out of the new numbers
            raise IdrStartRefused(
                self._where(tr("ordre d'affichage qui ne se déduit pas des nouveaux numéros"))
            )
        modifications = [self._modifications(header, poc, frame_num) for header in headers]
        operations = None
        if reference:
            kept_before = sum(ref.new_frame_num is not None for ref in self._dpb)
            operations = self._operations(head, self._mark(head), frame_num, kept_before)
            self._dpb.append(_Ref(head.frame_num, poc, frame_num))
            if len(self._dpb) > self._max_refs:
                raise IdrStartRefused(self._where(tr("trop d'images de référence en mémoire")))
            self._new_frame_num = frame_num
            self._new_previous = (msb, lsb)
        self.kept += 1
        return [_Numbers(frame_num, lsb, None, mods, operations) for mods in modifications]

    def _operations(
        self, head: SliceHeader, removed: list[_Ref], frame_num: int, kept_before: int
    ) -> tuple[Operation, ...] | None:
        """The operations of the marking of a picture that stays, for the copy: those of the
        source, for the pictures of the copy that they take off; ``None``: the sliding window of
        the copy does what the source's did.
        """
        names = [ref for ref in removed if ref.new_frame_num is not None]
        if not head.adaptive_marking:
            # the window of the source took a picture off that the window of the copy would leave
            if names and kept_before < self._max_refs:
                return (self._operation(frame_num, names[0]),)
            return None
        return tuple(self._operation(frame_num, ref) for ref in names)

    def _operation(self, frame_num: int, ref: _Ref) -> Operation:
        assert ref.new_frame_num is not None
        return (1, (frame_num - ref.new_frame_num - 1) % self._max_frame_num)

    def _mark(self, head: SliceHeader) -> list[_Ref]:
        """The marking of a reference picture of the source: takes the pictures that it unmarks
        off the buffer, and returns them.
        """
        removed: list[_Ref] = []
        if head.adaptive_marking:
            for name in self._unmarked(head):
                ref = self._find(name)
                if ref is not None and ref not in removed:  # else: before the cut, not there
                    removed.append(ref)
        elif len(self._dpb) >= self._max_refs:
            removed.append(self._dpb[0])
        self._dpb = [ref for ref in self._dpb if ref not in removed]
        return removed

    def _unmarked(self, head: SliceHeader) -> list[int]:
        """``frame_num`` of each short-term picture that the operations of the marking of ``head``
        take off the buffer (§ 8.2.5.4.1); refuses an operation that does anything else.
        """
        names: list[int] = []
        for kind, *arguments in head.operations:
            if kind != 1:
                raise IdrStartRefused(
                    self._where(
                        tr("opération n° {kind} de gestion de la mémoire non gérée").format(
                            kind=kind
                        )
                    )
                )
            names.append((head.frame_num - arguments[0] - 1) % self._max_frame_num)
        return names

    def _find(self, frame_num: int) -> _Ref | None:
        return next((ref for ref in self._dpb if ref.frame_num == frame_num), None)

    # ------------------------------------------------------------------ reference lists
    def _modifications(
        self, header: SliceHeader, poc: int, frame_num: int
    ) -> tuple[tuple[Modification, ...], tuple[Modification, ...]] | None:
        """The reordering of the reference lists of a slice, for the copy, which must name the
        pictures that the source's names; also checks that the lists of the slice, as far as it
        uses them, hold the same pictures in the copy as in the source: none that the copy leaves
        out, and in the order that the copy makes of them (a decoder that holds fewer pictures may
        start from other lists: the second one is made from the first when they would be alike).
        """
        if header.slice_type not in (SliceType.P, SliceType.B):
            return None
        lists = self._initial_lists(header, poc, self._dpb)
        stays = [ref for ref in self._dpb if ref.new_frame_num is not None]
        # the lists that the copy starts from, if its buffer holds fewer pictures than the source's
        own = self._initial_lists(header, poc, stays) if len(stays) < len(self._dpb) else None
        translated: list[tuple[Modification, ...]] = []
        for number, operations in enumerate(header.modifications):
            names = self._names(header.frame_num, operations)
            targets = [self._find(name) for name in names]
            if any(target is None or target.new_frame_num is None for target in targets):
                raise IdrStartRefused(
                    self._where(tr("le réordonnancement des listes nomme une image qui manque"))
                )
            translated.append(self._translate(frame_num, [t for t in targets if t is not None]))
            if own is not None:
                size = header.num_ref_idx_active[number]
                final = self._reordered(lists[number], size, targets)
                if any(ref.new_frame_num is None for ref in final):
                    raise IdrStartRefused(
                        self._where(tr("une image s'appuie sur une image retirée"))
                    )
                if final != self._reordered(own[number], size, targets):
                    raise IdrStartRefused(
                        self._where(
                            tr("les listes de références changeraient sans les images retirées")
                        )
                    )
        if not any(translated):
            return None
        return translated[0], translated[1]

    def _names(self, frame_num: int, operations: tuple[Modification, ...]) -> list[int]:
        """``frame_num`` of the picture that each operation of a list names (§ 8.2.4.3.1)."""
        names: list[int] = []
        for kind, value in operations:
            if kind not in (0, 1):
                raise IdrStartRefused(
                    self._where(tr("réordonnancement des listes par image à long terme"))
                )
            step = value + 1
            frame_num = (frame_num - step if kind == 0 else frame_num + step) % self._max_frame_num
            names.append(frame_num)
        return names

    def _translate(self, frame_num: int, targets: list[_Ref]) -> tuple[Modification, ...]:
        """The operations that name ``targets`` one after the other, from the picture of number
        ``frame_num``, in the numbers of the copy.
        """
        operations: list[Modification] = []
        for target in targets:
            assert target.new_frame_num is not None
            if target.new_frame_num < frame_num:
                operations.append((0, frame_num - target.new_frame_num - 1))
            elif target.new_frame_num > frame_num:
                operations.append((1, target.new_frame_num - frame_num - 1))
            else:  # the same picture twice in a row: all the way round
                operations.append((0, self._max_frame_num - 1))
            frame_num = target.new_frame_num
        return tuple(operations)

    def _initial_lists(
        self, header: SliceHeader, poc: int, refs: list[_Ref]
    ) -> tuple[list[_Ref], list[_Ref]]:
        """The lists 0 and 1 of a slice before their reordering, for a decoder that holds the
        reference pictures ``refs`` (§ 8.2.4.2.1 and 8.2.4.2.3; no long-term picture).
        """
        if header.slice_type is SliceType.P:
            current = header.frame_num
            order = sorted(
                refs,
                key=lambda ref: (
                    ref.frame_num - self._max_frame_num
                    if ref.frame_num > current
                    else ref.frame_num
                ),
                reverse=True,
            )
            return order, []
        before = sorted((ref for ref in refs if ref.poc < poc), key=_poc, reverse=True)
        after = sorted((ref for ref in refs if ref.poc > poc), key=_poc)
        first, second = before + after, after + before
        if len(second) > 1 and second == first:
            second[0], second[1] = second[1], second[0]
        return first, second

    @staticmethod
    def _reordered(initial: list[_Ref], size: int, targets: list[_Ref | None]) -> list[_Ref]:
        """A list of ``size`` entries of the source, after the operations that name ``targets``
        (§ 8.2.4.3.1): each is put in the next place, the rest shifts, the entry that it was
        taken from goes.
        """
        entries = initial[:size]
        for place, target in enumerate(targets):
            assert target is not None
            entries.insert(place, target)
            for later in range(place + 1, len(entries)):
                if entries[later] is target:
                    del entries[later]
                    break
            del entries[size:]
        return entries

    def _where(self, reason: str) -> str:
        return tr("image {number} : {reason}").format(number=self.pictures, reason=reason)

    def refusal(self, reason: str) -> IdrStartRefused:
        """The refusal of the picture that is being worked on, for ``reason``."""
        return IdrStartRefused(self._where(reason))


def _poc(ref: _Ref) -> int:
    return ref.poc


# --------------------------------------------------------------------------- #
# Reading the clip: the PES packets of the video, and the packets of the other streams
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class _Unit:
    """A PES packet of the video (an access unit: one picture) and where it comes from."""

    #: Where its first source packet starts in the clip, and that packet whole.
    offset: int
    first: bytes
    #: Flags of the adaptation field of the first packet (random access, discontinuity, PCR) and
    #: the PCR; ``0`` and nothing if the packet has none.
    flags: int
    pcr: bytes
    #: The packets of the other streams that came since the first packet of the unit before.
    before: list[bytes]
    #: The PES packet: its header, then the bytes of the picture (``b""`` until it is complete).
    pes: bytes = b""


def _structure() -> IdrStartRefused:
    return IdrStartRefused(
        tr("flux de transport inhabituel (paquets, en-têtes PES ou champs d'adaptation)")
    )


class _Reader:
    """The video of a clip, one PES packet at a time, in constant memory (:meth:`units`); the
    packets of the other streams go with the unit that they precede.
    """

    def __init__(self, stream: BinaryIO, pid: int) -> None:
        self._stream = stream
        self._high, self._low = pid >> 8, pid & 0xFF
        #: Bytes read before the chunk that is being read.
        self._done = 0
        #: The packets of the other streams after the first packet of the last unit.
        self.trailing: list[bytes] = []

    def units(self) -> Iterator[_Unit]:
        others: list[bytes] = []
        unit: _Unit | None = None
        parts: list[bytes] = []
        held = 0  # bytes of the PES packet that is being read
        while chunk := self._stream.read(_PACKET * _CHUNK_PACKETS):
            if len(chunk) % _PACKET:
                raise _structure()
            for base in range(0, len(chunk), _PACKET):
                if chunk[base + 4] != _SYNC:
                    raise _structure()
                if chunk[base + 5] & 0x1F != self._high or chunk[base + 6] != self._low:
                    others.append(chunk[base : base + _PACKET])
                    if len(others) * _PACKET > _MAX_PICTURE:  # no picture comes, it seems
                        raise _structure()
                    continue
                start, flags, pcr = self._payload(chunk, base)
                piece = chunk[start : base + _PACKET]
                if not chunk[base + 5] & 0x40:  # the PES packet goes on
                    held += len(piece)
                    if unit is None or flags or held > _MAX_PICTURE:
                        raise _structure()
                    parts.append(piece)
                    continue
                if unit is not None:
                    unit.pes = b"".join(parts)
                    yield unit
                unit = _Unit(
                    self._done + base, chunk[base : base + _PACKET], flags, pcr, others, b""
                )
                others, parts, held = [], [piece], len(piece)
            self._done += len(chunk)
        if unit is not None:
            unit.pes = b"".join(parts)
            yield unit
        self.trailing = others

    @staticmethod
    def _payload(chunk: bytes, base: int) -> tuple[int, int, bytes]:
        """Where the payload of a packet of the video starts, and what its adaptation field holds
        (flags, PCR): only what a PES packet needs, the other fields would not survive the copy.
        """
        if chunk[base + 7] & 0xC0:  # scrambled
            raise _structure()
        control = chunk[base + 7] >> 4 & 3
        start = base + _HEADER
        flags, pcr = 0, b""
        if control == 3:
            length = chunk[start]
            if length:
                flags = chunk[start + 1]
                if flags & 0x0F or (flags & 0x10 and length < 7):  # OPCR, splicing, extension…
                    raise _structure()
                pcr = chunk[start + 2 : start + 8] if flags & 0x10 else b""
            start += 1 + length
        elif control != 1:  # no payload, or reserved
            raise _structure()
        if start > base + _PACKET:
            raise _structure()
        return start, flags, pcr


# --------------------------------------------------------------------------- #
# Writing the clip
# --------------------------------------------------------------------------- #
_PAYLOAD_ONLY = [bytes((0x10 | counter,)) for counter in range(16)]
_WITH_ADAPTATION = [bytes((0x30 | counter,)) for counter in range(16)]


def _adaptation(size: int, flags: int, pcr: bytes) -> bytes:
    """An adaptation field of ``size`` bytes (its length byte included) that holds ``flags`` and
    ``pcr``, and stuffing for the rest (§ 2.4.3.4 of ISO/IEC 13818-1).
    """
    if size < 2:
        return bytes(size)  # nothing, or a length of 0 (one byte of stuffing)
    return bytes((size - 1, flags)) + pcr + b"\xff" * (size - 2 - len(pcr))


class _Output:
    """The clip that is written: the video packets of the copy, which take their continuity
    counters from where the clip began, the packets of the other streams as they were, and in the
    end the null packets that make a whole number of units of 6144 bytes (32 source packets).
    """

    def __init__(self, file: BinaryIO, pid: int) -> None:
        self._file = file
        self._high, self._low = pid >> 8, pid & 0xFF
        self.packets = 0
        #: Continuity counter of the next video packet.
        self.counter = 0
        self._ats = bytes(4)

    def others(self, packets: list[bytes]) -> None:
        if packets:
            self._file.write(b"".join(packets))
            self.packets += len(packets)
            self._ats = packets[-1][:4]

    def unit(self, unit: _Unit, pes: bytes) -> None:
        """The PES packet ``pes`` in the source packets of ``unit``'s first packet: the same ATS,
        the same adaptation field (random access, PCR) in the first, stuffing in the last.
        """
        first = unit.first
        start = first[:4] + b"\x47"
        priority = first[5] & 0x20
        header = start + bytes((priority | self._high | 0x40, self._low))
        follow = start + bytes((priority | self._high, self._low))
        flags, pcr = unit.flags, unit.pcr
        view = memoryview(pes)
        pieces: list[bytes | memoryview] = []
        position = count = 0
        while position < len(pes):
            # the room of a packet is what its adaptation field leaves; the last packet is filled
            # up with stuffing in that field
            room = _PAYLOAD - (2 + len(pcr) if flags else 0)
            taken = min(len(pes) - position, room)
            size = _PAYLOAD - taken
            counters = _WITH_ADAPTATION if size else _PAYLOAD_ONLY
            pieces += (
                header,
                counters[(self.counter + count) & 15],
                _adaptation(size, flags, pcr),
                view[position : position + taken],
            )
            position += taken
            count += 1
            header, flags, pcr = follow, 0, b""
        self._file.write(b"".join(pieces))
        self.packets += count
        self.counter = (self.counter + count) & 15
        self._ats = first[:4]

    def copy_from(
        self,
        source: BinaryIO,
        unit: _Unit,
        size: int,
        progress: Callable[[float], None],
        check: Callable[[], None],
    ) -> None:
        """The rest of the clip, from the first packet of ``unit`` on, as it is: only the
        continuity counters of the video go on from those written, whatever the packets of the
        copy that precede were made of.
        """
        shift = (self.counter - unit.first[7]) & 15
        source.seek(unit.offset)
        done = unit.offset
        while chunk := source.read(_PACKET * _CHUNK_PACKETS):
            check()
            if shift:
                chunk = self._shifted(chunk, shift)
            self._file.write(chunk)
            self.packets += len(chunk) // _PACKET
            self._ats = chunk[-_PACKET : -_PACKET + 4]
            done += len(chunk)
            progress(done / size)

    def _shifted(self, chunk: bytes, shift: int) -> bytes:
        """``chunk`` with ``shift`` added to the continuity counter of each video packet."""
        buffer = bytearray(chunk)
        for base in range(0, len(buffer), _PACKET):
            if buffer[base + 5] & 0x1F == self._high and buffer[base + 6] == self._low:
                buffer[base + 7] = buffer[base + 7] & 0xF0 | (buffer[base + 7] + shift) & 0x0F
        return bytes(buffer)

    def finish(self) -> None:
        """Pads the clip with null packets up to a whole number of units of 6144 bytes: a clip
        that ends in the middle of one cannot be read to its end by a player.
        """
        padding = -self.packets % _ALIGNMENT
        self._file.write((self._ats + _NULL_PACKET) * padding)
        self.packets += padding


# --------------------------------------------------------------------------- #
# The pictures of the copy
# --------------------------------------------------------------------------- #
def _pts(header: bytes) -> int | None:
    """The PTS of a PES packet, from its header; ``None`` if it has none."""
    if not header[7] & 0x80 or len(header) < 14:
        return None
    return (
        (header[9] >> 1 & 7) << 30
        | (header[10] << 7 | header[11] >> 1) << 15
        | (header[12] << 7 | header[13] >> 1)
    )


def _split(pes: bytes) -> tuple[bytes, list[tuple[bytes, bytes]], bytes]:
    """A PES packet of the video cut into its header, its NAL units, and what follows the last one.
    Each NAL unit comes with the bytes that precede it in the byte stream (zeros and a start code):
    the shape of the stream is kept as it is.
    """
    if len(pes) < 9 or pes[:3] != b"\x00\x00\x01" or not 0xE0 <= pes[3] <= 0xEF:
        raise _structure()
    size = 9 + pes[8]
    payload = pes[size:]
    records: list[tuple[bytes, bytes]] = []
    end = 0
    for start, stop in nal_units(payload):
        if len(records) == _MAX_NAL_UNITS:  # a payload of start codes is not a picture
            raise _structure()
        records.append((payload[end:start], payload[start:stop]))
        end = stop
    if len(pes) < size or not records:
        raise _structure()
    return pes[:size], records, payload[end:]


def _with_size(header: bytes, payload: int) -> bytes:
    """The header of a PES packet whose payload is ``payload`` bytes: a packet that said how long
    it was says it again (video may leave it at 0 where 16 bits are too few).
    """
    if not header[4] and not header[5]:
        return header
    length = len(header) - 6 + payload
    return header[:4] + (length if length <= 0xFFFF else 0).to_bytes(2, "big") + header[6:]


def _without(nal: bytes, kinds: frozenset[int]) -> bytes | None:
    """A SEI NAL unit without its messages of the types ``kinds``; ``None`` if none is left."""
    messages = sei_messages(nal)
    kept = [message for message in messages if message[0] not in kinds]
    if len(kept) == len(messages):
        return nal
    return sei_nal(nal[0] >> 5 & 3, kept) if kept else None


class _Rewriter:
    """The pictures of the clip, one PES packet at a time (:meth:`feed`): each is numbered again
    by the planner and written, or left out.
    """

    def __init__(self, out: _Output) -> None:
        self._out = out
        #: The SPS and the PPS (NAL units, by type) of the sequence.
        self._sets: dict[int, bytes] = {}
        self._parameters: tuple[Sps, Pps] | None = None
        self._numbering: _Renumbering | None = None
        #: PES packets seen.
        self.pictures = 0
        #: PTS of the first picture, of the last one seen, of the first one that is shown (a
        #: leading picture is before the first one), and of the IDR picture where the renumbering
        #: stopped.
        self.first_pts: int | None = None
        self.last_pts: int | None = None
        self.earliest_pts: int | None = None
        self.stop_pts: int | None = None
        #: PTS of some I pictures of the copy after the first, at least ``_WINDOW`` seconds apart
        #: (the places where the check may start a window).
        self.restarts: list[int] = []

    @property
    def numbering(self) -> _Renumbering | None:
        return self._numbering

    def feed(self, unit: _Unit) -> bool:
        """Takes a PES packet; ``False`` if it is the next IDR picture, where the work stops (the
        packet is not taken).
        """
        self.pictures += 1
        header, records, tail = _split(unit.pes)
        kinds = [nal[0] & 0x1F for _, nal in records]
        pts = _pts(header)
        numbering = self._numbering
        if numbering is not None and self._parameters is not None and NalType.IDR in kinds:
            self._stop(numbering, self._parameters, records)
            self.stop_pts = pts
            return False
        for kind in kinds:
            if kind not in _KNOWN:
                raise IdrStartRefused(tr("unité NAL de type {kind} non gérée").format(kind=kind))
        sps, pps = self._parameter_sets(records, kinds)
        slices = [index for index, kind in enumerate(kinds) if kind in _SLICES]
        if not slices:
            raise _structure()
        if NalType.AUD in kinds[slices[0] :]:  # the delimiter of the next picture
            raise _several()
        headers = [parse_slice_header(records[index][1], sps, pps) for index in slices]
        if any(header.pps_id != pps.pps_id for header in headers):
            raise IdrStartRefused(tr("jeu de paramètres d'image introuvable"))
        first = numbering is None
        numbers: list[_Numbers] | None
        if numbering is None:
            if pts is None:  # the time of the first picture is what the work is told by
                raise _structure()
            if headers[0].is_idr:  # nothing to do, whatever the rest says: the planner is not asked
                raise _already_idr()
            numbering = self._numbering = _Renumbering(sps, pps)
            numbers = numbering.start(headers)
            # an IDR picture is a place where a player may start, which the first packet of the
            # source need not have said (``VideoScan.starts_with_idr`` wants it said)
            unit.flags |= _RANDOM_ACCESS
            self._out.counter = unit.first[7] & 15
            self.first_pts = pts
        else:
            numbers = numbering.follow(headers)
        if pts is not None:
            self.last_pts = pts if self.last_pts is None else max(self.last_pts, pts)
            self.earliest_pts = pts if self.earliest_pts is None else min(self.earliest_pts, pts)
            if numbers is not None and all(header.is_intra for header in headers):
                self._restart(pts)
        if numbers is not None:
            drop = _FIRST_SEI if first else _SEI
            pictures = dict(zip(slices, zip(headers, numbers, strict=True), strict=True))
            try:
                self._write(unit, header, records, tail, pictures, drop, sps, pps)
            except MisalignedSlice as exc:
                raise numbering.refusal(
                    tr("données CAVLC à décaler d'un nombre de bits qui n'est pas un multiple de 8")
                ) from exc
        return True

    def _restart(self, pts: int) -> None:
        """Notes the I picture of the copy at ``pts``, if the last one noted is a window behind."""
        last = self.restarts[-1] if self.restarts else self.first_pts
        assert last is not None
        if pts - last >= _WINDOW * _TICKS:
            self.restarts.append(pts)

    def _stop(
        self, numbering: _Renumbering, sets: tuple[Sps, Pps], records: list[tuple[bytes, bytes]]
    ) -> None:
        """The next IDR picture: reads its identifier, if the planner needs it."""
        idr_pic_id = None
        if numbering.kept == 1:
            slice_at = next(nal for _, nal in records if nal[0] & 0x1F == NalType.IDR)
            idr_pic_id = parse_slice_header(slice_at, *sets).idr_pic_id
        numbering.stop(idr_pic_id)

    def _parameter_sets(
        self, records: list[tuple[bytes, bytes]], kinds: list[int]
    ) -> tuple[Sps, Pps]:
        """The parameter sets of the picture: the ones of the sequence, which a picture may repeat
        but not change, and the first picture holds in front of its slices.
        """
        for (_, nal), kind in zip(records, kinds, strict=True):
            if kind in (NalType.SPS, NalType.PPS) and self._sets.setdefault(kind, nal) != nal:
                raise IdrStartRefused(
                    tr("jeux de paramètres qui changent en cours de route ou se multiplient")
                )
        if self._parameters is None:
            if NalType.SPS not in self._sets or NalType.PPS not in self._sets:
                raise IdrStartRefused(
                    tr("la première image n'est pas précédée de ses jeux de paramètres"),
                    parameters=True,
                )
            sps, pps = parse_sps(self._sets[NalType.SPS]), parse_pps(self._sets[NalType.PPS])
            if pps.sps_id != sps.sps_id:
                raise IdrStartRefused(tr("jeu de paramètres de séquence introuvable"))
            self._parameters = (sps, pps)
        return self._parameters

    def _write(
        self,
        unit: _Unit,
        header: bytes,
        records: list[tuple[bytes, bytes]],
        tail: bytes,
        pictures: dict[int, tuple[SliceHeader, _Numbers]],
        drop: frozenset[int],
        sps: Sps,
        pps: Pps,
    ) -> None:
        """The PES packet of a picture that stays, with the new numbers in its slices (``pictures``:
        the header and the new numbers of each slice, by the place of its NAL unit); the SEI
        messages of the types ``drop`` go.
        """
        parts: list[bytes] = []
        for index, (prefix, nal) in enumerate(records):
            if index in pictures:
                old, new = pictures[index]
                nal = rewrite_slice(
                    old, sps, pps, frame_num=new.frame_num, poc_lsb=new.poc_lsb,
                    idr_pic_id=new.idr_pic_id, modifications=new.modifications,
                    operations=new.operations, whole_bytes=True,
                )  # fmt: skip
            elif nal[0] & 0x1F == NalType.SEI:
                if (kept := _without(nal, drop)) is None:
                    continue
                nal = kept
            # a first NAL unit that goes leaves its zero byte to the next: an access unit begins so
            parts += (prefix if parts else records[0][0], nal)
        parts.append(tail)
        body = b"".join(parts)
        self._out.unit(unit, _with_size(header, len(body)) + body)


# --------------------------------------------------------------------------- #
# The work
# --------------------------------------------------------------------------- #
def _convert(
    source: BinaryIO,
    target: BinaryIO,
    size: int,
    pid: int,
    progress: Callable[[float], None],
    check: Callable[[], None],
    *,
    limit: int | None = None,
) -> _Rewriter:
    """Writes to ``target`` the clip ``source`` with its first picture made an IDR picture;
    stops after ``limit`` pictures, or at the next IDR picture, if it is given (the target is then
    not a clip: nothing of what follows is copied).
    """
    reader = _Reader(source, pid)
    out = _Output(target, pid)
    rewriter = _Rewriter(out)
    rest: _Unit | None = None
    try:
        for unit in reader.units():
            check()
            progress(unit.offset / size)
            out.others(unit.before)
            if not rewriter.feed(unit):
                if limit is not None:
                    return rewriter
                rest = unit
                break
            if limit is not None and rewriter.pictures >= limit:
                return rewriter
        else:
            out.others(reader.trailing)
        if rewriter.numbering is None:
            raise IdrStartRefused(tr("aucune image vidéo"))
        if rest is not None:
            out.copy_from(source, rest, size, progress, check)
    except H264Error as exc:
        raise IdrStartRefused(tr("flux H.264 illisible : {error}").format(error=exc)) from exc
    out.finish()
    return rewriter


def first_picture_problem(clip: Path, *, pid: int = VIDEO_PID, pictures: int = 64) -> str | None:
    """Why the first picture of ``clip`` could not be made an IDR picture, in words; ``None`` if
    nothing in its first ``pictures`` pictures is in the way. A quick look: it reads and works out
    as :func:`make_first_picture_idr` does, but stops there and writes nothing; what lies further
    on, a second set of parameters for one, only that function finds.
    """
    refusal = first_picture_refusal(clip, pid=pid, pictures=pictures)
    return None if refusal is None else refusal.reason


def first_picture_refusal(
    clip: Path, *, pid: int = VIDEO_PID, pictures: int = 64
) -> IdrStartRefused | None:
    """:func:`first_picture_problem`, with the refusal itself (``None`` if nothing is in the way):
    a caller that reads more than its words, :attr:`IdrStartRefused.parameters`, finds it here.
    """
    try:
        with clip.open("rb") as source:
            _convert(
                source,
                io.BytesIO(),
                clip.stat().st_size,
                pid,
                _ignore,
                _ignore_check,
                limit=pictures,
            )
    except IdrStartRefused as exc:
        return exc
    return None


def make_first_picture_idr(
    clip: Path,
    *,
    ffmpeg: str | None,
    pid: int = VIDEO_PID,
    progress: Callable[[float], None] | None = None,
    check: Callable[[], None] | None = None,
) -> IdrStartResult:
    """Makes the first picture of the video of ``clip`` (a BDAV clip, whose first picture is an I
    picture that is no IDR picture) an IDR picture, and the pictures that follow it numbered
    for that, as the module says. ``clip`` is replaced by the new clip when it is complete.

    Raises :class:`IdrStartRefused`, the clip untouched, if it cannot be done, whatever is wrong
    with the clip (the reason is in words); an :class:`OSError` where the disk fails, likewise.
    ``ffmpeg``: the program that decodes the video of the clip and of the new clip, to compare them
    (the same pictures, in the first seconds and, where the pictures that were numbered again last
    long, in windows spread over them; a sample, not every picture): the new clip replaces the old
    one only if they are alike. It has no default, so that the check is never left out by leaving
    the argument out: ``None`` says that no check is wanted, and the new clip is then what the
    numbers alone make it. ``progress`` takes the part of the work done, from 0 to 1; ``check`` is
    called at each picture and may raise (a cancellation): the work stops and the new clip is
    removed, whatever the exception.
    """
    started = time.monotonic()
    report = progress or _ignore
    note = check or _ignore_check
    size = clip.stat().st_size
    if not size or size % _PACKET:
        raise _structure()
    temporary = clip.with_name(clip.name + _SUFFIX)
    share = _REWRITE_SHARE if ffmpeg is not None else 1.0
    try:
        with clip.open("rb") as source, temporary.open("wb") as target:
            rewriter = _convert(source, target, size, pid, lambda done: report(done * share), note)
        numbering = rewriter.numbering
        assert numbering is not None  # a clip without picture is refused
        if ffmpeg is not None:
            _verify(
                ffmpeg,
                clip,
                temporary,
                rewriter,
                lambda done: report(share + (1 - share) * done),
                note,
            )
        os.replace(temporary, clip)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    report(1.0)
    until = None
    if rewriter.stop_pts is not None and rewriter.first_pts is not None:
        until = (rewriter.stop_pts - rewriter.first_pts) / _TICKS
    return IdrStartResult(numbering.dropped, numbering.kept, until, time.monotonic() - started)


def _ignore(_: float) -> None:
    pass


def _ignore_check() -> None:
    pass


# --------------------------------------------------------------------------- #
# The pictures of the copy are those of the clip
# --------------------------------------------------------------------------- #
def _decoded(
    ffmpeg: str, clip: Path, start: float, check: Callable[[], None]
) -> tuple[list[str], str]:
    """The md5 of each picture that ``ffmpeg`` decodes from ``start`` seconds on in the video of
    ``clip``, for ``_WINDOW`` seconds, in the order that it shows them; and what it reports.
    """

    def cancelled() -> bool:
        check()  # raises when a stop is asked
        return False

    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error"]
    command += ["-ss", f"{start:.3f}"] if start else []
    command += ["-i", str(clip), "-map", "0:v:0", "-t", f"{_WINDOW:g}"]
    command += ["-fps_mode", "passthrough", "-f", "framemd5", "-"]
    try:
        result = run_capture(command, timeout=_DECODE_TIMEOUT, cancel=cancelled)
    except ToolError as exc:  # no ffmpeg to run, or too slow: the pictures cannot be compared
        raise IdrStartRefused(tr("la relecture de contrôle de la vidéo a échoué")) from exc
    if result.returncode:
        raise IdrStartRefused(tr("la relecture de contrôle de la vidéo a échoué"))
    lines = result.stdout.decode("ascii", "replace").splitlines()
    return [
        line.rsplit(",", 1)[-1].strip() for line in lines if line[:1] != "#"
    ], result.stderr_tail


def _first_difference(old: list[str], new: list[str], slack: int) -> int | None:
    """``None`` if the pictures ``new`` are those of ``old``, to a shift of ``slack`` pictures at
    most (the two windows do not start on the same picture: the pictures that were left out stand
    in front of one); else the number of the first picture of ``new`` that differs, at the shift
    that matches the most. Nearly all the pictures of the longer window must be compared: a window
    that stops early (the decoder gave up) is not the same pictures. Nor is a window with no
    picture at all (``0``), against another that has none either: whether such a window is worth
    asking for is for the caller to say.
    """
    best = 0
    for shift in range(-slack, slack + 1):
        pairs = list(zip(old[max(shift, 0) :], new[max(-shift, 0) :], strict=False))
        equal = next((index for index, (o, n) in enumerate(pairs) if o != n), len(pairs))
        if equal == len(pairs) and len(pairs) >= max(1, max(len(old), len(new)) - 2 * slack):
            return None
        best = max(best, equal)
    return best


def _spread(restarts: Sequence[float], duration: float, lead: float) -> list[float]:
    """The windows that the check decodes beside the first: for each of the ``_SAMPLES`` places
    that cut ``duration`` seconds in equal parts, the start of a window (``lead`` seconds before
    the I picture, among ``restarts``, that is the nearest to the place); no two windows are the
    same. ``restarts``: the times of I pictures, in seconds from the first picture.
    """
    if not restarts:
        return []
    places = [duration * (k + 1) / (_SAMPLES + 1) for k in range(_SAMPLES)]
    nearest = {min(restarts, key=lambda at: abs(at - place)) for place in places}
    return sorted(at - lead for at in nearest)


def _verify(
    ffmpeg: str,
    original: Path,
    converted: Path,
    rewriter: _Rewriter,
    progress: Callable[[float], None],
    check: Callable[[], None],
) -> None:
    """Checks that ``converted`` shows the pictures of ``original`` (``IdrStartRefused`` if not):
    the first seconds, where the numbers were made again from nothing and the pictures were left
    out, and, if the pictures that were numbered again (up to the next IDR picture, or to the end
    of the video) last more than two windows, windows spread over them, each from an I picture. It
    looks at a sample: the pictures between the windows are not compared. The first window must
    show pictures, and the clip must be read without a word of complaint from the decoder there
    (the original cannot be: it begins in the middle of a GOP). A window further on where the
    decoder shows nothing of either clip is left out (it had no picture to start from, which says
    nothing of the clips); a window where it shows nothing of only one is a difference.
    """
    numbering = rewriter.numbering
    assert numbering is not None and rewriter.first_pts is not None
    assert rewriter.last_pts is not None and rewriter.earliest_pts is not None
    duration = (rewriter.last_pts - rewriter.first_pts) / _TICKS
    starts = [0.0]
    if duration > 2 * _WINDOW:
        restarts = [(pts - rewriter.first_pts) / _TICKS for pts in rewriter.restarts]
        # the leading pictures that the copy leaves out are before its first picture in time
        lead = _LEAD + (rewriter.first_pts - rewriter.earliest_pts) / _TICKS
        starts += _spread(restarts, duration, lead)
    for number, start in enumerate(starts):
        check()
        progress(number / len(starts))
        # the clip of ffmpeg starts at its first time stamp, which the original has a little before
        # the copy does: the same instant is not quite the same picture in both
        old, _ = _decoded(ffmpeg, original, start, check)
        new, complaints = _decoded(ffmpeg, converted, start, check)
        if start and not old and not new:
            continue  # no I picture to start from in either clip: there is nothing to compare
        if not start and complaints:
            raise IdrStartRefused(tr("la relecture de contrôle signale des erreurs de décodage"))
        difference = _first_difference(old, new, numbering.dropped + 2)
        if difference is not None:
            raise IdrStartRefused(
                tr("la relecture de contrôle diffère de l'original (image {number})").format(
                    number=difference + 1
                )
            )
    progress(1.0)
