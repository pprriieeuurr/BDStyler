"""Copy of a video onto the disc without encoding it again: what its pictures must be.

A movie whose video already is a Blu-ray stream can go onto the disc as it is (a "remux"): only
its sound and its subtitles are made again, and the picture keeps its quality, bit for bit. But
then nothing makes it hold to the rules of the format, as x264 does when BDStyler encodes: they
must be read in the stream itself. The clip is made first (``ffmpeg -c:v copy``), then
:func:`scan_video` reads its video stream — the pictures as the transport stream carries them,
one PES packet each, as ffmpeg writes them — and :func:`copy_problems` says what keeps it off
the disc. What a format asks of its stream is read from one table, :mod:`bdstyler.bdmv.copy_rules`
(a row for each format, rate and scan type, each number commented with its source); these rules
are the same for every format and stay here:

* H.264 Main or High, 4:2:0 in 8 bits;
* at most 3 B pictures in a row;
* a NAL HRD that announces at most 40 Mbit/s and a 30 Mbit buffer;
* an IDR picture first, then a key picture — a random access point, an entry of the clip's
  EP map — at least every second, each of them an I picture; an access unit delimiter ahead of
  each picture; one SPS for the whole stream; no other layer or view (SVC, MVC 3D);
* pictures coded whole, as frames: a stream of field pictures (PAFF) is refused. An SPS that
  allows interlaced coding (``frame_mbs_only_flag`` 0) does not say how each picture is coded
  (MBAFF frames, frames flagged interlaced and field pictures can follow one another under it),
  so the header of the first slice of each picture is read for its ``field_pic_flag``.

and the table gives, for each format, the size and the shape of the pixels, progressive or
interlaced coding (interlaced: the ``pic_struct`` of each picture), the level, the reference
frames, the slices of a picture and the number of pictures between key pictures. They come from
x264's Blu-ray settings as bdmvkit and BDStyler write them and from knowledge of the format
(docs/BLURAY_MENUS.md §8), not from the specification: a copy stays **experimental** until a
player has played it, and only 1080p at 23.976 has (docs/QUALIFICATION.md, G1 to G3).

A forced copy beyond the standard, 1080p at 50 or 59.94 pictures a second
(:data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`), keeps what the files of the title say of
it, which no disc does: Main or High at level 4.2 at most, 4:2:0 in 8 bits, progressive coding and
pictures at that rate, on average, over the whole clip. Its video takes on average no more than what
the stream of a disc has room for (40 Mbit/s, less beside a heavy sound that is kept).

The chapters cannot become key pictures where the project places them, as an encoding makes
them: :func:`align_chapters` moves each one onto the nearest key picture that a decoder can start
from — an IDR picture, or the I picture that opens a GOP without being one (an open GOP, which
x264 makes with ``open-gop``) when it says so by a recovery point SEI message and has in front of
its first slice the parameter sets that the slice names (the PPS, and the SPS of that PPS).
bdmvkit puts each mark on the key picture nearest to the time it is given, and drops a mark that
falls on the same picture as the previous one; two chapters on the same key picture would
therefore shift the numbers of the following ones, and the menus would jump to the wrong scene:
:class:`ChapterAlignment` says so, and the copy is then refused.
"""

from __future__ import annotations

import bisect
import itertools
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

from bdstyler.bdmv.compliance import MAX_VIDEO_BIT_RATE
from bdstyler.bdmv.copy_rules import (
    CopyRule,
    admitted_formats,
    describe_sizes,
    off_standard_rules,
    rules_for,
)
from bdstyler.bdmv.h264 import (
    AccessUnitHead,
    FieldSlice,
    H264Error,
    NalType,
    SliceStart,
    SliceType,
    Sps,
    access_unit_head,
    complementary_fields,
    nal_units,
    parse_field,
    parse_slice_start,
    parse_sps,
)
from bdstyler.bdmv.rate_conversion import steady
from bdstyler.i18n import tr, trn
from bdstyler.models import FrameRate, ScanType, VideoFormat
from bdstyler.tasks import TaskContext

__all__ = [
    "VIDEO_PID",
    "ChapterAlignment",
    "VideoCopyError",
    "VideoScan",
    "align_chapters",
    "copy_problems",
    "repeat_problem",
    "scan_after_idr_start",
    "scan_video",
]

#: PID of the main video stream in a clip (bdmvkit's ``formats.VIDEO_PID``).
VIDEO_PID = 0x1011
_PACKET = 192  # source packet: 4 bytes of ATS, then 188 bytes of transport
_SYNC = 0x47
_CHUNK_PACKETS = 16_384  # ≈ 3 MiB read at once
_START_CODE = b"\x00\x00\x01"
_TICKS = 90_000  # PTS clock
#: Bytes of a slice read for its first fields (``h264.parse_slice_start`` needs fewer).
_SLICE_HEAD = 48
_LAYER_TYPES = frozenset({NalType.PREFIX, NalType.SUBSET_SPS, NalType.SLICE_EXTENSION})
# What every format asks, as bdmvkit's x264 settings write it (see the module's docstring):
_PROFILES = frozenset({77, 100})  # Main, High
_MAX_CPB_BITS = 30_000_000
_MAX_B_RUN = 3
#: Ticks (one millisecond) that a gap between key pictures may exceed a second by. The
#: timestamps of a Matroska file are whole milliseconds: two of them, which the estimate of the
#: last GOP subtracts, are off by up to 90 ticks together, so that a stream whose GOPs are all
#: exactly a second long (30 pictures at 29.97) would be refused by a rounding. One picture lasts
#: 1500 ticks or more (at 60 pictures a second): a millisecond never lets an extra one through.
_KEY_SLACK = 90
_CHROMA_NAMES = {0: "4:0:0", 1: "4:2:0", 2: "4:2:2", 3: "4:4:4"}
#: Parameter sets that :class:`_Judge` keeps apart: a stream has two or three, and what is read is
#: held in constant memory.
_MAX_PARAMETER_SETS = 64


