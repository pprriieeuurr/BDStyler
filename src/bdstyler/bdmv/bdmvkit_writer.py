"""BDMV folder writer based on the optional ``bdmvkit`` library.

``bdmvkit`` (LGPL-3.0-or-later, pure Python, no dependency) is young and its API is declared
experimental: this module is the **only** place that knows it, and it imports it *on demand*
(the rest of the application runs without it). The results of the spike that validated this
choice, its limits and the hardware risks are in docs/SPIKE_BDMVKIT.md.

Steps of :meth:`BdmvkitWriter.write`:

1. preliminary checks (requirements, supported plan, sources and images present, empty output)
   and analysis of the sources (``ffprobe``: video and audio streams, video duration, which
   every chapter must precede);
2. encoding of each movie into a compliant ``.m2ts`` clip (ffmpeg + x264 "bluray-compat");
3. adding the movies and the menus to ``bdmvkit.Disc``, then writing the folder (playlists,
   clip infos, ``index.bdmv``, ``MovieObject.bdmv``, IG streams of the menus);
4. **ATS correction** of each clip (:mod:`bdstyler.bdmv.ats`): ffmpeg writes arrival time
   stamps unrelated to time.

Step 2 does not call ``bdmvkit.encode.encode_clip`` (a blocking ``subprocess.run``, without
progress): :func:`_clip_command` builds **the same command** — same filters, x264 settings and
PIDs, from the functions of ``bdmvkit.encode``; a test checks this on the pinned version —
and :func:`~bdstyler.encoders.ffmpeg.run_ffmpeg` runs it: real progress for each movie and
immediate stop of ffmpeg on cancellation. Only intended difference: the streams are designated
by their absolute index (``0:2``, the one from the analysis) and not by their rank (``0:a:1``),
which rules out cover images.

Encoding of the movies (``DiscPlan.video_quality``): the standard one is bdmvkit's, at constant
quality (CRF 19); "high" lowers the CRF to 17 and changes nothing else (preset, x264 Blu-ray
settings, peak rate and buffer); "fit to disc" gives each movie the average rate that fills the
disc (``encode.video_args(bitrate=…)``): what the sound, the subtitles, the menus and the files
leave of it, shared by time — the computation of ``bdmvkit.plan.plan_disc``, which a test
compares —, computed again when writing from the lengths that the analysis of the sources
measures. A draft is encoded as such, whatever the encoding asked.

Subtitles: each track of the plan arrives either as an already produced PGS stream (``.sup``
in the images folder, rendered from a text by ``core.pipeline``), or as a PGS stream of the
source, copied; both are multiplexed as is (``-c:s copy``) with the PID the playlists give
them.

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
from bdstyler.bdmv.plan import (
    AudioPlan,
    ButtonPlan,
    Destination,
    DestinationKind,
    DiscPlan,
    SubtitlePlan,
    TitlePlan,
)
from bdstyler.encoders.ffmpeg import FfmpegError, run_ffmpeg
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

__all__ = ["BdmvkitWriter"]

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
#: writing of the folder, then ATS correction.
_ENCODE_SHARE = 0.80
_DISC_SHARE = 0.92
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
    """Subtitle track of a clip: produced ``.sup`` stream, or PGS stream of the source."""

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

    The picture is fitted to the 1920×1080 frame; the encoded audio is padded with silence so
    that the video alone decides the end (``-t``: its duration); a track without a source stream
    becomes silence; chapter starts become key frames; each stream gets the PID that the
    playlists cite. The video is encoded at the job's average rate if it has one (``bitrate`` of
    ``encode_clip``), otherwise at constant quality: CRF 17 rather than 19 if ``high``.
    """
    title = job.title
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(title.source)]
    graph = [f"[0:{job.video_stream}]{encode.fit_filter(fps)}[v]"]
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
    keys = [time for time in title.chapters if time > 0]
    command += ["-filter_complex", ";".join(graph), "-map", "[v]", *sound, *subtitles]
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


def _fixed_bytes(plan: DiscPlan) -> int:
    """Room that no rate decides: the files of the disc, the menus, and for each movie its files
    and the slack of the video buffer (as ``size_bound`` counts them, rounding included).
    """
    movie = _TITLE_FILES_BYTES + math.ceil(_VBV_BITS / 8 * _MUX_OVERHEAD) + 1
    return _DISC_FILES_BYTES + _MENU_BYTES * len(plan.menus) + movie * len(plan.titles)


def _durations(plan: DiscPlan) -> list[float] | None:
    """Length of each movie from the analysis; ``None`` while one is unknown."""
    found: list[float] = []
    for title in plan.titles:
        if title.duration_s is None:
            return None
        found.append(title.duration_s)
    return found


