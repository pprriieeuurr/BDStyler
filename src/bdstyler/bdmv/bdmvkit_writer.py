"""BDMV folder writer based on the optional ``bdmvkit`` library.

``bdmvkit`` (LGPL-3.0-or-later, pure Python, no dependency) is young and its API is declared
experimental: this module is the **only** place that knows it, and it imports it *on demand*
(the rest of the application runs without it). The results of the spike that validated this
choice, its limits and the hardware risks are in docs/SPIKE_BDMVKIT.md.

Steps of :meth:`BdmvkitWriter.write`:

1. preliminary checks (requirements, supported plan, sources and images present, empty output)
   and analysis of the sources (``ffprobe``: video and audio streams, video duration, which
   every chapter must precede);
2. encoding of each movie into a compliant ``.m2ts`` clip (ffmpeg + x264 "bluray-compat"),
   or copy of its video as it is, examined then (see below);
3. adding the movies and the menus to ``bdmvkit.Disc``, then writing the folder (playlists,
   clip infos, ``index.bdmv``, ``MovieObject.bdmv``, IG streams of the menus);
4. **ATS correction** of each clip (:mod:`bdstyler.bdmv.ats`): ffmpeg writes arrival time
   stamps unrelated to time.

Step 2 does not call ``bdmvkit.encode.encode_clip`` (a blocking ``subprocess.run``, without
progress): :func:`_clip_command` builds **the same command** — same filters, x264 settings and
PIDs, from the functions of ``bdmvkit.encode``; a test checks this on the pinned version —
and :func:`~bdstyler.encoders.ffmpeg.run_ffmpeg` runs it: real progress for each movie and
immediate stop of ffmpeg on cancellation. Intended differences: the streams are designated
by their absolute index (``0:2``, the one from the analysis) and not by their rank (``0:a:1``),
which rules out cover images; and a picture whose pixels are not square (a copy of a DVD, HDV)
is first given the shape it is shown with (:data:`_SQUARE_PIXELS`), which ``fit_filter`` alone
does not do: it fits the pixels it counts, then declares them square.

Encoding of the movies (``DiscPlan.video_quality``): the standard one is bdmvkit's, at constant
quality (CRF 19); "high" lowers the CRF to 17 and changes nothing else (preset, x264 Blu-ray
settings, peak rate and buffer); "fit to disc" gives each movie the average rate that fills the
disc (``encode.video_args(bitrate=…)``): what the sound, the subtitles, the menus and the files
leave of it, shared by time — the computation of ``bdmvkit.plan.plan_disc``, which a test
compares —, computed again when writing from the lengths that the analysis of the sources
measures. A draft is encoded as such, whatever the encoding asked.

Copy of the video (``TitlePlan.copy_video``, **experimental**): the clip is made by the same
command, the picture copied as it is (``-c:v copy``) instead of fitted and encoded, its sound and
its subtitles as for an encoding. The clip made, :func:`~bdstyler.bdmv.video_copy.scan_video`
reads its video stream: if :func:`~bdstyler.bdmv.video_copy.copy_problems` finds what keeps it
off the disc, or if two chapters would fall on the same IDR picture
(:func:`~bdstyler.bdmv.video_copy.align_chapters`), the clip is deleted and the video encoded
after all, with a warning. The copies are made first: "fit to disc" then shares among the movies
to encode what the copies leave, as measured. A draft copies too (a copy is quicker than any
encoding).

Subtitles: each track of the plan arrives either as an already produced PGS stream (``.sup``
in the images folder, rendered from a text by ``core.pipeline``), or as a PGS stream of the
source. The latter is not taken straight from the video: ffmpeg would put each packet of the
source into one PES packet, and Matroska keeps a whole display set in a packet, without a DTS,
which a set-top player did not show (docs/QUALIFICATION.md, C11 on a Panasonic DP-UB150). It is
extracted into a ``.sup`` file of the working folder, one read of the video for all its PGS
tracks, and written again by :func:`~bdstyler.bdmv.pgs.rewrite_pgs`: the same pictures at the
same instants, one segment per PES packet, bounded, with the timestamps of the decoder model
(:meth:`BdmvkitWriter._own_subtitles`). Both kinds are then multiplexed as is (``-c:s copy``)
with the PID the playlists give them. The sound track and the subtitles chosen in a menu are
kept by the disc, which ``bdmvkit`` alone does not do: its navigation is completed while step 3
runs, and copies of PlayLists that list a chosen track first are added to the disc, for the
players that play or show the first track listed whatever number is asked for
(:mod:`bdstyler.bdmv.stream_memory`).

Music of a menu (``MenuPlan.music``, **experimental**): ``bdmvkit`` makes the clip of the menu as
long as the sound file it is given (its first audio track, encoded in AC-3 stereo), its picture
held all along, and the object of the menu plays it again from its start for as long as the menu
is shown; a silent menu stays a clip of one second whose last picture is held. A player starts a
PlayList again with a moment of black: the clip plays the music several times in a row, so that
it lasts at least :data:`MUSIC_AT_LEAST_S` (5 minutes), from a file of the working folder
(:meth:`BdmvkitWriter._looped_music`). And the button chosen stays chosen when the clip starts
again (:mod:`bdstyler.bdmv.kept_selection`). The length of each music is measured before
anything is encoded (:meth:`BdmvkitWriter._measured_music`). The clip is encoded by ``bdmvkit``
in step 3, without progress: about a quarter of its length on the development machine (75 s for
5 minutes), which the message of that step announces.

Writing the folder (step 3: encoding the menus, reading the clips) remains a blocking call of
``bdmvkit``: a cancellation requested during this step takes effect at its end.

Known limits of ``bdmvkit`` 0.8.0, reported by :meth:`BdmvkitWriter.unsupported`: 1080 disc
only (frame rates 23.976, 25 and 29.97; 1920×1080 menus).
"""

from __future__ import annotations

import importlib
import math
import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from bdstyler.bdmv.ats import AtsError, rewrite_ats
from bdstyler.bdmv.backend import WriteOptions, WriteResult
from bdstyler.bdmv.compliance import MAX_AC3_BIT_RATE
from bdstyler.bdmv.kept_selection import kept_selection
from bdstyler.bdmv.pgs import PgsError, rewrite_pgs
from bdstyler.bdmv.plan import (
    AudioPlan,
    ButtonPlan,
    Destination,
    DestinationKind,
    DiscPlan,
    MenuPlan,
    SubtitlePlan,
    TitlePlan,
)
from bdstyler.bdmv.stream_memory import remembered_streams
from bdstyler.bdmv.video_copy import VideoCopyError, align_chapters, copy_problems, scan_video
from bdstyler.encoders.ffmpeg import FfmpegError, pgs_extraction_command, run_ffmpeg
from bdstyler.encoders.ffprobe import ProbeError, probe_media
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.files import remove_tree
from bdstyler.i18n import join_list, tr, tr_noop, trn
from bdstyler.models import DiscType, MediaInfo, VideoQuality
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    CancelCheck,
    ProgressCallback,
    TaskContext,
    UnsupportedPlanError,
)