class VideoCopyError(ValueError):
    """The clip is not a readable BDAV stream (size, sync)."""


@dataclass(frozen=True, slots=True)
class VideoScan:
    """What the video stream of a clip is made of (:func:`scan_video`); times at 90 kHz."""

    pictures: int = 0
    #: Bytes of the stream (its PES packets without their headers): the room the video takes.
    video_bytes: int = 0
    #: The first SPS of the stream; ``None``: none, or ``sps_error`` says why it was not read.
    sps: Sps | None = None
    sps_error: str | None = None
    #: SPS that differ from the first one.
    sps_changes: int = 0
    #: PTS of the first and of the last picture shown: the first one is the time origin of the
    #: chapters, as bdmvkit counts them.
    first_pts: int | None = None
    last_pts: int | None = None
    #: PTS of the first picture in the order of the stream (the one that a clip that starts on an
    #: I picture that is not an IDR picture is made to start on: the pictures that lead it on the
    #: screen are left out).
    start_pts: int | None = None
    #: The first picture is an IDR picture, and a random access point.
    starts_with_idr: bool = False
    #: PTS of the IDR pictures that are random access points.
    idr_entries: tuple[int, ...] = ()
    #: PTS of the key pictures where a chapter can go, in the order of the stream: the IDR pictures
    #: of ``idr_entries``, and the random access points that are I pictures without being IDR
    #: pictures (the first picture of an open GOP) when a decoder can start there: a recovery
    #: point SEI message says that it can, and the parameter sets that its first slice names (the
    #: PPS, and the SPS of that PPS) are in the picture itself.
    chapter_entries: tuple[int, ...] = ()
    #: Random access points that are I pictures, not IDR pictures, and no place for a chapter: for
    #: want of a recovery point SEI message…
    entries_without_recovery: int = 0
    #: …or, with the message, for want of the SPS and the PPS that the picture needs in the
    #: picture itself (an encoder writes them with the IDR pictures only: x264 without
    #: ``repeat-headers``, from a Matroska or MP4 file, whose parameter sets are in the header of
    #: the file).
    entries_without_parameters: int = 0
    #: The first picture of the stream is one of those counted in ``entries_without_recovery`` or in
    #: ``entries_without_parameters``: a clip that starts there and is made to start on an IDR
    #: picture no longer has it among them (:func:`scan_after_idr_start`).
    start_without_recovery: bool = False
    start_without_parameters: bool = False
    #: Longest time between two random access points, and from the last one to the last picture
    #: shown (to which one picture must be added).
    longest_gop: int = 0
    last_gop: int = 0
    #: Random access points that are not I pictures.
    entries_not_intra: int = 0
    #: (slices in a picture, pictures that have so many), by increasing number of slices.
    slices: tuple[tuple[int, int], ...] = ()
    longest_b_run: int = 0
    #: Pictures that carry the same parameter set (SPS or PPS) twice, byte for byte, ahead of their
    #: first slice: not what an encoder writes. (Not a reason to refuse a copy, which accepts it;
    #: the second copy of a clip says by it whether a bitstream filter wrote the sets twice.)
    repeated_sets: int = 0
    #: The parameter sets of the stream, each once, as they are written; the first 64 of them if
    #: it has more, which a stream does not (one SPS and one PPS, as a rule). What the second copy
    #: of a clip is held to, so that it loses none of the first.
    parameter_sets: frozenset[bytes] = frozenset()
    #: Pictures without an access unit delimiter in front.
    missing_delimiters: int = 0
    #: Pictures whose delimiter is not the first NAL unit: ffmpeg puts the SEI message that
    #: x264 writes with its version ahead of the delimiter of the first picture. (Not a reason to
    #: refuse a copy, which accepts it; the second copy of a clip says by it whether a bitstream
    #: filter put anything ahead of the delimiters.)
    late_delimiters: int = 0
    #: PES packets that carry no picture, or several.
    odd_packets: int = 0
    #: NAL units of another layer or view (SVC, MVC).
    other_layers: int = 0
    #: Pictures coded as fields (PAFF): the first slice of the picture says ``field_pic_flag``.
    field_pictures: int = 0
    #: Slices whose header cannot be read.
    unreadable: int = 0


@dataclass(frozen=True, slots=True)
class ChapterAlignment:
    """Where the chapters of a copied movie go (:func:`align_chapters`)."""

    #: Starts in seconds from the first picture shown, on key pictures: what bdmvkit is given.
    times: tuple[float, ...]
    #: Largest move of a chapter, in seconds.
    largest_shift: float = 0.0
    #: Starts (seconds, as the project gives them) of two chapters that fall on the same picture.
    merged: tuple[float, float] | None = None
    #: Chapters that go onto a key picture that is not an IDR picture (an open GOP).
    open_gop: int = 0
    #: Largest time, in seconds, between two key pictures where a chapter can go; ``None`` if the
    #: stream has fewer than two: what tells how far apart two chapters must be to part.
    key_gap: float | None = None


