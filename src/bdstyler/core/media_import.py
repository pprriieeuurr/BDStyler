"""Import of a video into a title: ffprobe analysis, tracks, original chapters, compliance.

Pure (no Qt): the interface calls :func:`analyze_all` (outside its own thread: it reports
each file and can be stopped), then :func:`new_title` (adding) or :func:`refreshed_fields`
(new analysis), and pushes the result through undoable commands.

The analysis is fast for a local file (ffprobe decodes nothing). It can fail — ffprobe
missing, unreadable file — without blocking the import: the title is then added "not
analyzed" and the error is reported to the user.

Default choices on import (can be changed afterwards):

* **all the audio tracks** of the file are kept, the first one by default;
* the **subtitles** that can be burned (text, rendered as PGS images, PGS, or the pictures of a
  DVD or a DVB recording, converted to PGS: EXPERIMENTAL) are checked, the others listed but
  unchecked; a "forced" track of the file is shown at startup;
* the **file's chapters** (MKV, MP4…) are taken over if the title has none.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from bdstyler.bdmv.audio_chain import sound_name
from bdstyler.bdmv.compliance import (
    ComplianceReport,
    StreamCheck,
    SubtitleFormat,
    Verdict,
    check_copy,
    check_media,
    check_video,
    describe_audio,
    describe_subtitle,
    subtitle_format,
)
from bdstyler.bdmv.copy_rules import describe_copy, off_standard_rule
from bdstyler.bdmv.field_coding import (
    field_coding_for,
    field_coding_problems,
    fields_built,
    first_field_name,
)
from bdstyler.bdmv.plan import (
    MAX_AUDIO_TRACKS,
    SubtitleSource,
    audio_decision,
    avchd_rate_problem,
    copy_refusals,
    deinterlace_for,
    subtitle_source_for,
)
from bdstyler.bdmv.rate_conversion import conversion_of, effective_rate, report_line
from bdstyler.core.video_format import cadence, disc_rate
from bdstyler.encoders.ffprobe import (
    MenuVideo,
    ProbeError,
    probe_media,
    probe_menu_video,
    probe_sound,
)
from bdstyler.i18n import format_decimal, format_size, join_list, tr, trn
from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    AudioStreamInfo,
    Chapter,
    Deinterlace,
    EncodingMode,
    FrameRate,
    MediaInfo,
    MenuMusic,
    Project,
    ScanType,
    Slideshow,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    TrackSelection,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.tasks import BackendUnavailableError, TaskContext, ToolError

__all__ = [
    "Analysis",
    "analyze",
    "analyze_all",
    "audio_tracks_for",
    "chapters_for",
    "describe_title",
    "disc_frame_rate",
    "keeping_fades",
    "menu_music",
    "menu_video",
    "new_title",
    "refreshed_fields",
    "remeasured_videos",
    "subtitle_tracks_for",
    "suggest_disc_frame_rate",
    "summarize",
    "title_status",
]


@dataclass(frozen=True, slots=True)
class Analysis:
    """Result of the analysis of a file: ``info`` if it succeeded, ``error`` otherwise.
    ``tool_missing``: ffprobe is missing or cannot be run, whatever the file.
    """

    path: Path
    info: MediaInfo | None = None
    error: str | None = None
    tool_missing: bool = False

    @property
    def report(self) -> ComplianceReport | None:
        return check_media(self.info) if self.info is not None else None


def analyze(path: Path, probe: Callable[[Path], MediaInfo] | None = None) -> Analysis:
    """Analyzes ``path``; raises no exception for an expected failure (tool, file)."""
    run = probe or probe_media  # resolved at call time: the tests can replace ``probe_media``
    try:
        return Analysis(path, info=run(path))
    except BackendUnavailableError as exc:
        return Analysis(path, error=str(exc), tool_missing=True)
    except ToolError as exc:
        return Analysis(path, error=str(exc))


def keeping_fades(music: MenuMusic, previous: MenuMusic | None) -> MenuMusic:
    """``music`` in the place of ``previous``: the fades are those of the menu, not of the file,
    and stay (since 2.8.0).
    """
    if previous is None:
        return music
    return replace(music, fade_in_ms=previous.fade_in_ms, fade_out_ms=previous.fade_out_ms)


def menu_music(path: Path, probe: Callable[[Path], MediaInfo] | None = None) -> MenuMusic:
    """The music of a menu from the sound file ``path``, with its length; raises
    :class:`~bdstyler.tasks.ToolError` when the file cannot be read or holds no sound.

    Without ffprobe the file is taken as it is: its length stays unknown, the compilation
    measures it.
    """
    run = probe or probe_sound  # resolved at call time: the tests can replace ``probe_sound``
    try:
        info = run(path)
    except BackendUnavailableError:
        return MenuMusic(path=path)
    if not info.audio:
        raise ProbeError(tr("« {name} » ne contient aucune piste audio.").format(name=path.name))
    return MenuMusic(path=path, duration_ms=info.duration_ms if info.duration_ms > 0 else None)


def menu_video(path: Path, probe: Callable[[Path], MenuVideo] | None = None) -> int | None:
    """The length (ms) of the video ``path`` chosen to play behind a menu (since 2.8.0), kept
    with it as :attr:`~bdstyler.models.menu.Background.video_duration_ms`; raises
    :class:`~bdstyler.tasks.ToolError` when the file cannot be read or holds no video.

    Without ffprobe the file is taken as it is: its length stays unknown (``None``), the
    compilation measures it.
    """
    run = probe or probe_menu_video  # resolved at call time: the tests can replace it
    try:
        found = run(path)
    except BackendUnavailableError:
        return None
    return max(1, round(found.duration_s * 1000))


def remeasured_videos(project: Project, paths: Collection[Path]) -> Project:
    """``project`` with the length of each video behind a menu that is one of ``paths`` measured
    again: a file found again elsewhere may be another one of the same name. A file that cannot
    be read loses its length (the compilation says why). ``project`` is not modified.
    """
    menus = list(project.menus)
    lengths: dict[Path, int | None] = {}
    for index, menu in enumerate(menus):
        video = menu.background.video_path
        if video is None or video not in paths:
            continue
        if video not in lengths:
            try:
                lengths[video] = menu_video(video)
            except ToolError:
                lengths[video] = None
        if lengths[video] != menu.background.video_duration_ms:
            background = replace(menu.background, video_duration_ms=lengths[video])
            menus[index] = replace(menu, background=background)
    if all(new is old for new, old in zip(menus, project.menus, strict=True)):
        return project
    return replace(project, menus=menus)


def analyze_all(paths: Sequence[Path], context: TaskContext | None = None) -> list[Analysis]:
    """Analyzes ``paths`` one after the other, in this order.

    ``context`` hears which file is being analyzed, and can stop them between two files
    (:class:`~bdstyler.tasks.OperationCancelled`), even after the last one: a stop asked
    for while ffprobe reads a file is not forgotten.
    """
    context = context or TaskContext()
    analyses: list[Analysis] = []
    for number, path in enumerate(paths, start=1):
        if len(paths) == 1:
            message = tr("Analyse de « {name} »…").format(name=path.name)
        else:
            message = tr("Analyse de « {name} » ({number} sur {count})…").format(
                name=path.name, number=number, count=len(paths)
            )
        context.report(message, (number - 1) / len(paths))
        analyses.append(analyze(path))
    context.check()
    return analyses


# --------------------------------------------------------------------------- #
# From media to title
# --------------------------------------------------------------------------- #
def audio_tracks_for(info: MediaInfo) -> list[TrackSelection]:
    return [
        TrackSelection(
            stream_index=stream.index,
            enabled=True,
            language=stream.language,
            label=stream.title or describe_audio(stream),
            default=position == 0,
        )
        for position, stream in enumerate(info.audio)
    ]


def subtitle_tracks_for(info: MediaInfo) -> list[SubtitleTrack]:
    """Subtitle tracks of the file: checked if they can be burned; the first "forced" track that
    can be burned is shown when the title starts (that is the role of such a track). A forced
    track that is drawn or converted is flagged forced on the disc too (since 1.5.0,
    EXPERIMENTAL); a copied PGS one keeps the flags it has.
    """
    tracks: list[SubtitleTrack] = []
    default_taken = False
    for stream in info.subtitles:
        family = subtitle_format(stream.codec)
        usable = family in (SubtitleFormat.TEXT, SubtitleFormat.PGS, SubtitleFormat.BITMAP)
        default = usable and stream.forced and not default_taken
        default_taken = default_taken or default
        tracks.append(
            SubtitleTrack(
                stream_index=stream.index,
                enabled=usable,
                language=stream.language,
                label=stream.title or describe_subtitle(stream),
                default=default,
                # a PGS stream is copied with the flags of its own objects: nothing to set
                forced=stream.forced and family in (SubtitleFormat.TEXT, SubtitleFormat.BITMAP),
            )
        )
    return tracks


def chapters_for(info: MediaInfo) -> list[Chapter]:
    """Chapters of the file, sorted, without duplicates, and within the known duration."""
    chapters: list[Chapter] = []
    seen: set[int] = set()
    for source in info.chapters:
        if source.time_ms in seen or (info.duration_ms and source.time_ms >= info.duration_ms):
            continue
        seen.add(source.time_ms)
        chapters.append(
            Chapter(
                time_ms=source.time_ms,
                name=source.title or tr("Chapitre {number}").format(number=len(chapters) + 1),
            )
        )
    return chapters


def new_title(path: Path, analysis: Analysis | None = None) -> Title:
    """Title ready to add: name taken from the file, and everything the analysis learned."""
    title = Title(name=path.stem, source_path=path)
    if analysis is not None and analysis.info is not None:
        info = analysis.info
        title.media = info
        title.audio_tracks = audio_tracks_for(info)
        title.subtitle_tracks = subtitle_tracks_for(info)
        title.chapters = chapters_for(info)
    return title


def _empty_cores(old: MediaInfo | None, info: MediaInfo) -> set[int]:
    """The streams of the analysis ``old`` of a Blu-ray stream that hold nothing: up to 2.11.0, the
    AC-3 core that ffmpeg announces on the PID of a TrueHD without one was listed as a stereo
    sound, which the analysis leaves out now (:func:`~bdstyler.encoders.ffprobe.parse_probe`).
    ``info``, the new analysis, no longer has it.
    """
    if old is None or "mpegts" not in (old.container or "").split(","):
        return set()
    listed = {stream.index: stream for stream in old.audio}
    found = {stream.index for stream in info.audio}
    return {
        index
        for index, stream in listed.items()
        if index not in found
        and stream.codec == "ac3"
        and stream.bit_rate is None
        and stream.channel_layout is None
        and index - 1 in listed
        and listed[index - 1].codec == "truehd"
    }


def refreshed_fields(title: Title, info: MediaInfo) -> dict[str, Any]:
    """Fields to replace after a new analysis of ``title``.

    The user's choices are kept as long as they remain valid: a track selection is only redone
    if it is empty or targets a stream that no longer exists, and the file's chapters are only
    taken over if the title has none. What the disc does with the sound of each audio track
    (``audio_mode``) is part of its selection: it stays while the selection does, and is
    automatic again for the tracks of a file whose streams are no longer those of the title.
    """
    fields: dict[str, Any] = {"media": info}
    audio_ids = {stream.index for stream in info.audio}
    empty = _empty_cores(title.media, info)  # the choice of one goes alone, the others stay
    chosen = [track for track in title.audio_tracks if track.stream_index not in empty]
    if not chosen or any(track.stream_index not in audio_ids for track in chosen):
        fields["audio_tracks"] = audio_tracks_for(info)
    elif len(chosen) < len(title.audio_tracks):
        if not any(t.default for t in chosen) and any(t.default for t in title.audio_tracks):
            chosen[0] = replace(chosen[0], default=True)
        fields["audio_tracks"] = chosen
    subtitle_ids = {stream.index for stream in info.subtitles}
    embedded = [t for t in title.subtitle_tracks if not t.is_file]
    if not embedded or any(t.stream_index not in subtitle_ids for t in embedded):
        # tracks of the file redone; the subtitle files added by hand are kept, after them
        files = [t for t in title.subtitle_tracks if t.is_file]
        fresh = subtitle_tracks_for(info)
        if any(t.default for t in files):
            for track in fresh:
                track.default = False  # at most one track at startup: the one already chosen
        if fresh or embedded:
            fields["subtitle_tracks"] = fresh + files
    if not title.chapters and info.chapters:
        fields["chapters"] = chapters_for(info)
    return fields


# --------------------------------------------------------------------------- #
# The frame rate of the disc
# --------------------------------------------------------------------------- #
def disc_frame_rate(
    analyses: Sequence[Analysis], video_format: VideoFormat = VideoFormat.HD_1080
) -> FrameRate:
    """The frame rate of the disc that suits the videos best: for each video, the rate of the
    cadence (:func:`~bdstyler.core.video_format.cadence`) closest to its own (halved while it is
    above 40 images per second: 50 and 60 count as 25 and 30, 100 as 25), then the rate that
    cadence has on a disc of ``video_format`` (on a 720 disc 25 and 29.97 go at 50 and 59.94:
    a 25 fps video suits a 720p50 disc, not a 720p23.976 one); then the rate of most of the length;
    on a tie, that of the first video. 23.976 when no video says its rate.
    """
    rate = _suited_rate(_video_rates(analysis.info for analysis in analyses), video_format)
    return FPS_23_976 if rate is None else rate


def suggest_disc_frame_rate(
    titles: Iterable[Title], video_format: VideoFormat = VideoFormat.HD_1080, avchd: bool = False
) -> FrameRate | None:
    """What :func:`disc_frame_rate` says of the videos of ``titles`` (the slots without a video,
    the titles not analyzed and the files without a picture count for nothing, and so does a
    copy beyond the standard that the user forces, which keeps its own rate whatever the disc's:
    not on a DVD, ``avchd``, which takes no such copy); ``None`` when none says its frame rate:
    there is nothing to suggest.
    """
    return _suited_rate(
        _video_rates(
            t.media
            for t in titles
            if t.source_path is not None and (avchd or not _keeps_its_rate(t, video_format))
        ),
        video_format,
    )


def _keeps_its_rate(title: Title, video_format: VideoFormat) -> bool:
    """Whether the video of ``title`` is copied beyond the standard, the user forcing it: it is
    then declared at its own rate (:data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`), and
    another rate of the disc would change nothing of it.
    """
    video = title.media.video if title.media is not None else None
    return (
        video is not None
        and title.encoding is EncodingMode.REMUX
        and title.copy_unchecked
        and off_standard_rule(video, video_format) is not None
    )


def _video_rates(infos: Iterable[MediaInfo | None]) -> Iterator[tuple[FrameRate, int]]:
    """The frame rate and the length (ms) of each analysis that has a video with a known rate."""
    for info in infos:
        if info is not None and info.video is not None and info.video.frame_rate is not None:
            # a variable-rate video counts at the pictures it has, not at the grid of its times
            yield effective_rate(info.video) or info.video.frame_rate, info.duration_ms


def _suited_rate(
    videos: Iterable[tuple[FrameRate, int]], video_format: VideoFormat
) -> FrameRate | None:
    lengths: dict[FrameRate, int] = {}
    for frame_rate, duration_ms in videos:
        suited = disc_rate(cadence(frame_rate), video_format)
        lengths[suited] = lengths.get(suited, 0) + max(duration_ms, 1)
    if not lengths:
        return None
    return max(lengths, key=lambda rate: lengths[rate])  # on a tie, the first video's


# --------------------------------------------------------------------------- #
# Presentation (plain text: the interface formats it)
# --------------------------------------------------------------------------- #
def title_status(
    title: Title,
    disc_rate: FrameRate | None = None,
    video_format: VideoFormat | None = None,
    avchd: bool = False,
) -> tuple[str, str]:
    """(symbol, short label): ✓ compliant, ↻ to convert, ✗ unusable, ? not analyzed, ○ no
    video yet (a slot of a template, see :mod:`bdstyler.core.slots`), ⚠ a copy that the user
    forces: the video goes onto the disc as it is, whatever the checks of a copy say of it, and
    ✗ when the disc cannot take it that way (a compilation stops). With the disc at hand
    (``video_format``; ``disc_rate``: ``None`` if it is left out; ``avchd``: a DVD) the status
    is what the plan does; without it, what a disc of some format could do. A slideshow says so,
    with ✗ without a photo.
    """
    if title.slideshow is not None:
        count = len(title.slideshow.slides)
        if not count:
            return "✗", tr("diaporama sans photo")
        said = trn("diaporama de {count} photo", "diaporama de {count} photos", count)
        return "✓", said.format(count=count)
    if title.source_path is None:
        return "○", tr("vidéo à choisir")
    if title.media is None:
        return "?", tr("non analysé")
    if title.media.video is None:
        return "✗", tr("aucune piste vidéo")
    if title.encoding is EncodingMode.REMUX and title.copy_unchecked:
        if video_format is not None:
            if copy_refusals(title, disc_rate, video_format, avchd=avchd):
                return "✗", tr("copie forcée impossible")
            return "⚠", tr("copie forcée")
        if _forced_copy(title.media.video, avchd):
            return "⚠", tr("copie forcée")
    report = check_media(title.media)
    if report.remux_possible and not (avchd and _beyond_a_dvd(title)):
        return "✓", tr("conforme")
    return "↻", tr("à convertir")


def _beyond_a_dvd(title: Title) -> bool:
    """Whether a DVD (AVCHD) does not take as it is what a Blu-ray disc would: a video in MPEG-2
    or VC-1 or above 16 Mbit/s, a DTS sound."""
    info = title.media
    assert info is not None and info.video is not None  # an analysed title with a video
    codec = info.video.codec != "h264"
    return codec or bool(avchd_rate_problem(title)) or any(a.codec == "dts" for a in info.audio)


def _duration(ms: int) -> str:
    seconds = round(ms / 1000)
    return f"{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def _describe_slideshow(show: Slideshow) -> list[str]:
    """The lines of the report of a slideshow."""
    count = len(show.slides)
    photos = trn("{count} photo", "{count} photos", count).format(count=count)
    lines = [
        tr("Diaporama : {photos}, {duration}").format(
            photos=photos, duration=_duration(show.duration_ms)
        )
    ]
    if show.fade_ms:
        seconds = format_decimal(show.fade_ms / 1000, 0 if show.fade_ms % 1000 == 0 else 1)
        lines.append(tr("Transition : fondu de {seconds} s").format(seconds=seconds))
    else:
        lines.append(tr("Transition : sans fondu"))
    if show.music is not None:
        lines.append(
            tr("Musique : {path} (répétée jusqu'à la fin, avec un fondu de sortie)").format(
                path=show.music
            )
        )
    else:
        lines.append(tr("Sans musique : le diaporama est silencieux."))
    lines.append(tr("La vidéo du diaporama est encodée à la compilation (fonction expérimentale)."))
    return lines


def _video_fate(
    title: Title,
    video: VideoStreamInfo,
    disc_rate: FrameRate | None,
    video_format: VideoFormat,
    avchd: bool = False,
) -> str:
    """What becomes of a compliant video, after its verdict: " — …", or nothing. The copy is only
    for the title that asks for it (EXPERIMENTAL), whatever the format of the disc is.
    """
    if title.encoding is EncodingMode.TRANSCODE:
        return ""
    if title.encoding is EncodingMode.AUTO:
        return " — " + tr("ré-encodée quand même (la copie est une option expérimentale)")
    refused = copy_refusals(title, disc_rate, video_format, avchd=avchd)
    if refused:
        if title.copy_unchecked:
            return _forced_refusal(title, disc_rate, video_format, avchd)
        reasons = join_list(refused)
        return " — " + tr("ré-encodée, copie impossible : {reasons}").format(reasons=reasons)
    if title.copy_unchecked:
        fate = tr("copiée sans ré-encodage ({format}), copie forcée (à vos risques)")
    else:
        fate = tr("copiée sans ré-encodage ({format}) si son examen le permet (expérimental)")
    return " — " + fate.format(format=describe_copy(video, video_format))


def _forced_copy(video: VideoStreamInfo, avchd: bool = False) -> bool:
    """Whether a disc of some format could take ``video`` as it is, the user forcing the copy
    (H.264 in a size, a scan type and a rate that a row of the table says); which disc it is, and
    whether the plan copies it, is for the report and the plan to say, with the disc at hand.
    """
    return any(
        not check_copy(video, None, video_format, True, avchd) for video_format in VideoFormat
    )


def _forced_refusal(
    title: Title, disc_rate: FrameRate | None, video_format: VideoFormat, avchd: bool = False
) -> str:
    """What the report says of a forced copy that the disc cannot take as it is (after a dash):
    a compilation stops until the user unticks the box or corrects what stands in the way.
    Nothing for any other title.
    """
    if not _stops(title, disc_rate, video_format, avchd):
        return ""
    refused = copy_refusals(title, disc_rate, video_format, avchd=avchd)
    fate = tr("copie forcée impossible : {reasons} (la compilation s'arrêtera)")
    return " — " + fate.format(reasons=join_list(refused))


def _stops(
    title: Title, disc_rate: FrameRate | None, video_format: VideoFormat, avchd: bool = False
) -> bool:
    """Whether the compilation stops at ``title``: it forces the copy of its video, and the disc
    cannot take it as it is (:func:`~bdstyler.bdmv.plan.compile_project` raises). Nothing is
    encoded then, nor converted: the report has no fate to tell for its video.
    """
    return (
        title.encoding is EncodingMode.REMUX
        and title.copy_unchecked
        and bool(copy_refusals(title, disc_rate, video_format, avchd=avchd))
    )


def _copied(
    title: Title, disc_rate: FrameRate | None, video_format: VideoFormat, avchd: bool = False
) -> bool:
    """Whether the plan copies the video of ``title`` as it is (:func:`~bdstyler.bdmv.plan.
    compile_project` does: the title asks for it and nothing stands in the way).
    """
    return title.encoding is EncodingMode.REMUX and not copy_refusals(
        title, disc_rate, video_format, avchd=avchd
    )


def _rate_conversion(
    title: Title,
    video: VideoStreamInfo,
    disc_rate: FrameRate | None,
    video_format: VideoFormat,
    avchd: bool = False,
) -> str | None:
    """What becomes of the pictures of a video that is not at the rate of the disc, as the plan
    decides it (:mod:`bdstyler.bdmv.rate_conversion`); ``None``: nothing worth saying, the disc
    is left out, or the video is copied as it is (a copy is never converted).
    """
    if (
        disc_rate is None
        or _copied(title, disc_rate, video_format, avchd)
        or _stops(title, disc_rate, video_format, avchd)
    ):
        return None
    return report_line(
        conversion_of(video, disc_rate),
        fields=fields_built(title, disc_rate, video_format),
        fields_possible=not field_coding_problems(title, disc_rate, video_format),
    )


def _deinterlacing(
    title: Title,
    video: VideoStreamInfo,
    disc_rate: FrameRate | None,
    video_format: VideoFormat,
    avchd: bool = False,
) -> str | None:
    """What the encoding does about the fields of the video, as the plan decides it (whatever the
    verdict on the video and the way it is encoded); ``None``: nothing worth saying. A video that
    is copied is not filtered nor coded again: an interlaced one keeps its fields as they are.
    ``None`` too for a title at which the compilation stops (:func:`_stops`).
    """
    if _stops(title, disc_rate, video_format, avchd):
        return None
    if _copied(title, disc_rate, video_format, avchd):
        if video.scan_type is not ScanType.INTERLACED:
            return None
        kept = tr(
            "aucun : les trames de la source entrelacée sont copiées telles quelles (expérimental)"
        )
        return tr("Désentrelacement : {fate}").format(fate=kept)
    first = field_coding_for(title, disc_rate, video_format)
    fate: str | None
    if fields_built(title, disc_rate, video_format):
        fate = tr("1080i natif, trames fabriquées à partir des images de la source (expérimental)")
    elif first is not None:
        fate = tr("1080i natif, les trames sont gardées ({first} en premier ; expérimental)")
        fate = fate.format(first=first_field_name(first))
    else:
        interlaced = video.scan_type is ScanType.INTERLACED
        if deinterlace_for(title):
            fate = (
                tr("désentrelacée à l'encodage (bwdif)")
                if interlaced
                else tr(
                    "forcé, bien que la source ne soit pas annoncée entrelacée (légère perte de "
                    "netteté verticale)"
                )
            )
        elif interlaced:
            fate = tr(
                "aucun, la source entrelacée est encodée telle quelle (effet de peigne possible)"
            )
        else:
            fate = None
        if title.deinterlace is Deinterlace.FIELDS:  # treated as in the automatic mode, then
            reasons = join_list(field_coding_problems(title, disc_rate, video_format))
            impossible = tr("1080i natif impossible ({reasons})").format(reasons=reasons)
            fate = join_list([fate, impossible]) if fate else impossible
    return tr("Désentrelacement : {fate}").format(fate=fate) if fate else None


def _reasons(stream: AudioStreamInfo, because: Sequence[str], avchd: bool) -> str:
    """The reasons of the analysis, as they follow what becomes of ``stream``. The analysis says
    what a Blu-ray does with a TrueHD: on a DVD, which carries none, that is said instead.
    """
    if avchd and stream.codec == "truehd":
        because = [tr("un disque AVCHD ne porte pas de TrueHD")]
    return f" ({join_list(because)})" if because else ""


def _audio_fate(
    stream: AudioStreamInfo,
    mode: AudioMode,
    because: Sequence[str],
    normalize: bool = False,
    avchd: bool = False,
) -> tuple[str, str]:
    """What becomes of the audio track ``stream`` that the disc takes, and what to say after it:
    the reasons (``because``, as the analysis gives them) that a sound is converted, for a sound
    that is. A sound that the user asked to keep (EXPERIMENTAL) and that the format cannot take
    is converted too, and the line says why, unless that is what ``because`` says. With
    ``normalize`` (the loudness of the disc is set), an AC-3 that would be copied is encoded
    again, and the line says it is for the volume.
    """
    decision = audio_decision(
        stream, stream.language, stream.index, mode, normalize=normalize, avchd=avchd
    )
    plan = decision.plan
    if plan.codec == "lpcm":
        action = tr("écrite en {sound} (son d'origine, expérimental)")
        return action.format(sound=sound_name(plan)), ""
    if plan.codec == "truehd":
        action = tr("copiée telle quelle en {sound}, avec un cœur AC-3 (expérimental)")
        return action.format(sound=sound_name(plan)), ""
    if plan.copy and plan.codec != "ac3":
        action = tr("copiée telle quelle en {sound} (expérimental)")
        return action.format(sound=sound_name(plan)), ""
    reasons = _reasons(stream, because, avchd)
    if avchd and stream.codec == "dts" and mode is AudioMode.AUTO and not because:
        reasons = " (" + tr("un disque AVCHD ne porte pas de DTS") + ")"
    if plan.copy:
        return tr("copiée telle quelle"), reasons
    action = tr("encodée en AC-3 {channels} canaux").format(channels=plan.channels)
    if decision.reencoded:  # no reason of the analysis: this one is the disc's
        reasons = " (" + tr("ré-encodée pour en régler le volume, avec une petite perte") + ")"
    if decision.reason and decision.reason != join_list(because):
        reason = tr("le son d'origine ne peut pas être gardé : {reason}")
        reasons += " — " + reason.format(reason=decision.reason)
    return action, reasons


def _subtitle_fate(
    title: Title,
    info: MediaInfo,
    stream: SubtitleStreamInfo,
    check: StreamCheck,
    frame: tuple[int, int],
) -> str:
    """What becomes of the subtitle stream ``stream`` (``check``: the analysis of it), on a disc
    whose pictures are ``frame`` in size, as the plan decides it
    (:func:`~bdstyler.bdmv.plan.subtitle_source_for`): left out when its track is not checked,
    copied, or why it is drawn again or converted, or why it is not burned.
    """
    track = next(
        (t for t in title.subtitle_tracks if t.path is None and t.stream_index == stream.index),
        None,
    )
    if track is None or not track.enabled:
        return tr("non retenus")
    source = subtitle_source_for(track, info, frame)
    if source is SubtitleSource.PGS:
        return tr("repris tels quels")
    if (
        source is None
        and subtitle_format(stream.codec) is SubtitleFormat.PGS
        and info.video is not None
    ):
        return tr(
            "non gravés : faits pour une image de {width}×{height}, le disque est en "
            "{disc_width}×{disc_height}"
        ).format(
            width=info.video.width,
            height=info.video.height,
            disc_width=frame[0],
            disc_height=frame[1],
        )
    return join_list(check.reasons)


def describe_title(
    title: Title,
    disc_rate: FrameRate | None = None,
    video_format: VideoFormat = VideoFormat.HD_1080,
    normalize: bool = False,
    avchd: bool = False,
) -> list[str]:
    """Lines of an analysis report: file, streams, verdicts and what will be done (on a disc at
    ``disc_rate`` of ``video_format``; ``None``: left out; with ``normalize``, a disc whose
    sounds are brought to one level, which encodes again an AC-3 that it would copy; with
    ``avchd``, a DVD, which takes neither a DTS nor a video in MPEG-2, VC-1 or above 16 Mbit/s
    as it is). For a slideshow: its photos, its transition and its music.
    """
    if title.slideshow is not None:
        return _describe_slideshow(title.slideshow)
    if title.source_path is None:
        return [
            tr(
                "Emplacement libre : choisissez sa vidéo (clic droit sur le titre). Les boutons "
                "qui mènent à ce titre la liront."
            )
        ]
    lines = [tr("Fichier : {source_path}").format(source_path=title.source_path)]
    info = title.media
    if info is None:
        lines.append(tr("Non analysé : relancez l'analyse (clic droit sur le titre)."))
        return lines
    report = check_media(info)
    facts = [info.container or tr("conteneur inconnu")]
    if info.duration_ms:
        facts.append(_duration(info.duration_ms))
    if info.size_bytes:
        facts.append(format_size(info.size_bytes))
    lines.append(" · ".join(facts))
    if report.video is not None and info.video is not None:
        check = check_video(info.video, avchd)  # a DVD takes less, and H.264 only
        over = avchd_rate_problem(title) if avchd else None
        against = [*check.reasons, *([over] if over else [])]
        if check.verdict is not Verdict.KEEP or over:
            if title.copy_unchecked and _copied(title, disc_rate, video_format, avchd):
                # what the analysis finds against the copy, which the user chose to go without
                verdict = tr(
                    "{reasons} — mais copiée sans ré-encodage ({format}) : copie forcée (à vos "
                    "risques)"
                ).format(
                    reasons=join_list(against),
                    format=describe_copy(info.video, video_format),
                )
            else:
                verdict = tr("à convertir : {reasons}").format(reasons=join_list(against))
                verdict += _forced_refusal(title, disc_rate, video_format, avchd)
        else:
            fate = _video_fate(title, info.video, disc_rate, video_format, avchd)
            verdict = tr("conforme") + fate
        lines.append(
            tr("Vidéo : {description} — {verdict}").format(
                description=check.description, verdict=verdict
            )
        )
        if rate := _rate_conversion(title, info.video, disc_rate, video_format, avchd):
            lines.append(rate)
        if deinterlacing := _deinterlacing(title, info.video, disc_rate, video_format, avchd):
            lines.append(deinterlacing)
    checked = [t.stream_index for t in title.audio_tracks if t.enabled]
    selected, ignored = set(checked), set(checked[MAX_AUDIO_TRACKS:])
    modes = {t.stream_index: t.audio_mode for t in title.audio_tracks}
    for stream in info.audio:
        audio_check = report.audio_check(stream.index)
        assert audio_check is not None
        if title.audio_tracks and stream.index not in selected:
            action = tr("non retenue")
            reasons = _reasons(stream, audio_check.reasons, avchd)
        elif stream.index in ignored:
            action, reasons = tr("ignorée"), ""
        else:
            mode = modes.get(stream.index, AudioMode.AUTO)
            action, reasons = _audio_fate(stream, mode, audio_check.reasons, normalize, avchd)
        lines.append(
            tr("Audio #{index} : {description} — {action}{reasons}").format(
                index=stream.index,
                description=audio_check.description,
                action=action,
                reasons=reasons,
            )
        )
    lines.extend(
        tr("Sous-titres #{index} : {description} — {fate}").format(
            index=check.index,
            description=check.description,
            fate=_subtitle_fate(title, info, stream, check, video_format.size),
        )
        for stream, check in zip(info.subtitles, report.subtitles, strict=True)
    )
    if info.chapters:
        lines.append(tr("Chapitres dans le fichier : {count}").format(count=len(info.chapters)))
    lines.extend(tr("Remarque : {note}").format(note=note) for note in report.notes)
    return lines


def summarize(analyses: Sequence[Analysis], filled: int = 0, avchd: bool = False) -> str:
    """Summary of an import, for the status bar; ``filled``: how many of the videos went into
    the free slots of the project (the others were added as new titles); ``avchd``: the disc is
    a DVD, which takes less as it is.
    """
    counts = dict.fromkeys(("✓", "↻", "?", "✗"), 0)  # by symbol: the label is translated
    for analysis in analyses:
        counts[title_status(new_title(analysis.path, analysis), avchd=avchd)[0]] += 1
    labels = {
        "✓": trn("{count} conforme", "{count} conformes", counts["✓"]),
        "↻": trn("{count} à convertir", "{count} à convertir", counts["↻"]),
        "?": trn("{count} non analysé", "{count} non analysés", counts["?"]),
        "✗": trn("{count} sans piste vidéo", "{count} sans piste vidéo", counts["✗"]),
    }
    added = len(analyses) - filled
    head = []
    if filled:
        head.append(
            trn("{count} emplacement rempli", "{count} emplacements remplis", filled).format(
                count=filled
            )
        )
    if added or not filled:
        head.append(
            trn("{count} titre ajouté", "{count} titres ajoutés", added).format(count=added)
        )
    verdicts = [labels[symbol].format(count=count) for symbol, count in counts.items() if count]
    text = ", ".join(head)
    if verdicts:
        text += " — " + ", ".join(verdicts)
    errors = [analysis.error for analysis in analyses if analysis.error]
    return f"{text}. {errors[0]}" if errors else text