__all__ = ["MUSIC_AT_LEAST_S", "BdmvkitWriter", "music_plays"]

#: Frame rates accepted by ``Disc.add_title`` of bdmvkit 0.8.0 (1080 disc only).
_SUPPORTED_RATES = frozenset({(24000, 1001), (25, 1), (30000, 1001)})
_MENU_SIZE = (1920, 1080)
#: What bounds the size of a clip (bdmvkit 0.8.0, checked by a test): video at most 40 Mbit/s
#: with a 30 Mbit buffer (``formats.MAX_VIDEO_BPS``, ``VBV_BUFFER``); AC-3 encoded at 192 or
#: 448 kbit/s (stereo, more channels) by ``encode.audio_args``; LPCM in 16-bit stereo; the
#: transport stream's share (``plan.MUX_OVERHEAD``).
_MAX_VIDEO_BPS = 40_000_000
_VBV_BITS = 30_000_000
_AC3_BPS = (192_000, 448_000)
_LPCM_BPS = 1_536_000
_MUX_OVERHEAD = 1.08
#: Room allowed for what has no rate of its own: a subtitle stream (real ones stay far below),
#: a menu clip (one second of picture and its buttons), the navigation files of a movie, and
#: those of the disc with its file system.
_SUBTITLE_BPS = 256_000
_MENU_BYTES = 32_000_000
#: The picture of a menu with music, held as long as its clip lasts and encoded at constant
#: quality, a key frame a second: measured from 0.1 Mbit/s (a plain color) to 2 Mbit/s (a
#: detailed drawing) with bdmvkit 0.8.0. Only a picture of pure noise takes more (18 Mbit/s).
_MENU_PICTURE_BPS = 8_000_000
#: Shortest clip of a menu with music (s): its music played as many times in a row as it takes.
#: The object of the menu plays the clip again once it has ended, and a player starts it again
#: with a moment of black (docs/QUALIFICATION.md §5, test H2): the longer the clip, the rarer.
MUSIC_AT_LEAST_S = 300.0
_TITLE_FILES_BYTES = 2_000_000
_DISC_FILES_BYTES = 16_000_000
#: "Fit to disc", as ``bdmvkit.plan`` 0.8.0 computes it (checked by a test): the bytes of each disc
#: (25.025 and 50.05 GB), the share kept for the encoder missing its average, the most the
#: transport stream carries (the video of a movie leaves its sound room in it).
_DISC_BYTES = {DiscType.BD25: 25_025_000_000, DiscType.BD50: 50_050_000_000}
_RESERVE = 0.03
_MAX_TS_BPS = 48_000_000
#: Constant quality of the "high" encoding (bdmvkit's, the standard one: 19).
_HIGH_CRF = "17"
#: Shares of the overall progress: encoding of the movies (in proportion to their duration), then
#: writing of the folder, then ATS correction. A copy that is refused once its clip is examined
#: brings an encoding that these shares did not hold: :class:`_ClipsBar` plans the bar again.
_ENCODE_SHARE = 0.80
_DISC_SHARE = 0.92
#: Cost of a copy for the progress, against an encoding of the same length (ffmpeg copies the
#: picture and encodes the sound, then the clip is read again to be examined), and the share of
#: it that ffmpeg takes.
_COPY_COST = 0.1
_COPY_MUX_SHARE = 0.5
#: Smallest move of a chapter worth a word to the user (s).
_SHIFT_NOTED = 0.001
#: Filter put before ``encode.fit_filter``: a picture whose pixels are not square (a 16:9 DVD is
#: 720 × 576 pixels 64:45 wide, HDV 1440 × 1080 pixels 4:3 wide) is scaled, in one step, to the
#: size its *display* aspect takes in the frame, with square pixels; ``fit_filter`` then finds it
#: fitted and only pads it. Without it, the fit keeps the shape of the pixel grid and declares
#: its pixels square: a 16:9 DVD filled 1350 × 1080 of the frame. A picture with square pixels,
#: or pixels of an unknown shape (``sar`` is then 1), keeps its size: the filter does nothing.
_SQUARE_PIXELS = (
    "scale=w='if(eq(sar,1),iw,min(1920,max(2,2*round(1080*dar/2))))'"
    ":h='if(eq(sar,1),ih,min(1080,max(2,2*round(1920/dar/2))))',setsar=1"
)
#: Silence source: track requested for a file without sound (as ``encode_clip`` does).
_SILENCE = ("-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000")
_DRAFT_WARNING = tr_noop(
    "Mode brouillon : vidéo encodée en profil Baseline, NON conforme Blu-ray — ne pas graver."
)


def _action(destination: Destination, slugs: dict[int, str]) -> str:
    """Plan destination → bdmvkit action string (``title:1``, ``menu:m1``…)."""
    if destination.kind is DestinationKind.TITLE:
        return f"title:{destination.number}"
    if destination.kind is DestinationKind.CHAPTER:
        return f"chapter:{destination.number}:{destination.chapter}"
    if destination.kind is DestinationKind.MENU:
        return f"menu:{slugs[destination.number]}"
    return "stop"


def _button_arguments(
    button: ButtonPlan, slugs: dict[int, str]
) -> tuple[str | None, int | None, int | None]:
    """(action, audio, subtitles) of a ``MenuButton``: bdmvkit executes *one* jump, preceded by
    the settings; without a jump, a setting itself becomes the action (the button stays in the
    menu).
    """
    if button.jump is not None:
        return _action(button.jump, slugs), button.audio, button.subtitle
    if button.audio is not None:
        return f"audio:{button.audio}", None, button.subtitle
    if button.subtitle is not None:
        return (
            ("subtitle:off" if button.subtitle == 0 else f"subtitle:{button.subtitle}"),
            None,
            None,
        )
    return None, None, None


def _navigation(button: ButtonPlan) -> dict[str, str]:
    """Neighbors of a button; "does not move" is written by designating the button itself."""
    neighbors = button.neighbors
    return {
        "up": neighbors.up or button.id,
        "down": neighbors.down or button.id,
        "left": neighbors.left or button.id,
        "right": neighbors.right or button.id,
    }