def scan_video(
    path: Path, *, pid: int = VIDEO_PID, context: TaskContext | None = None
) -> VideoScan:
    """Reads the video stream ``pid`` of clip ``path``, in a single pass and constant memory.

    Raises :class:`VideoCopyError` if the file is not a sequence of synchronized 192-byte source
    packets. ``context``: progress (by bytes read) and cancellation.
    """
    size = path.stat().st_size
    if size % _PACKET:
        raise VideoCopyError(
            tr("« {name} » : taille qui n'est pas un multiple de {packet}.").format(
                name=path.name, packet=_PACKET
            )
        )
    step = (context or TaskContext()).window(
        0.0, 1.0, tr("Examen de la vidéo copiée : {name}").format(name=path.name)
    )
    judge = _Judge()
    high, low = pid >> 8, pid & 0xFF
    unit = bytearray()
    pts: int | None = None
    entry = started = False
    done = 0
    with path.open("rb") as stream:
        while chunk := stream.read(_PACKET * _CHUNK_PACKETS):
            view = memoryview(chunk)
            for base in range(0, len(chunk), _PACKET):
                if chunk[base + 4] != _SYNC:
                    raise VideoCopyError(
                        tr("« {name} » : paquet {number} non synchronisé.").format(
                            name=path.name, number=(done + base) // _PACKET
                        )
                    )
                flags = chunk[base + 5]
                if flags & 0x1F != high or chunk[base + 6] != low:
                    continue
                control = chunk[base + 7] >> 4 & 3
                start, end = base + 8, base + _PACKET
                random_access = False
                if control & 2:  # adaptation field: its flags say whether a key picture starts
                    length = chunk[start]
                    random_access = length > 0 and bool(chunk[start + 1] & 0x40)
                    start += 1 + length
                if not control & 1 or start >= end:
                    continue
                if not flags & 0x40:  # continuation of the PES packet
                    if started:
                        unit += view[start:end]
                    continue
                if started:
                    judge.unit(unit, pts, entry)
                header = start + 9 + chunk[start + 8] if start + 9 <= end else end + 1
                if chunk[start : start + 3] != _START_CODE or header > end:
                    judge.odd_packets += 1  # no PES header readable here
                    started = False
                    continue
                pts = _timestamp(chunk, start + 9) if chunk[start + 7] & 0x80 else None
                entry, started = random_access, True
                unit = bytearray(view[header:end])
            done += len(chunk)
            step(done / size if size else 1.0)
    if started:
        judge.unit(unit, pts, entry)
    return judge.result()


def copy_problems(
    scan: VideoScan,
    frame_rate: FrameRate,
    peak_limit: int = MAX_VIDEO_BIT_RATE,
    video_format: VideoFormat = VideoFormat.HD_1080,
    unchecked: bool = False,
    idr_start: bool = False,
    off_standard: bool = False,
    avchd: bool = False,
) -> list[str]:
    """Why the video of ``scan`` cannot go as it is onto a disc of ``video_format`` at
    ``frame_rate``, in words; empty if it can. The size, the pixels, the coding and the limits of
    the stream are those of its row in :mod:`bdstyler.bdmv.copy_rules`. ``peak_limit``: the
    highest peak rate (bit/s) that the stream may announce, 40 Mbit/s unless the sound that goes
    with the movie takes room from the transport stream, 16 Mbit/s at most on a DVD (``avchd``,
    which the sentence that refuses the peak then says). ``unchecked`` (a forced copy): only what
    keeps the disc from declaring the video, or from placing its chapters, is reported: a size
    that no row of the table has at the rate of the disc (the codec, the scan type and the rate
    of the disc were checked by the analysis), and a clip that does not start on an IDR picture,
    where the first chapter mark is and the others are put (:func:`align_chapters`). What the
    stream announces of itself — its profile, its level, its HRD, its slices, its key pictures,
    the rate of its timing information (a time base, often) — is left to the user's risk: the
    disc declares its own rate, and a player follows the timestamps of the transport stream.
    ``idr_start``: a clip that does not start on an IDR picture is no reason to report here: the
    caller makes its first picture one (:mod:`bdstyler.bdmv.idr_start`, a forced copy) or says
    why it cannot, in words of its own. ``off_standard``: the title is declared beyond the
    standard: ``frame_rate`` is its own rate, 50 or 59.94, the rows are those of
    :data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`, and even a forced copy is held to what
    the files of the title say of it (:func:`_beyond_problems`), ``peak_limit`` then bounding the
    average rate of the clip too.
    """
    sps = scan.sps
    if not scan.pictures:
        return [tr("aucune image vidéo lisible")]
    if sps is None:
        if scan.sps_error is None:
            return [tr("aucun jeu de paramètres de séquence (SPS)")]
        error = scan.sps_error
        return [tr("jeu de paramètres de séquence illisible : {error}").format(error=error)]
    rows = (off_standard_rules if off_standard else rules_for)(video_format, frame_rate)
    if not rows:
        return [
            tr("aucun format copiable à {rate} i/s sur ce disque (admis : {formats})").format(
                rate=frame_rate.label, formats=admitted_formats(video_format)
            )
        ]
    rule = next((each for each in rows if each.size == (sps.width, sps.height)), None)
    row = rule or rows[0]  # a size that has no row is judged by the first for the rest
    if unchecked:
        # the marks of the chapters are on key pictures, the first at the start of the clip: a clip
        # that starts on another picture would have more marks, or fewer, than the plan has chapters
        declared_problems = [] if rule is not None else [_size_problem(sps, rows)]
        if off_standard:  # what the files of the title say of it is checked
            declared_problems += _beyond_problems(scan, sps, row, frame_rate, peak_limit)
        if not scan.starts_with_idr and not idr_start:
            declared_problems.append(tr("ne commence pas par une image IDR"))
        return declared_problems
    rate = sps.frame_rate
    declared = Fraction(frame_rate.numerator, frame_rate.denominator)
    problems = _stream_problems(sps, row)
    if rule is None:
        problems.append(_size_problem(sps, rows))
    else:
        problems += _pixel_problems(sps, rule)
    problems += _coding_problems(sps, row)
    if sps.max_num_ref_frames > row.max_refs:
        problems.append(
            tr("{count} images de référence ({maximum} au plus)").format(
                count=sps.max_num_ref_frames, maximum=row.max_refs
            )
        )
    if rate is not None and rate != declared:
        problems.append(
            tr("cadence de {rate} i/s annoncée par le flux ({disc} attendus)").format(
                rate=_announced_rate(rate), disc=frame_rate.label
            )
        )
    problems += _hrd_problems(sps, peak_limit, avchd)
    if scan.sps_changes:
        problems.append(tr("paramètres de séquence qui changent en cours de film"))
    if scan.other_layers:
        problems.append(tr("couches SVC ou vue MVC (3D) présentes"))
    problems += _picture_problems(scan, frame_rate, row, idr_start)
    return problems


