"""Copy of a video onto the disc without encoding it again: what its pictures must be.

A movie whose video already is a Blu-ray stream can go onto the disc as it is (a "remux"): only
its sound and its subtitles are made again, and the picture keeps its quality, bit for bit. But
then nothing makes it hold to the rules of the format, as x264 does when BDStyler encodes: they
must be read in the stream itself. The clip is made first (``ffmpeg -c:v copy``), then
:func:`scan_video` reads its video stream — the pictures as the transport stream carries them,
one PES packet each, as ffmpeg writes them — and :func:`copy_problems` says what keeps it off
the disc. The rules are those that bdmvkit's encoding follows (``bdmvkit.encode.video_args``,
x264 "bluray-compat"):

* H.264 Main or High, level 4.1 at most, 4:2:0 in 8 bits;
* 1920×1080 with square pixels, frames only (progressive), at the frame rate of the disc;
* at most 4 reference frames, at most 3 B pictures in a row;
* a NAL HRD that announces at most 40 Mbit/s and a 30 Mbit buffer;
* at least 4 slices in each picture (level 4.1 at 1920×1080);
* an IDR picture first, then a key picture — a random access point, an entry of the clip's
  EP map — at least every second, each of them an I picture; an access unit delimiter ahead of
  each picture; one SPS for the whole stream; no other layer or view (SVC, MVC 3D).

They come from x264's documentation and from knowledge of the format (docs/BLURAY_MENUS.md §8),
not from the specification: a copy stays **experimental** until a player has played it.

The chapters cannot become key pictures where the project places them, as an encoding makes
them: :func:`align_chapters` moves each one onto the nearest IDR picture that is a random access
point. bdmvkit puts each mark on the key picture nearest to the time it is given, and drops a
mark that falls on the same picture as the previous one; two chapters on the same IDR picture
would therefore shift the numbers of the following ones, and the menus would jump to the wrong
scene: :class:`ChapterAlignment` says so, and the copy is then refused.
"""

from __future__ import annotations

import bisect
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from bdstyler.bdmv.compliance import MAX_VIDEO_BIT_RATE
from bdstyler.bdmv.h264 import (
    H264Error,
    NalType,
    SliceType,
    Sps,
    nal_units,
    parse_slice_start,
    parse_sps,
)
from bdstyler.i18n import tr, trn
from bdstyler.models import FrameRate
from bdstyler.tasks import TaskContext