@dataclass(frozen=True, slots=True)
class _ClipTrack:
    """Clip audio track: source stream (absolute index; ``None``: silence), codec, channels."""

    stream: int | None
    codec: str  # "ac3", "lpcm" or "copy" (stream copied as is)
    channels: int


@dataclass(frozen=True, slots=True)
class _ClipSubtitle:
    """Subtitle track of a clip: produced ``.sup`` stream, or PGS stream of the source (which
    :meth:`BdmvkitWriter._own_subtitles` turns into a ``.sup`` stream before any clip is made).
    """

    sup: Path | None = None
    stream: int | None = None


@dataclass(frozen=True, slots=True)
class _ClipJob:
    """What the analysis of the sources teaches us to encode a movie."""

    title: TitlePlan
    video_stream: int  # absolute index of the video stream (never a cover image)
    tracks: tuple[_ClipTrack, ...]
    duration_s: float  # video duration: it sets the end of the clip
    subtitles: tuple[_ClipSubtitle, ...] = ()
    video_bps: int | None = None  # average video rate ("fit to disc"); None: constant quality
    copy: bool = False  # the video copied as it is (``TitlePlan.copy_video``), not encoded


@dataclass(frozen=True, slots=True)
class _Copy:
    """A copied video that can go onto the disc."""

    chapters: tuple[float, ...]  # on its IDR pictures
    video_bps: int  # average rate, measured
    largest_shift: float  # largest move of a chapter (s)


def _clip_command(
    encode: Any,
    formats: Any,
    ffmpeg: str,
    job: _ClipJob,
    out: Path,
    *,
    fps: tuple[int, int],
    draft: bool,
    high: bool = False,
) -> list[str]:
    """ffmpeg command for a movie's clip: the one of ``bdmvkit.encode.encode_clip`` (0.8.0).

    The picture is fitted to the 1920×1080 frame, by its display aspect when its pixels are not
    square (:data:`_SQUARE_PIXELS`, which bdmvkit does not have); the encoded audio is padded
    with silence so that the video alone decides the end (``-t``: its duration); a track without
    a source stream becomes silence; chapter starts become key frames; each stream gets the PID
    that the playlists cite. The video is encoded at the job's average rate if it has one
    (``bitrate`` of ``encode_clip``), otherwise at constant quality: CRF 17 rather than 19 if
    ``high``.

    A video copied as it is (``job.copy``) is taken without a filter and copied (``-c:v copy``):
    no chapter becomes a key frame, the writing moves them onto the copy's IDR pictures.
    """
    title = job.title
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(title.source)]
    fit = f"{_SQUARE_PIXELS},{encode.fit_filter(fps)}"
    graph = [] if job.copy else [f"[0:{job.video_stream}]{fit}[v]"]
    sound: list[str] = []
    codecs: list[str] = []
    silence: int | None = None  # number of the "silence" input, added only once
    for k, track in enumerate(job.tracks):
        if track.stream is None:
            if silence is None:
                silence = command.count("-i")
                command += _SILENCE
            sound += ["-map", f"{silence}:a:0"]
        elif track.codec == "copy":
            sound += ["-map", f"0:{track.stream}"]
        else:
            graph.append(f"[0:{track.stream}]apad[a{k}]")
            sound += ["-map", f"[a{k}]"]
        codecs += encode.audio_args(track.codec, track.channels, k)
    subtitles: list[str] = []
    for subtitle in job.subtitles:  # produced .sup: inputs after the audio (as in bdmvkit)
        if subtitle.sup is not None:
            subtitles += ["-map", f"{command.count('-i')}:s:0"]
            command += ["-i", str(subtitle.sup)]
        else:
            subtitles += ["-map", f"0:{subtitle.stream}"]
    if graph:
        command += ["-filter_complex", ";".join(graph)]
    picture = ["-map", f"0:{job.video_stream}"] if job.copy else ["-map", "[v]"]
    command += [*picture, *sound, *subtitles]
    if job.copy:
        video = ["-c:v", "copy"]
    else:
        keys = [time for time in title.chapters if time > 0]
        rate = None if draft else job.video_bps
        video = encode.video_args(fps, formats.MAX_VIDEO_BPS, draft, keys, bitrate=rate)
        if high and not draft and rate is None:
            video = _with_crf(video, _HIGH_CRF)
    command += [*video, *codecs]
    if job.subtitles:
        command += ["-c:s", "copy"]
    command += ["-streamid", f"0:{formats.VIDEO_PID}"]
    for k in range(len(job.tracks)):
        command += ["-streamid", f"{1 + k}:{formats.AUDIO_PID + k}"]
    for k in range(len(job.subtitles)):
        command += ["-streamid", f"{1 + len(job.tracks) + k}:{formats.PG_PID + k}"]
    command += [
        "-t", f"{job.duration_s:.3f}", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
        "-mpegts_pmt_start_pid", str(formats.PMT_PID), str(out),
    ]  # fmt: skip
    return command


def _with_crf(video: list[str], crf: str) -> list[str]:
    """Options of ``encode.video_args`` at another constant quality, nothing else changed."""
    index = video.index("-crf")  # always there without an average rate (bdmvkit 0.8.0, tested)
    return [*video[: index + 1], crf, *video[index + 2 :]]


def _clip_track(title: TitlePlan, audio: AudioPlan, audio_streams: Sequence[int]) -> _ClipTrack:
    """Clip track for ``audio``; ``audio_streams``: indexes of the file's audio streams.

    Without a designated stream, it is the file's first audio stream — or silence if it has none.
    """
    stream = audio.stream_index
    if stream is None:
        stream = audio_streams[0] if audio_streams else None
    elif stream not in audio_streams:
        raise BackendError(
            tr("« {title} » : le flux {stream} n'est pas une piste audio de {file}").format(
                title=title.name, stream=stream, file=title.source.name
            )
        )
    codec = "copy" if audio.copy else audio.codec
    if stream is None and codec == "copy":
        raise BackendError(
            tr("« {title} » : aucune piste audio à copier dans {file}").format(
                title=title.name, file=title.source.name
            )
        )
    return _ClipTrack(stream=stream, codec=codec, channels=audio.channels)


def _audio_bps(audio: AudioPlan) -> int:
    """Rate of an audio track on the disc: copied AC-3 at most at the Blu-ray maximum."""
    if audio.copy:
        return MAX_AC3_BIT_RATE
    if audio.codec == "lpcm":
        return _LPCM_BPS
    stereo, surround = _AC3_BPS
    return surround if audio.channels > 2 else stereo


def _other_bps(title: TitlePlan) -> int:
    """Rate of what goes with a movie's picture: its sound, and room for its subtitles."""
    return sum(_audio_bps(audio) for audio in title.audio) + _SUBTITLE_BPS * len(title.subtitles)