def align_chapters(
    chapters: Sequence[float], scan: VideoScan, *, rebased: bool = False
) -> ChapterAlignment:
    """``chapters`` (starts in seconds, increasing, the first at 0) moved each onto the nearest
    key picture of ``scan.chapter_entries`` — the earlier one if two are as near, as bdmvkit
    does — except the first, which stays at the start of the clip, where bdmvkit puts its first
    mark; unchanged if the stream has none, or if it does not start on one
    (:func:`copy_problems` then refuses it, forced or not). A chapter that ends on the picture of
    the previous one is reported (``merged``): bdmvkit would drop its mark.

    ``rebased``: as it would be of the clip that the first picture is made an IDR picture of
    (:mod:`bdstyler.bdmv.idr_start`), which has no picture that leads it on the screen and starts
    at it, where the first picture is a key picture: the clip is not made yet, and only its
    examination is looked at, for what forcing the copy would do.
    """
    first = scan.first_pts
    pictures = set(scan.chapter_entries)
    if rebased and scan.start_pts is not None:
        first = scan.start_pts
        pictures.add(first)
    if first is None or not pictures:
        return ChapterAlignment(tuple(chapters))
    entries = sorted((pts - first) / _TICKS for pts in pictures)
    idr = {(pts - first) / _TICKS for pts in scan.idr_entries}
    times = list(chapters[:1])
    shift = 0.0
    open_gop = 0
    merged: tuple[float, float] | None = None
    for number, chapter in enumerate(chapters[1:], 1):
        time = entries[_nearest(entries, chapter)]
        if time <= times[-1] and merged is None:
            merged = (chapters[number - 1], chapter)
        times.append(time)
        shift = max(shift, abs(time - chapter))
        open_gop += time not in idr
    gap = max((after - before for before, after in itertools.pairwise(entries)), default=None)
    return ChapterAlignment(tuple(times), shift, merged, open_gop, gap)


def scan_after_idr_start(scan: VideoScan) -> VideoScan:
    """``scan`` as the examination of its clip would find it once the first picture is made an
    IDR picture (:mod:`bdstyler.bdmv.idr_start`), as far as the chapters go, without making the
    clip. The picture that is shown first is then the one that starts the clip (the pictures that
    lead it on the screen are left out): a random access point and a key picture where a chapter
    can go whatever its messages and its parameter sets were, and no longer one of the I pictures
    counted for want of them. The other key pictures are as they were: the module numbers the
    pictures again and leaves their messages and their sets alone. Only what the places of the
    chapters depend on changes, so that :func:`align_chapters` of the result is what the converted
    clip gives (:func:`align_chapters` with ``rebased``, which does not tell the counts).
    ``scan`` is given back as it is if it starts on an IDR picture already or its first picture has
    no time stamp (the module refuses such a clip).
    """
    start = scan.start_pts
    if scan.starts_with_idr or start is None or not scan.pictures:
        return scan
    return replace(
        scan,
        starts_with_idr=True,
        first_pts=start,
        idr_entries=(start, *scan.idr_entries),
        chapter_entries=(start, *(pts for pts in scan.chapter_entries if pts != start)),
        entries_without_recovery=scan.entries_without_recovery - scan.start_without_recovery,
        entries_without_parameters=scan.entries_without_parameters - scan.start_without_parameters,
        start_without_recovery=False,
        start_without_parameters=False,
    )