__all__ = [
    "VIDEO_PID",
    "ChapterAlignment",
    "VideoCopyError",
    "VideoScan",
    "align_chapters",
    "copy_problems",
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
_PROFILES = frozenset({77, 100})  # Main, High
_MAX_LEVEL_IDC = 41
_SIZE = (1920, 1080)
_MAX_REFERENCE_FRAMES = 4
_MAX_CPB_BITS = 30_000_000
_MIN_SLICES = 4
_MAX_B_RUN = 3
_CHROMA_NAMES = {0: "4:0:0", 1: "4:2:0", 2: "4:2:2", 3: "4:4:4"}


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
    #: The first picture is an IDR picture, and a random access point.
    starts_with_idr: bool = False
    #: PTS of the IDR pictures that are random access points: where a chapter can go.
    idr_entries: tuple[int, ...] = ()
    #: Longest time between two random access points, and from the last one to the last picture
    #: shown (to which one picture must be added).
    longest_gop: int = 0
    last_gop: int = 0
    #: Random access points that are not I pictures.
    entries_not_intra: int = 0
    #: (slices in a picture, pictures that have so many), by increasing number of slices.
    slices: tuple[tuple[int, int], ...] = ()
    longest_b_run: int = 0
    #: Pictures without an access unit delimiter in front.
    missing_delimiters: int = 0
    #: PES packets that carry no picture, or several.
    odd_packets: int = 0
    #: NAL units of another layer or view (SVC, MVC).
    other_layers: int = 0
    #: Slices whose header cannot be read.
    unreadable: int = 0


@dataclass(frozen=True, slots=True)
class ChapterAlignment:
    """Where the chapters of a copied movie go (:func:`align_chapters`)."""

    #: Starts in seconds from the first picture shown, on IDR pictures: what bdmvkit is given.
    times: tuple[float, ...]
    #: Largest move of a chapter, in seconds.
    largest_shift: float = 0.0
    #: Starts (seconds, as the project gives them) of two chapters that fall on the same picture.
    merged: tuple[float, float] | None = None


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
    scan: VideoScan, frame_rate: FrameRate, peak_limit: int = MAX_VIDEO_BIT_RATE
) -> list[str]:
    """Why the video of ``scan`` cannot go as it is onto a disc at ``frame_rate``, in words;
    empty if it can. ``peak_limit``: the highest peak rate (bit/s) that the stream may announce,
    40 Mbit/s unless the sound that goes with the movie takes room from the transport stream.
    """
    sps = scan.sps
    if not scan.pictures:
        return [tr("aucune image vidéo lisible")]
    if sps is None:
        if scan.sps_error is None:
            return [tr("aucun jeu de paramètres de séquence (SPS)")]
        error = scan.sps_error
        return [tr("jeu de paramètres de séquence illisible : {error}").format(error=error)]
    problems: list[str] = []
    if sps.profile_idc not in _PROFILES:
        problems.append(tr("profil {profile} non admis").format(profile=sps.profile))
    if sps.level_idc > _MAX_LEVEL_IDC:
        problems.append(tr("niveau {level} (4.1 au plus)").format(level=sps.level))
    if (sps.chroma_format_idc, sps.bit_depth_luma, sps.bit_depth_chroma) != (1, 8, 8):
        problems.append(
            tr("échantillonnage {chroma} en {bits} bits (4:2:0 en 8 bits attendu)").format(
                chroma=_CHROMA_NAMES.get(sps.chroma_format_idc, str(sps.chroma_format_idc)),
                bits=max(sps.bit_depth_luma, sps.bit_depth_chroma),
            )
        )
    if (sps.width, sps.height) != _SIZE:
        problems.append(
            tr("image de {width}×{height} (1920×1080 attendu)").format(
                width=sps.width, height=sps.height
            )
        )
    if sps.sar not in (None, (1, 1)):
        width, height = sps.sar
        problems.append(
            tr("pixels de rapport {width}:{height} (carrés attendus)").format(
                width=width, height=height
            )
        )
    if not sps.frame_mbs_only:
        problems.append(tr("codage entrelacé (images progressives attendues)"))
    if sps.max_num_ref_frames > _MAX_REFERENCE_FRAMES:
        problems.append(
            tr("{count} images de référence (4 au plus)").format(count=sps.max_num_ref_frames)
        )
    rate = sps.frame_rate
    if rate is not None and rate != Fraction(frame_rate.numerator, frame_rate.denominator):
        problems.append(
            tr("cadence de {rate} i/s annoncée par le flux ({disc} attendus)").format(
                rate=FrameRate(rate.numerator, rate.denominator).label, disc=frame_rate.label
            )
        )
    problems += _hrd_problems(sps, peak_limit)
    if scan.sps_changes:
        problems.append(tr("paramètres de séquence qui changent en cours de film"))
    if scan.other_layers:
        problems.append(tr("couches SVC ou vue MVC (3D) présentes"))
    problems += _picture_problems(scan, frame_rate)
    return problems


def align_chapters(chapters: Sequence[float], scan: VideoScan) -> ChapterAlignment:
    """``chapters`` (starts in seconds, increasing, the first at 0) moved each onto the nearest
    IDR picture that is a random access point — the earlier one if two are as near; unchanged
    if the stream has none (:func:`copy_problems` then refuses it).
    """
    first = scan.first_pts
    if first is None or not scan.idr_entries:
        return ChapterAlignment(tuple(chapters))
    entries = [(pts - first) / _TICKS for pts in scan.idr_entries]
    times: list[float] = []
    shift = 0.0
    merged: tuple[float, float] | None = None
    previous: int | None = None
    for number, chapter in enumerate(chapters):
        index = _nearest(entries, chapter)
        if index == previous and merged is None:
            merged = (chapters[number - 1], chapter)
        previous = index
        times.append(entries[index])
        shift = max(shift, abs(entries[index] - chapter))
    return ChapterAlignment(tuple(times), shift, merged)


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


def _hrd_problems(sps: Sps, peak_limit: int) -> list[str]:
    hrd = sps.nal_hrd
    if hrd is None:
        return [tr("aucun débit de crête ni tampon annoncé (HRD)")]
    problems: list[str] = []
    peak = max(hrd.bit_rates)
    if peak > peak_limit:
        if peak_limit < MAX_VIDEO_BIT_RATE:  # the sound that is kept takes room from the stream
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