def music_plays(length_s: float) -> int:
    """How many times in a row the clip of a menu plays a music of ``length_s`` seconds: enough
    to last :data:`MUSIC_AT_LEAST_S`.
    """
    if length_s <= 0:
        return 1
    return max(1, math.ceil(MUSIC_AT_LEAST_S / length_s))


def _encode_cost(jobs: Sequence[_ClipJob]) -> float:
    """What making the clips costs the progress, in seconds of picture encoded: a copy of the
    video counts :data:`_COPY_COST` of an encoding of the same length.
    """
    return sum(job.duration_s * (_COPY_COST if job.copy else 1.0) for job in jobs)


class _ClipsBar:
    """The part of the progress bar that the clips of the movies take, and where it ends.

    The clips share what lies between ``lead`` (what the measure of the loudness has taken) and
    :data:`_ENCODE_SHARE`, in proportion to what each costs (:func:`_encode_cost`); the writing of
    the folder and the correction of the ATS have the rest. That plan holds as long as every copy
    is taken. A copy that is refused once its clip is examined brings the encoding of its title,
    which costs ten times what the copy did and was not in the plan: when every movie of the disc
    was to be copied, the copies had taken the whole share, and the bar stood at 80 % for as long
    as x264 worked (hours, on a slow computer), the time left growing. :meth:`refused` plans again
    what is left of the bar, from where the bar is (it never goes back), between the work that is
    left and what comes after the clips, which keeps the cost it had: the bar goes on, more slowly,
    through the encoding, and the clips end later (:attr:`end`).
    """

    def __init__(self, lead: float, cost: float) -> None:
        self.position = lead  # where the bar is
        self.end = _ENCODE_SHARE  # where the clips end
        self._scale = _ENCODE_SHARE - lead  # what the clips still to make share of the bar…
        self._cost = cost  # …in proportion to what they cost
        # What comes after the clips, in that cost: the bar it has is worth as much as the clips'.
        # A disc of no clip has nothing to plan again.
        self._after = (1.0 - _ENCODE_SHARE) * cost / self._scale if self._scale > 0 else 0.0

    def copied(self, seconds: float) -> float:
        """Moves the bar over the copy of ``seconds`` of picture, and returns where it is."""
        self.position += self._scale * _COPY_COST * seconds / self._cost
        return self.position

    def refused(self, work: float) -> None:
        """Plans the bar again once a copy is refused. ``work``: what the clips still to make
        cost now (:func:`_encode_cost`): the copies to come, and every title to encode, the one
        whose copy was just refused included.
        """
        scale = (1.0 - self.position) * work / (work + self._after)
        self._scale, self._cost = scale, work
        self.end = self.position + scale


def _after_the_clips(context: TaskContext, end: float) -> TaskContext:
    """``context`` for what comes after the clips, the writing of the folder and the correction of
    the ATS, which are written as if the clips ended at :data:`_ENCODE_SHARE`: when they end at
    ``end``, later (:class:`_ClipsBar`), those phases are brought into what is left of the bar, in
    the same proportions.
    """
    parent = context.progress
    if parent is None or end == _ENCODE_SHARE:
        return context

    def mapped(message: str, fraction: float) -> None:
        after = (fraction - _ENCODE_SHARE) / (1.0 - _ENCODE_SHARE)
        parent(message, min(1.0, end + (1.0 - end) * after))

    return TaskContext(progress=mapped, cancel=context.cancel)


def _menu_bytes(menu: MenuPlan) -> int:
    """Room allowed for the clip of a menu: with music, its picture and its sound (AC-3 stereo)
    for as long as the clip lasts, its music played as many times as it takes — a length still
    unknown counts for nothing: see :func:`_durations`.
    """
    if menu.music is None or menu.music_s is None:
        return _MENU_BYTES
    seconds = menu.music_s * music_plays(menu.music_s)
    bits = (_MENU_PICTURE_BPS + _AC3_BPS[0]) * seconds
    return _MENU_BYTES + math.ceil(bits / 8 * _MUX_OVERHEAD)


def _fixed_bytes(plan: DiscPlan) -> int:
    """Room that no rate decides: the files of the disc, the menus, and for each movie its files
    and the slack of the video buffer (as ``size_bound`` counts them, rounding included).
    """
    movie = _TITLE_FILES_BYTES + math.ceil(_VBV_BITS / 8 * _MUX_OVERHEAD) + 1
    menus = sum(_menu_bytes(menu) for menu in plan.menus)
    return _DISC_FILES_BYTES + menus + movie * len(plan.titles)


def _durations(plan: DiscPlan) -> list[float] | None:
    """Length of each movie from the analysis; ``None`` while one is unknown, or the length of
    the music of a menu: nothing can be counted yet.
    """
    if any(menu.music is not None and menu.music_s is None for menu in plan.menus):
        return None
    found: list[float] = []
    for title in plan.titles:
        if title.duration_s is None:
            return None
        found.append(title.duration_s)
    return found


def _fit_rates(
    plan: DiscPlan, durations: Sequence[float], copies: Sequence[int | None] | None = None
) -> tuple[int, ...] | None:
    """Average video rate of each movie that fills the disc, shared as ``bdmvkit.plan.plan_disc``
    shares it: what the sound, the subtitles, the menus and the files leave of the disc (less
    its reserve), shared by time; each movie at most at the peak rate, and at what its transport
    stream leaves beside its sound. ``copies``: the rate of each movie whose video is copied —
    it is not fitted, it takes its room first —, ``None`` for the others. ``None``: nothing is
    left for the picture of the movies to encode.
    """
    fixed: list[int | None] = list(copies) if copies is not None else [None] * len(durations)
    others = [_other_bps(title) for title in plan.titles]
    usable = int(_DISC_BYTES[plan.disc_type] * (1 - _RESERVE)) - _fixed_bytes(plan)
    sound = sum(other * seconds for other, seconds in zip(others, durations, strict=True))
    copied = sum(
        rate * seconds for rate, seconds in zip(fixed, durations, strict=True) if rate is not None
    )
    total = sum(seconds for rate, seconds in zip(fixed, durations, strict=True) if rate is None)
    share = (usable * 8 / _MUX_OVERHEAD - sound - copied) / total if total > 0 else 0.0
    peak = _MAX_TS_BPS / _MUX_OVERHEAD
    rates = tuple(
        int(min(share, _MAX_VIDEO_BPS, peak - other)) if rate is None else rate
        for rate, other in zip(fixed, others, strict=True)
    )
    fitted = [rate for rate, own in zip(rates, fixed, strict=True) if own is None]
    return rates if rates and (not fitted or min(fitted) >= 1) else None