def repeat_problem(first: VideoScan, second: VideoScan) -> str | None:
    """Why the clip of ``second`` cannot replace the one of ``first``, in words; ``None`` if it
    can. ``second`` is the examination of the same video copied a second time with the parameter
    sets repeated at its key pictures, so that the I pictures that open its GOPs (``first``
    counted ``entries_without_parameters`` of them) can host a chapter. It does, when the sets
    are there now and nothing else changed but the room they take: the same pictures, none with
    its delimiter further from the front than it was (the filters that repeat the sets may put the
    delimiter of the first picture, which ffmpeg writes behind a message of x264, in front), none
    with a set written twice where the first copy had it once, every parameter set of the first
    copy still there, key pictures in the same places — those that were fit and those that lacked
    the sets — and so the same findings of :func:`copy_problems`.
    """
    if second.entries_without_parameters:
        return trn(
            "{count} image I n'a toujours pas de jeux de paramètres",
            "{count} images I n'ont toujours pas de jeux de paramètres",
            second.entries_without_parameters,
        ).format(count=second.entries_without_parameters)
    if second.pictures != first.pictures:
        return tr("elle n'a pas les mêmes images ({before} images avant, {after} après)").format(
            before=first.pictures, after=second.pictures
        )
    if (
        second.missing_delimiters > first.missing_delimiters
        or second.late_delimiters > first.late_delimiters
    ):
        return tr("des images n'ont plus leur délimiteur d'unité d'accès en tête")
    if second.repeated_sets > first.repeated_sets:
        return trn(
            "{count} image porte un jeu de paramètres écrit deux fois",
            "{count} images portent un jeu de paramètres écrit deux fois",
            second.repeated_sets,
        ).format(count=second.repeated_sets)
    if lost := first.parameter_sets - second.parameter_sets:
        return trn(
            "{count} jeu de paramètres de la première copie n'est plus dans la seconde",
            "{count} jeux de paramètres de la première copie ne sont plus dans la seconde",
            len(lost),
        ).format(count=len(lost))
    # a first copy that has no parameter sets at all (a Matroska or an MP4 file whose film was cut
    # before its first IDR picture) gets them from the second: that is what it is made for
    if not first.parameter_sets:
        second = replace(second, sps=None, sps_error=None, parameter_sets=frozenset())
    same = replace(
        second,
        video_bytes=first.video_bytes,
        chapter_entries=first.chapter_entries,
        entries_without_parameters=first.entries_without_parameters,
        start_without_parameters=first.start_without_parameters,
        repeated_sets=first.repeated_sets,
        missing_delimiters=first.missing_delimiters,
        late_delimiters=first.late_delimiters,
    )
    fit = len(first.chapter_entries) + first.entries_without_parameters
    kept = set(first.chapter_entries) <= set(second.chapter_entries)
    if same != first or len(second.chapter_entries) != fit or not kept:
        return tr("elle diffère de la première par autre chose que les jeux de paramètres")
    return None


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
def _timestamp(data: bytes, offset: int) -> int:
    """PTS or DTS: 33 bits spread over 5 bytes, between marker bits."""
    return (
        (data[offset] >> 1 & 7) << 30
        | (data[offset + 1] << 7 | data[offset + 2] >> 1) << 15
        | (data[offset + 3] << 7 | data[offset + 4] >> 1)
    )


def _nearest(entries: Sequence[float], time: float) -> int:
    after = bisect.bisect_left(entries, time)
    if after == 0:
        return 0
    if after == len(entries) or time - entries[after - 1] <= entries[after] - time:
        return after - 1
    return after


def _level(level_idc: int) -> str:
    return f"{level_idc // 10}.{level_idc % 10}"


def _announced_rate(rate: Fraction) -> str:
    """The rate that a stream announces, for a message. The timing information of an SPS is data
    of the file, not a frame rate: it can be a time base (1000 or 90000 a second), or nonsense,
    which :class:`~bdstyler.models.FrameRate` would refuse, and the examination with it.
    """
    try:
        return FrameRate(rate.numerator, rate.denominator).label
    except ValueError:
        return f"{float(rate):.3f}"


def _stream_problems(sps: Sps, rule: CopyRule) -> list[str]:
    """The profile, the level and the sampling that the SPS announces, against the row."""
    problems: list[str] = []
    if sps.profile_idc not in _PROFILES:
        problems.append(tr("profil {profile} non admis").format(profile=sps.profile))
    if sps.level_idc > rule.max_level_idc:
        problems.append(
            tr("niveau {level} ({maximum} au plus)").format(
                level=sps.level, maximum=_level(rule.max_level_idc)
            )
        )
    if (sps.chroma_format_idc, sps.bit_depth_luma, sps.bit_depth_chroma) != (1, 8, 8):
        problems.append(
            tr("échantillonnage {chroma} en {bits} bits (4:2:0 en 8 bits attendu)").format(
                chroma=_CHROMA_NAMES.get(sps.chroma_format_idc, str(sps.chroma_format_idc)),
                bits=max(sps.bit_depth_luma, sps.bit_depth_chroma),
            )
        )
    return problems


def _beyond_problems(
    scan: VideoScan, sps: Sps, rule: CopyRule, frame_rate: FrameRate, peak_limit: int
) -> list[str]:
    """What stops a forced copy beyond the standard (``rule``, one of
    :data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`): its clip is declared at a format that no
    disc has, so what that says is checked in the stream itself, the profile, the level, the
    sampling, progressive coding and the pictures at the rate declared, and its video is checked to
    fit the stream of a disc (``peak_limit``). A forced copy of a format of the standard goes
    without all of this; this one keeps it.
    """
    problems = _stream_problems(sps, rule) + _coding_problems(sps, rule)
    if (uneven := _uneven_rate(scan, frame_rate)) is not None:
        problems.append(uneven)
    if (heavy := _heavy_rate(scan, frame_rate, peak_limit)) is not None:
        problems.append(heavy)
    return problems


def _pictures_a_second(scan: VideoScan) -> float | None:
    """The pictures a second that the clip shows on average, from its first to its last time;
    ``None``: it does not say when its pictures are shown.
    """
    if scan.pictures < 2 or scan.first_pts is None or scan.last_pts is None:
        return None
    span = scan.last_pts - scan.first_pts
    return (scan.pictures - 1) * _TICKS / span if span > 0 else None