def _picture_problems(scan: VideoScan, frame_rate: FrameRate) -> list[str]:
    problems: list[str] = []
    if not scan.starts_with_idr:
        problems.append(tr("ne commence pas par une image IDR"))
    few = sum(pictures for count, pictures in scan.slices if count < _MIN_SLICES)
    if few:
        problems.append(
            trn(
                "{count} image en moins de 4 tranches",
                "{count} images en moins de 4 tranches",
                few,
            ).format(count=few)
        )
    if scan.longest_b_run > _MAX_B_RUN:
        problems.append(
            tr("{count} images B à la suite (3 au plus)").format(count=scan.longest_b_run)
        )
    frame = _TICKS * frame_rate.denominator / frame_rate.numerator
    second = round(frame_rate.value) * frame  # bdmvkit's keyint: as many pictures as a second
    longest = max(scan.longest_gop, scan.last_gop + frame)
    if longest > second + 2:  # PTS are rounded to the tick
        problems.append(
            tr("{seconds:.3f} s entre deux images clés (1 s au plus)").format(
                seconds=longest / _TICKS
            )
        )
    counted = (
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
        self.first_pts: int | None = None
        self.last_pts: int | None = None
        self.starts_with_idr: bool | None = None  # None: no picture yet
        self.idr_entries: list[int] = []
        self.last_entry: int | None = None
        self.longest_gop = 0
        self.entries_not_intra = 0
        self.slices: Counter[int] = Counter()
        self.b_run = 0
        self.longest_b_run = 0
        self.missing_delimiters = 0
        self.odd_packets = 0
        self.other_layers = 0
        self.unreadable = 0

    def unit(self, data: bytearray, pts: int | None, entry: bool) -> None:
        """One PES packet: a picture, its delimiter first, maybe the parameter sets."""
        kinds: list[SliceType | None] = []  # type of the first slice of each picture
        counts: list[int] = []  # slices of each picture
        idr = delimiter = False
        self.video_bytes += len(data)
        for start, end in nal_units(data):
            kind = data[start] & 0x1F
            if kind == NalType.AUD and not counts:
                delimiter = True  # ahead of the picture (an SEI may come first: ffmpeg + libx264)
            elif kind in (NalType.SLICE, NalType.IDR):
                idr = idr or kind == NalType.IDR
                if end - start < 2:
                    self.unreadable += 1
                elif data[start + 1] & 0x80:  # first_mb_in_slice = 0: it opens a picture
                    kinds.append(self._slice_type(data, start, end))
                    counts.append(1)
                elif counts:
                    counts[-1] += 1
                else:  # the rest of a picture that started in another packet
                    self.unreadable += 1
            elif kind == NalType.SPS:
                self._sps(bytes(data[start:end]))
            elif kind in _LAYER_TYPES:
                self.other_layers += 1
        self.pictures += len(counts)
        self.slices.update(counts)
        if len(counts) != 1:
            self.odd_packets += 1
            return
        self._picture(kinds[0], idr, delimiter, pts, entry)

    def _picture(
        self, kind: SliceType | None, idr: bool, delimiter: bool, pts: int | None, entry: bool
    ) -> None:
        if not delimiter:
            self.missing_delimiters += 1
        self.b_run = self.b_run + 1 if kind is SliceType.B else 0
        self.longest_b_run = max(self.longest_b_run, self.b_run)
        if self.starts_with_idr is None:
            self.starts_with_idr = idr and entry
        if pts is not None:
            self.first_pts = pts if self.first_pts is None else min(self.first_pts, pts)
            self.last_pts = pts if self.last_pts is None else max(self.last_pts, pts)
        if not entry:
            return
        if kind not in (SliceType.I, SliceType.SI):
            self.entries_not_intra += 1
        if pts is None:
            return
        if self.last_entry is not None:
            self.longest_gop = max(self.longest_gop, pts - self.last_entry)
        self.last_entry = pts
        if idr:
            self.idr_entries.append(pts)

    def _slice_type(self, data: bytearray, start: int, end: int) -> SliceType | None:
        try:
            return parse_slice_start(data[start : min(end, start + _SLICE_HEAD)]).slice_type
        except H264Error:
            self.unreadable += 1
            return None

    def _sps(self, nal: bytes) -> None:
        if self.sps_bytes is None:
            self.sps_bytes = nal
            try:
                self.sps = parse_sps(nal)
            except H264Error as error:
                self.sps_error = str(error)
        elif nal != self.sps_bytes:
            self.sps_changes += 1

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
            starts_with_idr=bool(self.starts_with_idr),
            idr_entries=tuple(self.idr_entries),
            longest_gop=self.longest_gop,
            last_gop=last_gop,
            entries_not_intra=self.entries_not_intra,
            slices=tuple(sorted(self.slices.items())),
            longest_b_run=self.longest_b_run,
            missing_delimiters=self.missing_delimiters,
            odd_packets=self.odd_packets,
            other_layers=self.other_layers,
            unreadable=self.unreadable,
        )