def _copy_rates(plan: DiscPlan) -> list[int | None]:
    """Video rate of each movie whose video is copied, before the copy measures it: the
    analysis's, else the peak rate; ``None`` for the others.
    """
    return [
        (title.copy_bps or _MAX_VIDEO_BPS) if title.copy_video else None for title in plan.titles
    ]


def _no_room(plan: DiscPlan) -> str:
    if any(title.copy_video for title in plan.titles):
        return tr(
            "le son, les sous-titres, les menus et les vidéos copiées remplissent déjà un "
            "{disc} : il ne reste rien pour la vidéo ajustée au disque"
        ).format(disc=plan.disc_type.label)
    return tr(
        "le son, les sous-titres et les menus remplissent déjà un {disc} : il ne reste rien "
        "pour la vidéo ajustée au disque"
    ).format(disc=plan.disc_type.label)


def _check_chapters(title: TitlePlan, duration_s: float) -> None:
    """Every chapter must start before the end of the picture, measured just now.

    The project's analysis may be out of date (file replaced since), or it gave the length of the
    file while the picture ends before the sound. bdmvkit would then move the chapter onto the
    last key frame, or drop it, and the menus would jump to the wrong scene.
    """
    late = [time for time in title.chapters if time >= duration_s]
    if late:
        raise BackendError(
            tr(
                "« {title} » : le chapitre à {time} est au-delà de la fin de la vidéo de {file} "
                "({duration}). Analysez à nouveau le titre, puis corrigez ses chapitres."
            ).format(
                title=title.name,
                time=_timecode(late[0]),
                file=title.source.name,
                duration=_timecode(duration_s),
            )
        )