def _fit_rates(plan: DiscPlan, durations: Sequence[float]) -> tuple[int, ...] | None:
    """Average video rate of each movie that fills the disc, shared as ``bdmvkit.plan.plan_disc``
    shares it: what the sound, the subtitles, the menus and the files leave of the disc (less
    its reserve), shared by time; each movie at most at the peak rate, and at what its transport
    stream leaves beside its sound. ``None``: nothing is left for the picture.
    """
    others = [_other_bps(title) for title in plan.titles]
    usable = int(_DISC_BYTES[plan.disc_type] * (1 - _RESERVE)) - _fixed_bytes(plan)
    sound = sum(other * seconds for other, seconds in zip(others, durations, strict=True))
    total = sum(durations)
    share = (usable * 8 / _MUX_OVERHEAD - sound) / total if total > 0 else 0.0
    peak = _MAX_TS_BPS / _MUX_OVERHEAD
    rates = tuple(int(min(share, _MAX_VIDEO_BPS, peak - other)) for other in others)
    return rates if rates and min(rates) >= 1 else None


def _no_room(plan: DiscPlan) -> str:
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


def _fitted(plan: DiscPlan, jobs: Sequence[_ClipJob]) -> list[_ClipJob]:
    """The jobs at the average rates that fill the disc, from the lengths just measured."""
    rates = _fit_rates(plan, [job.duration_s for job in jobs])
    if rates is None:
        raise UnsupportedPlanError([_no_room(plan)])
    return [replace(job, video_bps=rate) for job, rate in zip(jobs, rates, strict=True)]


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
            if durations is not None and _fit_rates(plan, durations) is None:
                problems.append(_no_room(plan))
        return problems

    def size_bound(self, plan: DiscPlan) -> int | None:
        """Every movie at the peak video rate (the encoding at constant quality stays below it),
        or at its average rate when the video is fitted to the disc (the reserve of the disc takes
        the encoder missing it), its sound at the rate of its codec, plus room for the menus and
        the navigation files.
        """
        rates = self.video_rates(plan)
        total = _DISC_FILES_BYTES + _MENU_BYTES * len(plan.menus)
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
        return None if durations is None else _fit_rates(plan, durations)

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
        if plan.video_quality is VideoQuality.FIT and not options.draft:
            jobs = _fitted(plan, jobs)

        out_dir.mkdir(parents=True, exist_ok=True)
        owns_work_dir = options.work_dir is None
        work_dir = options.work_dir or Path(tempfile.mkdtemp(prefix=".bdstyler-work-", dir=out_dir))
        work_dir.mkdir(parents=True, exist_ok=True)
        work_left = False
        try:
            disc = self._build_disc(
                kit, encode, formats, plan, jobs, assets_dir.resolve(), work_dir, options, context
            )
            context.report(
                tr("Écriture du disque : listes de lecture, menus, index…"), _ENCODE_SHARE
            )
            try:
                disc.write(str(out_dir), move=True, play_all=False, fast=options.draft)
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
            clips = self._fix_ats(out_dir, context)
        finally:
            if owns_work_dir and not options.keep_work_dir:
                try:
                    remove_tree(work_dir)  # even marked "read-only" (some Documents folders)
                except OSError:
                    work_left = True  # on failure, the caller tries again and says what stays
        context.report(tr("Dossier BDMV terminé"), 1.0)
        warnings = [tr(_DRAFT_WARNING)] if options.draft else []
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
                )
            )
        return jobs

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
    ) -> Any:
        """Encodes the movies, then fills a ``bdmvkit.Disc`` (movies first: their numbers)."""
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:  # already checked by missing_requirements; safeguard
            raise BackendUnavailableError(
                tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
            )
        fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        slugs = {menu.number: menu.slug for menu in plan.menus}
        disc = kit.Disc(
            first_play=_action(plan.first_play, slugs),
            title_key=_action(plan.top_menu, slugs) if plan.top_menu is not None else None,
        )
        total = sum(job.duration_s for job in jobs)
        elapsed = 0.0
        for job in jobs:
            title = job.title
            # each movie takes a share of the progress proportional to its duration
            start = _ENCODE_SHARE * elapsed / total
            elapsed += job.duration_s
            end = _ENCODE_SHARE * elapsed / total
            message = tr("Encodage du film {number}/{count} : {name}").format(
                number=title.number, count=len(jobs), name=title.name
            )
            context.report(message, start)
            clip = work_dir / f"title{title.number:02d}.m2ts"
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
                    tr("Encodage de « {name} » impossible — {error}").format(
                        name=title.name, error=exc
                    )
                ) from exc
            except BaseException:
                clip.unlink(missing_ok=True)  # partial clip of a canceled encoding
                raise
            try:
                number = disc.add_title(
                    str(clip),
                    fps=fps,
                    chapters=list(title.chapters),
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
            try:
                disc.add_menu(
                    menu.slug,
                    str(assets_dir / menu.background),
                    buttons,
                    fps=fps,
                    default=menu.default_button,
                )
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
        return disc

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