def _uneven_rate(scan: VideoScan, frame_rate: FrameRate) -> str | None:
    """Why the pictures of the clip are not ``frame_rate`` a second on average, from their first
    to their last time: a variable-rate video (a phone's, a screen recording) or one with stretches
    left out, which the declaration of the clip would not be true of. ``None``: they are, or the
    clip does not say when its pictures are shown.
    """
    average = _pictures_a_second(scan)
    if average is None or steady(average, frame_rate.value):
        return None
    return tr("cadence variable : {average} i/s en moyenne dans la copie, {rate} annoncées").format(
        average=f"{average:.2f}", rate=frame_rate.label
    )


def _heavy_rate(scan: VideoScan, frame_rate: FrameRate, peak_limit: int) -> str | None:
    """Why the video of the clip takes more, on average, than ``peak_limit`` (bit/s): 40 Mbit/s,
    less beside a heavy sound that is kept, which the 48 Mbit/s that the clip information declares
    for the whole stream leave the picture. Cameras record 50 Mbit/s and more. ``None``: it does
    not. A forced copy does not read the peaks that the stream announces (its HRD): only the
    average is looked at. ``frame_rate``: the rate of the pictures where they have no times.
    """
    shown = _pictures_a_second(scan) or frame_rate.value
    average = scan.video_bytes * 8 * shown / scan.pictures
    if average <= peak_limit:
        return None
    return tr("débit de {rate:.1f} Mbit/s en moyenne dans la copie ({limit:.1f} au plus)").format(
        rate=average / 1_000_000, limit=peak_limit / 1_000_000
    )


def _pixel_problems(sps: Sps, rule: CopyRule) -> list[str]:
    """The shape of the pixels against the row: a stream that says nothing has square pixels."""
    expected = Fraction(*rule.sar)
    if sps.sar is None:
        if expected == 1:
            return []
        text = tr("forme des pixels non indiquée ({expected} attendu)")
        return [text.format(expected=f"{rule.sar[0]}:{rule.sar[1]}")]
    width, height = sps.sar
    if Fraction(width, height) == expected:
        return []
    if expected == 1:
        return [
            tr("pixels de rapport {width}:{height} (carrés attendus)").format(
                width=width, height=height
            )
        ]
    text = tr("pixels de rapport {width}:{height} ({expected} attendu)")
    return [text.format(width=width, height=height, expected=f"{rule.sar[0]}:{rule.sar[1]}")]


def _coding_problems(sps: Sps, rule: CopyRule) -> list[str]:
    """Progressive or interlaced coding against the row."""
    if rule.scan is not ScanType.INTERLACED:
        if sps.frame_mbs_only:
            return []
        return [tr("codage entrelacé (images progressives attendues)")]
    if sps.frame_mbs_only:
        return [tr("codage progressif (images entrelacées attendues)")]
    if rule.pic_struct_required and not sps.pic_struct_present:
        return [tr("structure des images (pic_struct) non annoncée, exigée en entrelacé")]
    return []


def _hrd_problems(sps: Sps, peak_limit: int, avchd: bool = False) -> list[str]:
    hrd = sps.nal_hrd
    if hrd is None:
        return [tr("aucun débit de crête ni tampon annoncé (HRD)")]
    problems: list[str] = []
    peak = max(hrd.bit_rates)
    if peak > peak_limit:
        if avchd:  # a DVD: AVCHD's own limit, less with a sound that takes room
            text = tr(
                "débit de crête de {rate:.1f} Mbit/s annoncé ({limit:.1f} au plus sur un disque "
                "AVCHD)"
            )
        elif peak_limit < MAX_VIDEO_BIT_RATE:  # the sound that is kept takes room from the stream
            text = tr(
                "débit de crête de {rate:.1f} Mbit/s annoncé ({limit:.1f} au plus avec le son "
                "gardé tel quel)"
            )
        else:
            text = tr("débit de crête de {rate:.1f} Mbit/s annoncé (40 au plus)")
        problems.append(text.format(rate=peak / 1_000_000, limit=peak_limit / 1_000_000))
    if max(hrd.cpb_sizes) > _MAX_CPB_BITS:
        problems.append(
            tr("tampon de {size:.1f} Mbit annoncé (30 au plus)").format(
                size=max(hrd.cpb_sizes) / 1_000_000
            )
        )
    return problems


def _size_problem(sps: Sps, rows: Sequence[CopyRule]) -> str:
    """The picture of ``sps`` has a size that none of ``rows`` (the rows of the disc's rate) has."""
    return tr("image de {width}×{height} ({sizes} attendu)").format(
        width=sps.width, height=sps.height, sizes=describe_sizes(rows)
    )


def _picture_problems(
    scan: VideoScan, frame_rate: FrameRate, rule: CopyRule, idr_start: bool = False
) -> list[str]:
    problems: list[str] = []
    if not scan.starts_with_idr and not idr_start:
        problems.append(tr("ne commence pas par une image IDR"))
    few = sum(pictures for count, pictures in scan.slices if count < rule.min_slices)
    if few:
        problems.append(
            trn(
                "{count} image en moins de {minimum} tranches",
                "{count} images en moins de {minimum} tranches",
                few,
            ).format(count=few, minimum=rule.min_slices)
        )
    if scan.longest_b_run > _MAX_B_RUN:
        problems.append(
            tr("{count} images B à la suite (3 au plus)").format(count=scan.longest_b_run)
        )
    frame = _TICKS * frame_rate.denominator / frame_rate.numerator
    second = rule.key_pictures * frame  # bdmvkit's keyint: as many pictures as a second
    longest = max(scan.longest_gop, scan.last_gop + frame)
    if longest > second + _KEY_SLACK:
        problems.append(
            tr("{seconds:.3f} s entre deux images clés (1 s au plus)").format(
                seconds=longest / _TICKS
            )
        )
    counted = (
        (
            scan.field_pictures,
            trn(
                "{count} image codée en trames séparées (« field pictures », PAFF) : seul le "
                "codage en images entières, MBAFF compris, est admis",
                "{count} images codées en trames séparées (« field pictures », PAFF) : seul le "
                "codage en images entières, MBAFF compris, est admis",
                scan.field_pictures,
            ),
        ),
        (
            scan.entries_not_intra,
            trn(
                "{count} image clé n'est pas une image I",
                "{count} images clés ne sont pas des images I",
                scan.entries_not_intra,
            ),
        ),
        (
            scan.missing_delimiters,
            trn(
                "{count} image sans délimiteur d'unité d'accès",
                "{count} images sans délimiteur d'unité d'accès",
                scan.missing_delimiters,
            ),
        ),
        (
            scan.odd_packets,
            trn(
                "{count} paquet PES sans image ou avec plusieurs",
                "{count} paquets PES sans image ou avec plusieurs",
                scan.odd_packets,
            ),
        ),
        (
            scan.unreadable,
            trn("{count} tranche illisible", "{count} tranches illisibles", scan.unreadable),
        ),
    )
    problems += [text.format(count=count) for count, text in counted if count]
    return problems


class _Judge:
    """What each picture of the stream says, gathered as the clip is read."""

    def __init__(self) -> None:
        self.pictures = 0
        self.video_bytes = 0
        self.sps: Sps | None = None
        self.sps_bytes: bytes | None = None
        self.sps_error: str | None = None
        self.sps_changes = 0
        self.current_sps: Sps | None = None  # the SPS in force where the clip is being read
        self.first_pts: int | None = None
        self.last_pts: int | None = None
        self.start_pts: int | None = None
        self.starts_with_idr: bool | None = None  # None: no picture yet
        self.idr_entries: list[int] = []
        self.chapter_entries: list[int] = []
        self.entries_without_recovery = 0
        self.entries_without_parameters = 0
        self.start_without_recovery = False
        self.start_without_parameters = False
        self.last_entry: int | None = None
        self.longest_gop = 0
        self.entries_not_intra = 0
        self.slices: Counter[int] = Counter()
        self.b_run = 0
        self.longest_b_run = 0
        self.repeated_sets = 0
        self.parameter_sets: set[bytes] = set()
        self.missing_delimiters = 0
        self.late_delimiters = 0
        self.odd_packets = 0
        self.other_layers = 0
        self.field_pictures = 0
        self.unreadable = 0
        #: A field alone in the packet before, and its slices: the next one may be the other
        #: field of its frame.
        self.lone_field: tuple[FieldSlice, int] | None = None

    def unit(self, data: bytearray, pts: int | None, entry: bool) -> None:
        """One PES packet: a picture, its delimiter first, maybe the parameter sets; the two
        fields of a frame, which a source may carry in one packet or in two, are one picture, as
        they are on a disc (:mod:`~bdstyler.bdmv.field_pairs` puts them in one).
        """
        kinds: list[SliceType | None] = []  # type of the first slice of each picture
        counts: list[int] = []  # slices of each picture
        fields: list[FieldSlice | None] = []  # the field that each picture is, if it is one
        delimited = False  # a delimiter since the last picture opened
        bare = 0  # pictures that follow another in the packet, with no delimiter ahead of them
        idr = False
        self.video_bytes += len(data)
        for start, end in nal_units(data):
            kind = data[start] & 0x1F
            if kind in (NalType.SLICE, NalType.IDR):
                idr = idr or kind == NalType.IDR
                if end - start < 2:
                    self.unreadable += 1
                elif data[start + 1] & 0x80:  # first_mb_in_slice = 0: it opens a picture
                    bare += bool(kinds) and not delimited
                    delimited = False
                    kinds.append(self._opening_slice(data, start, end))
                    fields.append(self._field(data, start, end))
                    counts.append(1)
                elif counts:
                    counts[-1] += 1
                else:  # the rest of a picture that started in another packet
                    self.unreadable += 1
            elif kind in (NalType.SPS, NalType.PPS):
                self._parameter_set(kind, bytes(data[start:end]))
            elif kind == NalType.AUD:
                delimited = True
            elif kind in _LAYER_TYPES:
                self.other_layers += 1
        if len(fields) == 2 and complementary_fields(fields[0], fields[1]):
            counts = [min(counts)]  # one frame, of the slices that each of its fields has
            self.missing_delimiters += bare  # each field is an access unit, its delimiter first
        before = self.lone_field
        self.lone_field = (
            (fields[0], counts[0]) if len(fields) == 1 and fields[0] is not None else None
        )
        if (
            before is not None
            and self.lone_field is not None
            and complementary_fields(before[0], self.lone_field[0])
        ):
            self.lone_field = None
            self._second_field(data, before[1], counts[0])
            return
        self.pictures += len(counts)
        self.slices.update(counts)
        if len(counts) != 1:
            self.odd_packets += 1
            return
        self._picture(kinds[0], idr, access_unit_head(data), pts, entry)

    def _second_field(self, data: bytearray, first: int, slices: int) -> None:
        """The second field of the frame of the packet before, in a packet of its own: no
        picture, B picture or time of its own, its delimiter looked at all the same.
        """
        self.slices[first] -= 1
        self.slices[min(first, slices)] += 1
        head = access_unit_head(data)
        if not head.delimiter:
            self.missing_delimiters += 1
        elif not head.delimiter_first:
            self.late_delimiters += 1
        self.repeated_sets += head.repeated

    def _picture(
        self, kind: SliceType | None, idr: bool, head: AccessUnitHead, pts: int | None, entry: bool
    ) -> None:
        if not head.delimiter:  # an SEI may come first: ffmpeg + libx264 do it to the first picture
            self.missing_delimiters += 1
        elif not head.delimiter_first:
            self.late_delimiters += 1
        self.repeated_sets += head.repeated
        self.b_run = self.b_run + 1 if kind is SliceType.B else 0
        self.longest_b_run = max(self.longest_b_run, self.b_run)
        first = self.starts_with_idr is None
        if first:
            self.starts_with_idr = idr and entry
            self.start_pts = pts
        if pts is not None:
            self.first_pts = pts if self.first_pts is None else min(self.first_pts, pts)
            self.last_pts = pts if self.last_pts is None else max(self.last_pts, pts)
        if not entry:
            return
        intra = kind in (SliceType.I, SliceType.SI)
        if not intra:
            self.entries_not_intra += 1
        if pts is None:
            return
        if self.last_entry is not None:
            self.longest_gop = max(self.longest_gop, pts - self.last_entry)
        self.last_entry = pts
        if idr:
            self.idr_entries.append(pts)
            self.chapter_entries.append(pts)
        elif intra:  # a P picture, as an intra refresh makes them, is no place for a chapter
            self._open_gop_entry(pts, head, first)

    def _open_gop_entry(self, pts: int, head: AccessUnitHead, first: bool) -> None:
        """A random access point that is an I picture without being an IDR picture, the first
        of an open GOP: a chapter can go there if a decoder can start there (§ D.2.8: a recovery
        point SEI message says that it can, with the parameter sets that its first slice names
        ahead of it).
        """
        if not head.recovery_point:
            self.entries_without_recovery += 1
            self.start_without_recovery = self.start_without_recovery or first
        elif not head.parameters:
            self.entries_without_parameters += 1
            self.start_without_parameters = self.start_without_parameters or first
        else:
            self.chapter_entries.append(pts)

    def _opening_slice(self, data: bytearray, start: int, end: int) -> SliceType | None:
        """The type of the slice that opens a picture; counts the pictures coded as fields."""
        try:
            opening: SliceStart = parse_slice_start(
                data[start : min(end, start + _SLICE_HEAD)], self.current_sps
            )
        except H264Error:
            self.unreadable += 1
            return None
        if opening.field_pic:
            self.field_pictures += 1
        return opening.slice_type

    def _field(self, data: bytearray, start: int, end: int) -> FieldSlice | None:
        """The field that the picture that starts with this slice is, if it is one."""
        if self.current_sps is None:
            return None
        return parse_field(bytes(data[start : min(end, start + _SLICE_HEAD)]), self.current_sps)

    def _parameter_set(self, kind: int, nal: bytes) -> None:
        if len(self.parameter_sets) < _MAX_PARAMETER_SETS:
            self.parameter_sets.add(nal)
        if kind == NalType.SPS:
            self._sps(nal)

    def _sps(self, nal: bytes) -> None:
        sps: Sps | None = None
        error: str | None = None
        try:
            sps = parse_sps(nal)
        except H264Error as exc:
            error = str(exc)
        if self.sps_bytes is None:  # the first one: what the checks of the copy are about
            self.sps_bytes, self.sps, self.sps_error = nal, sps, error
        elif nal != self.sps_bytes:
            self.sps_changes += 1
        if sps is not None:  # slices are read with the last one: a stream may change it
            self.current_sps = sps

    def result(self) -> VideoScan:
        last_gop = 0
        if self.last_pts is not None and self.last_entry is not None:
            last_gop = max(0, self.last_pts - self.last_entry)
        return VideoScan(
            pictures=self.pictures,
            video_bytes=self.video_bytes,
            sps=self.sps,
            sps_error=self.sps_error,
            sps_changes=self.sps_changes,
            first_pts=self.first_pts,
            last_pts=self.last_pts,
            start_pts=self.start_pts,
            starts_with_idr=bool(self.starts_with_idr),
            idr_entries=tuple(self.idr_entries),
            chapter_entries=tuple(self.chapter_entries),
            entries_without_recovery=self.entries_without_recovery,
            entries_without_parameters=self.entries_without_parameters,
            start_without_recovery=self.start_without_recovery,
            start_without_parameters=self.start_without_parameters,
            repeated_sets=self.repeated_sets,
            parameter_sets=frozenset(self.parameter_sets),
            longest_gop=self.longest_gop,
            last_gop=last_gop,
            entries_not_intra=self.entries_not_intra,
            slices=tuple(sorted((+self.slices).items())),
            longest_b_run=self.longest_b_run,
            missing_delimiters=self.missing_delimiters,
            late_delimiters=self.late_delimiters,
            odd_packets=self.odd_packets,
            other_layers=self.other_layers,
            field_pictures=self.field_pictures,
            unreadable=self.unreadable,
        )