def _timecode(seconds: float) -> str:
    """``HH:MM:SS.mmm``, as the chapter list shows times."""
    minutes, millis = divmod(round(seconds * 1000), 60_000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{millis // 1000:02d}.{millis % 1000:03d}"


def _clip_subtitle(
    title: TitlePlan, subtitle: SubtitlePlan, info: MediaInfo, assets_dir: Path
) -> _ClipSubtitle:
    """Subtitle track of the clip; a PGS stream of the source must still be present."""
    if subtitle.asset is not None:
        return _ClipSubtitle(sup=(assets_dir / subtitle.asset).resolve())
    pgs = {s.index for s in info.subtitles if s.codec == "hdmv_pgs_subtitle"}
    if subtitle.stream_index not in pgs:
        raise BackendError(
            tr(
                "« {title} » : le flux {stream} n'est pas une piste de sous-titres PGS de {file}"
            ).format(title=title.name, stream=subtitle.stream_index, file=title.source.name)
        )
    return _ClipSubtitle(stream=subtitle.stream_index)


def _fitted(
    plan: DiscPlan, jobs: Sequence[_ClipJob], copies: Sequence[int | None] | None = None
) -> list[_ClipJob]:
    """The jobs at the average rates that fill the disc, from the lengths just measured;
    ``copies``: the rate of each copied video (:func:`_fit_rates`), by default as the plan
    estimates it.
    """
    fixed = _copy_rates(plan) if copies is None else copies
    rates = _fit_rates(plan, [job.duration_s for job in jobs], fixed)
    if rates is None:
        raise UnsupportedPlanError([_no_room(plan)])
    return [
        job if job.copy else replace(job, video_bps=rate)
        for job, rate in zip(jobs, rates, strict=True)
    ]


def _import_kit() -> tuple[Any, Any, Any]:
    """``bdmvkit``, ``bdmvkit.encode`` and ``bdmvkit.formats``, imported on demand."""
    try:
        return (
            importlib.import_module("bdmvkit"),
            importlib.import_module("bdmvkit.encode"),
            importlib.import_module("bdmvkit.formats"),
        )
    except ImportError as exc:
        raise BackendUnavailableError(
            tr(
                "La bibliothèque « bdmvkit » n'est pas installée "
                '(pip install "bdstyler[bdmvkit]").'
            )
        ) from exc


class BdmvkitWriter:
    """Writes a BDMV folder with ``bdmvkit`` (see the module for the steps)."""

    name = "bdmvkit"

    # ------------------------------------------------------------------ contract
    def missing_requirements(self) -> list[str]:
        missing: list[str] = []
        try:
            importlib.import_module("bdmvkit")
        except ImportError:
            missing.append(
                tr('la bibliothèque Python « bdmvkit » (pip install "bdstyler[bdmvkit]")')
            )
        missing.extend(
            tr("« {tool} » ({hint})").format(tool=tool, hint=tr(TOOL_HINT))
            for tool in ("ffmpeg", "ffprobe")
            if shutil.which(tool) is None
        )
        return missing

    def unsupported(self, plan: DiscPlan) -> list[str]:
        problems: list[str] = []
        if not plan.titles:
            problems.append(tr("au moins un titre est nécessaire"))
        rate = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        if rate not in _SUPPORTED_RATES:
            problems.append(
                tr(
                    "cadence de {label} i/s non prise en charge (23.976, 25 ou 29.97 seulement)"
                ).format(label=plan.frame_rate.label)
            )
        problems.extend(
            tr("menu « {name} » en {width}×{height} : seul 1920×1080 est géré").format(
                name=menu.name, width=menu.width, height=menu.height
            )
            for menu in plan.menus
            if (menu.width, menu.height) != _MENU_SIZE
        )
        if plan.video_quality is VideoQuality.FIT and plan.titles:
            durations = _durations(plan)
            if durations is not None and _fit_rates(plan, durations, _copy_rates(plan)) is None:
                problems.append(_no_room(plan))
        return problems

    def size_bound(self, plan: DiscPlan) -> int | None:
        """Every movie at the peak video rate (the encoding at constant quality stays below it,
        a copy too: its examination holds it to it), or at its average rate when the video is
        fitted to the disc (the reserve of the disc takes the encoder missing it; a copy at its
        own), its sound at the rate of its codec, plus room for the menus (with music: for as
        long as it lasts) and the navigation files.
        """
        if _durations(plan) is None:
            return None
        rates = self.video_rates(plan)
        total = _DISC_FILES_BYTES + sum(_menu_bytes(menu) for menu in plan.menus)
        for number, title in enumerate(plan.titles):
            if title.duration_s is None:
                return None
            video = _MAX_VIDEO_BPS if rates is None else rates[number]
            bits = (video + _other_bps(title)) * title.duration_s + _VBV_BITS
            total += math.ceil(bits / 8 * _MUX_OVERHEAD) + _TITLE_FILES_BYTES
        return total

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        """For "fit to disc", from the lengths of the analysis; the writing computes the rates
        again from the lengths it measures.
        """
        if plan.video_quality is not VideoQuality.FIT:
            return None
        durations = _durations(plan)
        return None if durations is None else _fit_rates(plan, durations, _copy_rates(plan))

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        options = options or WriteOptions()
        context = TaskContext(progress, cancel)
        missing = self.missing_requirements()
        if missing:
            raise BackendUnavailableError(
                tr("Éléments manquants : {items}").format(items=join_list(missing))
            )
        problems = self.unsupported(plan)
        if problems:
            raise UnsupportedPlanError(problems)
        self._preflight(plan, assets_dir, out_dir)
        kit, encode, formats = _import_kit()
        context.report(tr("Analyse des sources"), 0.0)
        jobs = self._clip_jobs(plan, assets_dir, context)  # before writing anything
        plan = self._measured_music(plan, context)
        if plan.video_quality is VideoQuality.FIT and not options.draft:
            jobs = _fitted(plan, jobs)  # the copies as estimated: measured once made

        out_dir.mkdir(parents=True, exist_ok=True)
        owns_work_dir = options.work_dir is None
        work_dir = options.work_dir or Path(tempfile.mkdtemp(prefix=".bdstyler-work-", dir=out_dir))
        work_dir.mkdir(parents=True, exist_ok=True)
        work_left = False
        try:
            disc, notes, clips_end = self._build_disc(
                kit, encode, formats, plan, jobs, assets_dir.resolve(), work_dir, options, context
            )
            # the writing and the correction have the bar that the clips leave: the last fifth of
            # it, or less when the encoding of a refused copy has taken a part of that fifth
            later = _after_the_clips(context, clips_end)
            # bdmvkit encodes the menus here, without progress: a music takes its time
            writing = (
                tr(
                    "Écriture du disque : menus et leur musique (cette étape peut durer "
                    "plusieurs minutes), listes de lecture, index…"
                )
                if any(menu.music is not None for menu in plan.menus)
                else tr("Écriture du disque : listes de lecture, menus, index…")
            )
            later.report(writing, _ENCODE_SHARE)
            try:
                # bdmvkit's navigation, completed; the PlayLists it adds come after it
                with kept_selection(), remembered_streams(out_dir):
                    disc.write(str(out_dir), move=True, play_all=False, fast=options.draft)
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
            clips = self._fix_ats(out_dir, later)
        finally:
            if owns_work_dir and not options.keep_work_dir:
                try:
                    remove_tree(work_dir)  # even marked "read-only" (some Documents folders)
                except OSError:
                    work_left = True  # on failure, the caller tries again and says what stays
        context.report(tr("Dossier BDMV terminé"), 1.0)
        warnings = [tr(_DRAFT_WARNING)] if options.draft else []
        warnings += notes
        if work_left:
            warnings.append(
                tr(
                    "Le dossier de travail « {folder} » n'a pas pu être effacé : supprimez-le "
                    "vous-même (il n'entre pas dans l'image ISO)."
                ).format(folder=work_dir)
            )
        return WriteResult(disc_dir=out_dir, clips=tuple(clips), warnings=tuple(warnings))

    # ------------------------------------------------------------------ steps
    def _preflight(self, plan: DiscPlan, assets_dir: Path, out_dir: Path) -> None:
        problems = [
            tr("source introuvable : {source}").format(source=title.source)
            for title in plan.titles
            if not title.source.is_file()
        ]
        problems += [
            tr("sous-titres manquants : {asset}").format(asset=subtitle.asset)
            for title in plan.titles
            for subtitle in title.subtitles
            if subtitle.asset is not None and not (assets_dir / subtitle.asset).is_file()
        ]
        for menu in plan.menus:
            wanted = [menu.background]
            for button in menu.buttons:
                wanted += [button.images.normal, button.images.selected, button.images.activated]
            problems += [
                tr("image manquante : {name}").format(name=name)
                for name in wanted
                if not (assets_dir / name).is_file()
            ]
            if menu.music is not None and not menu.music.is_file():
                problems.append(tr("musique introuvable : {music}").format(music=menu.music))
        if problems:
            shown = join_list(problems[:5])
            others = len(problems) - 5
            more = (
                trn(" (+ {count} autre)", " (+ {count} autres)", others).format(count=others)
                if others > 0
                else ""
            )
            raise BackendError(
                tr("Préparation impossible : {shown}{more}").format(shown=shown, more=more)
            )
        if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
            raise BackendError(
                tr("Le dossier de sortie « {out_dir} » doit être vide ou absent.").format(
                    out_dir=out_dir
                )
            )

    def _clip_jobs(self, plan: DiscPlan, assets_dir: Path, context: TaskContext) -> list[_ClipJob]:
        """Analyzes each source (once per file): video stream, tracks, duration."""
        infos: dict[Path, MediaInfo] = {}
        jobs: list[_ClipJob] = []
        for title in plan.titles:
            context.check()
            if title.source not in infos:
                infos[title.source] = self._probe(title.source)
            info = infos[title.source]
            if info.video is None:
                raise BackendError(
                    tr("« {title} » : {file} ne contient aucune piste vidéo.").format(
                        title=title.name, file=title.source.name
                    )
                )
            duration_ms = info.video.duration_ms or info.duration_ms
            if duration_ms <= 0:
                raise BackendError(
                    tr("« {title} » : durée de {file} inconnue.").format(
                        title=title.name, file=title.source.name
                    )
                )
            _check_chapters(title, duration_ms / 1000)
            audio_streams = [stream.index for stream in info.audio]
            jobs.append(
                _ClipJob(
                    title=title,
                    video_stream=info.video.index,
                    tracks=tuple(_clip_track(title, audio, audio_streams) for audio in title.audio),
                    duration_s=duration_ms / 1000,
                    subtitles=tuple(
                        _clip_subtitle(title, subtitle, info, assets_dir)
                        for subtitle in title.subtitles
                    ),
                    copy=title.copy_video,
                )
            )
        return jobs

    def _measured_music(self, plan: DiscPlan, context: TaskContext) -> DiscPlan:
        """The plan with the length of the music of each menu as measured just now (once per
        file): bdmvkit makes the clip of the menu that long, and "fit to disc" counts it. A
        file without sound is refused here, before anything is encoded.
        """
        lengths: dict[Path, float] = {}
        menus: list[MenuPlan] = []
        for menu in plan.menus:
            music = menu.music
            if music is None:
                menus.append(menu)
                continue
            context.check()
            if music not in lengths:
                info = self._probe(music)
                if not info.audio:
                    raise BackendError(
                        tr("Menu « {menu} » : {file} ne contient aucune piste audio.").format(
                            menu=menu.name, file=music.name
                        )
                    )
                if info.duration_ms <= 0:
                    raise BackendError(
                        tr("Menu « {menu} » : durée de {file} inconnue.").format(
                            menu=menu.name, file=music.name
                        )
                    )
                lengths[music] = info.duration_ms / 1000
            menus.append(replace(menu, music_s=lengths[music]))
        return replace(plan, menus=tuple(menus))

    def _build_disc(
        self,
        kit: Any,
        encode: Any,
        formats: Any,
        plan: DiscPlan,
        jobs: Sequence[_ClipJob],
        assets_dir: Path,
        work_dir: Path,
        options: WriteOptions,
        context: TaskContext,
    ) -> tuple[Any, list[str], float]:
        """Makes the clips of the movies — the copies first, then the encodings, refused copies
        included —, then fills a ``bdmvkit.Disc`` (movies first, in the order of the plan: their
        numbers); also returns what the user must know about the copies, and where the clips end
        on the progress bar: they share the 80 % of it that is theirs (:class:`_ClipsBar`, which
        plans it again when a copy is refused).
        """
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:  # already checked by missing_requirements; safeguard
            raise BackendUnavailableError(
                tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
            )
        fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        slugs = {menu.number: menu.slug for menu in plan.menus}
        jobs = [self._own_subtitles(ffmpeg, plan, job, work_dir, context) for job in jobs]
        disc = kit.Disc(
            first_play=_action(plan.first_play, slugs),
            title_key=_action(plan.top_menu, slugs) if plan.top_menu is not None else None,
        )
        made: dict[int, tuple[Path, tuple[float, ...]]] = {}  # number → clip, chapters
        waiting = list(jobs)  # movies not yet on the disc, in the order of the plan

        def add_ready() -> None:
            while waiting and waiting[0].title.number in made:
                job = waiting.pop(0)
                clip, chapters = made[job.title.number]
                self._add_title(kit, disc, job, clip, chapters, fps, slugs)

        # each movie takes a share of the progress proportional to its duration, a copy less
        copies = [job for job in jobs if job.copy]
        bar = _ClipsBar(0.0, _encode_cost(jobs))
        encodings = [job for job in jobs if not job.copy]  # the titles to encode, so far
        measured: dict[int, int] = {}  # number → average rate of a copied video
        notes: list[str] = []
        for number, job in enumerate(copies, 1):
            start = bar.position
            end = bar.copied(job.duration_s)
            clip = work_dir / f"title{job.title.number:02d}.m2ts"
            outcome = self._copy_clip(encode, formats, ffmpeg, plan, job, clip, context, start, end)
            name = job.title.name
            if isinstance(outcome, _Copy):
                made[job.title.number] = (clip, outcome.chapters)
                measured[job.title.number] = outcome.video_bps
                if outcome.largest_shift >= _SHIFT_NOTED:
                    notes.append(
                        tr(
                            "« {name} » : vidéo copiée sans ré-encodage ; ses chapitres ont été "
                            "déplacés de {seconds:.3f} s au plus, sur ses images IDR."
                        ).format(name=name, seconds=outcome.largest_shift)
                    )
            else:
                # that encoding was not in the plan of the bar: what is left of it is shared again
                encodings.append(replace(job, copy=False))
                bar.refused(_encode_cost([*copies[number:], *encodings]))
                notes.append(
                    tr(
                        "« {name} » : copie de la vidéo refusée après examen ({problems}) ; elle "
                        "a été ré-encodée."
                    ).format(name=name, problems=join_list(outcome))
                )
        todo = [replace(job, copy=False) for job in jobs if job.title.number not in measured]
        if copies and plan.video_quality is VideoQuality.FIT and not options.draft:
            everything = [
                job if job.title.number in measured else replace(job, copy=False) for job in jobs
            ]
            rates = [measured.get(job.title.number) for job in everything]
            todo = [job for job in _fitted(plan, everything, rates) if not job.copy]
        add_ready()
        base, span = bar.position, bar.end - bar.position
        total = sum(job.duration_s for job in todo)
        elapsed = 0.0
        for job in todo:
            start = base + span * elapsed / total
            elapsed += job.duration_s
            clip = work_dir / f"title{job.title.number:02d}.m2ts"
            self._encode_clip(
                encode, formats, ffmpeg, plan, job, clip, options, context, start,
                base + span * elapsed / total,
            )  # fmt: skip
            made[job.title.number] = (clip, job.title.chapters)
            add_ready()
        for menu in plan.menus:
            context.check()
            buttons = []
            for button in menu.buttons:
                action, audio, subtitle = _button_arguments(button, slugs)
                buttons.append(
                    kit.MenuButton(
                        button.id,
                        button.rect.x,
                        button.rect.y,
                        str(assets_dir / button.images.selected),
                        activated=str(assets_dir / button.images.activated),
                        normal=str(assets_dir / button.images.normal),
                        action=action,
                        nav=_navigation(button),
                        audio=audio,
                        subtitle=subtitle,
                    )
                )
            # with music, bdmvkit makes the clip as long as the sound file and plays it again
            sound: dict[str, str] = {}
            if menu.music is not None:
                looped = self._looped_music(ffmpeg, menu, menu.music, work_dir, context)
                sound["music"] = str(looped)
            try:
                disc.add_menu(
                    menu.slug,
                    str(assets_dir / menu.background),
                    buttons,
                    fps=fps,
                    default=menu.default_button,
                    **sound,
                )
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
        return disc, notes, bar.end

    def _own_subtitles(
        self, ffmpeg: str, plan: DiscPlan, job: _ClipJob, work_dir: Path, context: TaskContext
    ) -> _ClipJob:
        """``job`` with each PGS track of its source as a ``.sup`` file of the working folder,
        written the way BDStyler writes the tracks it draws (see the module): ffmpeg extracts
        them all in one read of the video, :func:`~bdstyler.bdmv.pgs.rewrite_pgs` gives them
        their timestamps. A job without such a track comes back as it is.
        """
        streams = list(dict.fromkeys(s.stream for s in job.subtitles if s.stream is not None))
        if not streams:
            return job
        title = job.title
        context.report(
            tr("Préparation des sous-titres PGS du film {number}/{count} : {name}").format(
                number=title.number, count=len(plan.titles), name=title.name
            ),
            0.0,
        )
        stem = f"title{title.number:02d}-pgs"
        extracted = {stream: work_dir / f"{stem}{stream}-source.sup" for stream in streams}
        ready = {stream: work_dir / f"{stem}{stream}.sup" for stream in streams}
        try:
            run_ffmpeg(
                pgs_extraction_command(ffmpeg, title.source, extracted),
                duration_s=job.duration_s,
                cancel=context.cancel,
            )
        except FfmpegError as exc:
            raise BackendError(
                tr(
                    "« {title} » : les sous-titres PGS de {file} n'ont pas pu être extraits "
                    "({error})."
                ).format(title=title.name, file=title.source.name, error=exc)
            ) from exc
        for stream in streams:
            context.check()
            try:
                rewrite_pgs(extracted[stream], ready[stream])
            except PgsError as exc:
                raise BackendError(
                    tr(
                        "« {title} » : la piste de sous-titres PGS (flux {stream}) de {file} "
                        "est illisible ({error})."
                    ).format(title=title.name, stream=stream, file=title.source.name, error=exc)
                ) from exc
            extracted[stream].unlink(missing_ok=True)
        subtitles = tuple(
            subtitle if subtitle.stream is None else _ClipSubtitle(sup=ready[subtitle.stream])
            for subtitle in job.subtitles
        )
        return replace(job, subtitles=subtitles)

    def _looped_music(
        self, ffmpeg: str, menu: MenuPlan, music: Path, work_dir: Path, context: TaskContext
    ) -> Path:
        """The sound file of the clip of ``menu``: its ``music`` played as many times in a row as
        it takes to last :data:`MUSIC_AT_LEAST_S`, written into the working folder (its first
        audio track, in FLAC: without loss); the music itself when once is enough.
        """
        length = menu.music_s  # measured by _measured_music
        plays = 1 if length is None else music_plays(length)
        if length is None or plays == 1:
            return music
        looped = work_dir / f"menu{menu.number:02d}-music.flac"
        try:
            run_ffmpeg(
                [
                    ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
                    "-stream_loop", str(plays - 1), "-i", str(music),
                    "-map", "0:a:0", "-c:a", "flac", str(looped),
                ],
                duration_s=length * plays,
                cancel=context.cancel,
            )  # fmt: skip
        except FfmpegError as exc:
            raise BackendError(
                tr("Menu « {menu} » : la musique {file} n'a pas pu être répétée ({error}).").format(
                    menu=menu.name, file=music.name, error=exc
                )
            ) from exc
        return looped

    def _copy_clip(
        self,
        encode: Any,
        formats: Any,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        context: TaskContext,
        start: float,
        end: float,
    ) -> _Copy | list[str]:
        """Copies the video of ``job`` into ``clip`` and examines the copy: its chapters and
        its rate, or why it cannot go onto the disc (the clip is then deleted).
        """
        title = job.title
        message = tr("Copie de la vidéo du film {number}/{count} : {name}").format(
            number=title.number, count=len(plan.titles), name=title.name
        )
        context.report(message, start)
        middle = start + (end - start) * _COPY_MUX_SHARE
        fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        command = _clip_command(encode, formats, ffmpeg, job, clip, fps=fps, draft=False)
        try:
            run_ffmpeg(
                command,
                duration_s=job.duration_s,
                on_fraction=context.window(start, middle, message),
                cancel=context.cancel,
            )
            scan = scan_video(clip, context=context.scaled(middle, end))
        except FfmpegError as exc:
            clip.unlink(missing_ok=True)
            return [tr("ffmpeg n'a pas pu la copier : {error}").format(error=exc)]
        except VideoCopyError as exc:
            clip.unlink(missing_ok=True)
            return [str(exc)]
        except BaseException:
            clip.unlink(missing_ok=True)  # partial clip of a canceled copy
            raise
        problems = copy_problems(scan, plan.frame_rate)
        aligned = align_chapters(title.chapters, scan)
        if aligned.merged is not None:
            first, second = aligned.merged
            problems.append(
                tr(
                    "les chapitres à {first} et à {second} tomberaient sur la même image IDR"
                ).format(first=_timecode(first), second=_timecode(second))
            )
        if problems:
            clip.unlink(missing_ok=True)
            return problems
        rate = round(scan.video_bytes * 8 / job.duration_s)
        return _Copy(aligned.times, rate, aligned.largest_shift)

    def _encode_clip(
        self,
        encode: Any,
        formats: Any,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        options: WriteOptions,
        context: TaskContext,
        start: float,
        end: float,
    ) -> None:
        title = job.title
        message = tr("Encodage du film {number}/{count} : {name}").format(
            number=title.number, count=len(plan.titles), name=title.name
        )
        context.report(message, start)
        fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        command = _clip_command(
            encode, formats, ffmpeg, job, clip, fps=fps, draft=options.draft,
            high=plan.video_quality is VideoQuality.HIGH,
        )  # fmt: skip
        try:
            run_ffmpeg(
                command,
                duration_s=job.duration_s,
                on_fraction=context.window(start, end, message),
                cancel=context.cancel,
            )
        except FfmpegError as exc:
            clip.unlink(missing_ok=True)
            raise BackendError(
                tr("Encodage de « {name} » impossible — {error}").format(name=title.name, error=exc)
            ) from exc
        except BaseException:
            clip.unlink(missing_ok=True)  # partial clip of a canceled encoding
            raise

    def _add_title(
        self,
        kit: Any,
        disc: Any,
        job: _ClipJob,
        clip: Path,
        chapters: Sequence[float],
        fps: tuple[int, int],
        slugs: dict[int, str],
    ) -> None:
        title = job.title
        try:
            number = disc.add_title(
                str(clip),
                fps=fps,
                chapters=list(chapters),
                audio=[(a.codec, a.channels, a.language) for a in title.audio],
                subtitles=[subtitle.language for subtitle in title.subtitles],
                default_subtitle=title.default_subtitle,
                end=_action(title.end, slugs),
            )
        except kit.BdmvError as exc:
            raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
        if number != title.number:  # invariant: movies numbered in the order of the plan
            raise BackendError(
                tr("Numérotation incohérente : film {planned} → {written}").format(
                    planned=title.number, written=number
                )
            )

    def _fix_ats(self, out_dir: Path, context: TaskContext) -> list[Path]:
        clips = sorted((out_dir / "BDMV" / "STREAM").glob("*.m2ts"))
        span = 1.0 - _DISC_SHARE
        for position, clip in enumerate(clips):
            sub = context.scaled(
                _DISC_SHARE + span * position / len(clips),
                _DISC_SHARE + span * (position + 1) / len(clips),
            )
            try:
                rewrite_ats(clip, context=sub)
            except AtsError as exc:
                raise BackendError(
                    tr("Correction des ATS impossible pour {name} : {error}").format(
                        name=clip.name, error=exc
                    )
                ) from exc
        return clips

    # ------------------------------------------------------------------ analysis
    def _probe(self, source: Path) -> MediaInfo:
        try:
            return probe_media(source)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc
