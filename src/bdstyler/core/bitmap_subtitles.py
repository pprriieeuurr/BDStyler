"""The picture subtitles of a DVD or a TV recording, converted to PGS streams (since 1.5.0).

EXPERIMENTAL: nothing of what this writes has been played, and it was tried on streams made by
ffmpeg's own ``dvdsub`` and ``dvbsub`` encoders, not on real DVDs or recordings.

For each movie of the disc that has such tracks (:func:`produce`):

1. one ffprobe call reads what the source says of the way its picture and its subtitles fit
   together (:func:`~bdstyler.encoders.sub2video.probe_source`): the size and the shape of the
   pixels of its video, the canvas of its subtitles, where its clock starts;
2. one run of ffmpeg decodes **all** the picture tracks of the movie (one read of the source)
   and scales them onto the rectangle that the video picture takes on the frame of the disc
   (:func:`~bdstyler.encoders.sub2video.extract_bitmap_frames`): a PNG file per change of what is
   shown, in a folder per track;
3. for each track, the pictures are read in order of time, one at a time (:func:`frame_spans`),
   and become spans of time with a quantized object each; the offset of the track is applied
   (:func:`~bdstyler.bdmv.subtitle_timing.shifted_spans`: what it leaves before the start of the
   video is counted), the timing is settled once and counted
   (:func:`~bdstyler.bdmv.subtitle_timing.normalise`), and the ``.sup`` stream is written under
   the name that the plan gave the track (:func:`~bdstyler.bdmv.pgs_bitmap.write_bitmap_pgs`).

What the pictures say, as ffmpeg's decoders give them (measured with ffmpeg 6.1.1 and 9.0.3, see
:mod:`bdstyler.encoders.sub2video`): a picture of the whole canvas, empty where nothing is drawn,
each time what is shown changes; an empty one when it goes away, if the stream says when; copies
of the picture that is up, just before a change and when another track changes. So an empty
picture ends the display, a picture like the one that is up is a repeat, any other starts a
display and ends the one before it. The pictures that come at one moment are read in order, the
last of them being what is shown from then on; an empty one that comes at the very moment its
display starts (a subpicture that no stop command ends, or ends after no time, is shown for no
time by the decoder) is no end: the display has none. An end that is more than
:data:`~bdstyler.bdmv.subtitle_timing.STATED_END_MAX_S` after the start is not believed (the
timing settles it): the decoder ends a VobSub whose stop command says 0xFFFF 745 s later, and one
of DVB at its page time-out; such a display lasts until the next one, or ten seconds.

Nothing here knows Qt: the compile dialog and the phone see only the messages that
:func:`produce` reports and the warnings that it returns.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Collection, Sequence
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from bdstyler.bdmv.compliance import SubtitleFormat, subtitle_format
from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, BitmapObject, quantize_bitmap, write_bitmap_pgs
from bdstyler.bdmv.subtitle_geometry import placement
from bdstyler.bdmv.subtitle_timing import (
    STATED_END_MAX_S,
    Span,
    TimingReport,
    normalise,
    shifted_spans,
)
from bdstyler.encoders.sub2video import (
    BitmapTrack,
    SourceFacts,
    canvas_groups,
    decode_png,
    extract_bitmap_frames,
    frame_files,
    probe_source,
)
from bdstyler.files import remove_tree
from bdstyler.i18n import join_list, tr, trn
from bdstyler.subtitles import Picture, SubtitleError
from bdstyler.tasks import TaskContext

if TYPE_CHECKING:
    from bdstyler.bdmv.plan import SubtitlePlan, TitlePlan
    from bdstyler.bdmv.subtitle_geometry import Rect
    from bdstyler.core.pipeline import CompileJob

__all__ = ["BitmapTask", "frame_spans", "produce"]

#: Pictures read between two reports of the progress (every picture is a cancellation point).
_REPORT_EVERY = 10
#: Part of a movie's share of the progress that the run of ffmpeg takes, the rest being the
#: conversion of the pictures (measured on a film of 1500 subtitles: 33 s of 82).
_EXTRACT_SHARE = 0.35

#: A track to convert: its movie, its number on the disc (from 1) and its plan.
BitmapTask = tuple["TitlePlan", int, "SubtitlePlan"]
_Probe = Callable[..., SourceFacts]
_Extract = Callable[..., None]


def frame_spans(
    files: Sequence[tuple[int, Path]],
    frame: tuple[int, int],
    *,
    origin_s: float = 0.0,
    tick: Callable[[int, int], None] | None = None,
) -> list[Span[BitmapObject]]:
    """The displays of one track, from its pictures ``files`` (time in ms on the clock of the
    source, file; the files of one moment in the order in which the decoder made them), each
    ``frame`` in size, as spans of seconds on the clock of the clip (``origin_s`` is taken
    off); the end of a span is ``None`` when the stream does not say it (nothing ends it, or it
    is empty from the moment it starts), and otherwise the time of the picture that ends it,
    however far (the timing does not believe an end that is too far).

    The pictures are read, and the files deleted, one after the other: of all of them only the
    file that is being read, and the (coded) objects of the displays, are kept in memory.
    ``tick(done, total)`` is called before each file (the caller reports its progress and stops
    at a cancellation there).
    """
    blank = bytes(frame[0] * frame[1] * 4)
    spans: list[Span[BitmapObject]] = []
    up: tuple[int, BitmapObject] | None = None  # what is on screen: since when (ms), and what
    previous = None  # the bytes of the file before: ffmpeg writes copies, which cost nothing here
    for done, (millis, path) in enumerate(files):
        if tick is not None:
            tick(done, len(files))
        data = path.read_bytes()
        with contextlib.suppress(OSError):  # whatever is left is removed with the folder
            path.unlink()
        if data == previous:
            continue
        previous = data
        pixels = decode_png(data, frame, path.name)
        shown = None if pixels == blank else quantize_bitmap(Picture(pixels, *frame, 0, 0))
        if up is not None and shown == up[1]:
            continue  # the picture that is up again, or one that differs by what is not visible
        if up is not None and shown is not None and millis == up[0]:
            up = (millis, shown)  # another picture at the moment it came: only the last counts
            continue
        if up is not None:
            spans.append(_span(up, millis, origin_s))
        up = None if shown is None else (millis, shown)
    if up is not None:
        spans.append(Span(up[0] / 1000 - origin_s, None, up[1]))
    return spans


def _span(up: tuple[int, BitmapObject], millis: int, origin_s: float) -> Span[BitmapObject]:
    """The display ``up`` (since when in ms, what), which a picture at ``millis`` ends or
    replaces. A picture at the very moment of the start is no end: the decoder shows a subpicture
    that no stop command ends for no time, which is no length of display."""
    start = up[0] / 1000 - origin_s
    return Span(start, None if millis <= up[0] else millis / 1000 - origin_s, up[1])


def produce(
    job: CompileJob,
    tasks: Collection[BitmapTask],
    folder: Path,
    context: TaskContext,
    *,
    probe: _Probe | None = None,
    extract: _Extract | None = None,
) -> list[str]:
    """Writes, under the name that its plan gives it (in ``job.assets_dir``), the PGS stream of
    each of the ``tasks``, and returns the warnings of what the conversion could not keep (empty
    when it kept everything). ``folder`` holds the pictures while they are read (each movie's
    are removed when it is done). What was done to each track is reported as a step of the
    compilation, as are the stages of the work.

    Raises :class:`~bdstyler.tasks.ToolError` (ffprobe, ffmpeg), :class:`~bdstyler.subtitles.
    SubtitleError` (a picture that cannot be read, a track that is not a picture subtitle of the
    file any more), :class:`~bdstyler.bdmv.pgs.PgsError` and
    :class:`~bdstyler.tasks.OperationCancelled`.

    ``probe`` and ``extract`` stand for :func:`~bdstyler.encoders.sub2video.probe_source` and
    :func:`~bdstyler.encoders.sub2video.extract_bitmap_frames` (looked up when called).
    """
    reader, extractor = probe or probe_source, extract or extract_bitmap_frames
    movies: dict[int, list[BitmapTask]] = {}
    for task in tasks:
        movies.setdefault(task[0].number, []).append(task)
    warnings: list[str] = []
    for position, movie in enumerate(movies.values()):
        window = (position / len(movies), (position + 1) / len(movies))
        warnings += _convert_movie(job, movie, folder, context, window, reader, extractor)
    return warnings


def _convert_movie(
    job: CompileJob,
    movie: Sequence[BitmapTask],
    folder: Path,
    context: TaskContext,
    window: tuple[float, float],
    probe: _Probe,
    extract: _Extract,
) -> list[str]:
    title = movie[0][0]
    frame = job.plan.frame_size
    # the clip counts its time from the earliest start of the streams that it takes
    sounds = [sound.stream_index for sound in title.audio if sound.stream_index is not None]
    facts = probe(title.source, sounds)
    _check_pictures(title, movie, facts)
    rect = placement(facts.video_size, facts.sar, frame, copy=title.copy_video)
    tracks = [BitmapTrack(_stream(sub), f"s{number:02d}") for _, number, sub in movie]
    work = folder / f"bitmap_{title.number:02d}"
    start, end = window
    middle = start + (end - start) * _EXTRACT_SHARE
    reading = tr("Lecture des sous-titres image du film {film}").format(film=title.number)
    context.report(reading, start)
    extract(
        title.source,
        canvas_groups(tracks, facts),
        frame,
        rect,
        duration_s=title.duration_s or 0.0,
        folder=work,
        start_s=facts.origin_s,
        on_fraction=context.window(start, middle, reading),
        cancel=context.cancel,
    )
    warnings: list[str] = []
    for k, ((_, number, sub), track) in enumerate(zip(movie, tracks, strict=True)):
        low = middle + (end - middle) * k / len(movie)
        high = middle + (end - middle) * (k + 1) / len(movie)
        warnings += _convert_track(
            job, title, number, sub, work / track.folder, facts, frame, rect, context, (low, high)
        )
    with contextlib.suppress(OSError):  # the folder of the job is removed in any case
        remove_tree(work)
    return warnings


def _check_pictures(title: TitlePlan, movie: Sequence[BitmapTask], facts: SourceFacts) -> None:
    """Refuses a track that is not a picture subtitle of the file as it is now. The plan trusts
    the analysis that the project holds, and the file may have been replaced since: ffmpeg would
    take whatever stream has the number (a video, for one) for the pictures of a subtitle."""
    for _, number, sub in movie:
        if subtitle_format(facts.codecs.get(_stream(sub), "")) is not SubtitleFormat.BITMAP:
            raise SubtitleError(
                tr(
                    "La piste de sous-titres {track} du film {film} n'est plus un sous-titre "
                    "image de « {name} » : le fichier a changé depuis son analyse. Relancez "
                    "l'analyse (clic droit sur le titre)."
                ).format(track=number, film=title.number, name=title.source.name)
            )


def _convert_track(
    job: CompileJob,
    title: TitlePlan,
    number: int,
    sub: SubtitlePlan,
    pictures: Path,
    facts: SourceFacts,
    frame: tuple[int, int],
    rect: Rect,
    context: TaskContext,
    window: tuple[float, float],
) -> list[str]:
    """Reads the pictures of one track, settles their timing and writes its stream; returns its
    warnings."""
    assert sub.asset is not None  # a converted track always has its stream's name
    name = tr("Sous-titres du film {film}, piste {track} ({language})").format(
        film=title.number, track=number, language=sub.language
    )
    shown = name  # the offset is said only when there is one
    if sub.offset_ms:
        shown = tr("{name}, décalage de {offset:+d} ms").format(name=name, offset=sub.offset_ms)
    low, high = window

    def tick(done: int, total: int) -> None:
        if done % _REPORT_EVERY == 0:
            context.report(shown, low + (high - low) * done / max(1, total))
        else:
            context.check()  # a stop takes effect from the next picture

    spans = frame_spans(frame_files(pictures), frame, origin_s=facts.origin_s, tick=tick)
    spans, early = shifted_spans(spans, sub.offset_ms / 1000)
    # the times are on the clock of the clip, which a late picture makes longer than the video
    rate = job.plan.frame_rate
    end_s = facts.delay.video_end_s(
        title.duration_s, rate.numerator / rate.denominator, built=title.fields_built
    )
    timed, report = normalise(spans, duration=end_s)
    report = replace(report, early=early)
    target = job.assets_dir / sub.asset
    target.parent.mkdir(parents=True, exist_ok=True)
    write_bitmap_pgs(
        target,
        [BitmapDisplay(shot.start, shot.end, shot.payload) for shot in timed],
        size=frame,
        forced=sub.forced,
    )
    said = tr("{name} : {detail}")
    context.report(said.format(name=shown, detail=_summary(report)), high)
    return [said.format(name=name, detail=_loss(report))] if report.lost else []


def _stream(sub: SubtitlePlan) -> int:
    assert sub.stream_index is not None  # a track of the source: its stream is known
    return sub.stream_index


def _summary(report: TimingReport) -> str:
    """What was done to a track, for the step of the compilation that says it."""
    if not report.kept:
        return tr("aucun sous-titre")
    parts = [trn("{count} écran", "{count} écrans", report.kept).format(count=report.kept)]
    if report.merged:
        parts.append(
            trn("{count} fusionné", "{count} fusionnés", report.merged).format(count=report.merged)
        )
    if report.dropped:
        parts.append(
            trn("{count} abandonné", "{count} abandonnés", report.dropped).format(
                count=report.dropped
            )
        )
    if report.shortened:
        parts.append(
            trn(
                "{count} de plus de {limit} s raccourci",
                "{count} de plus de {limit} s raccourcis",
                report.shortened,
            ).format(count=report.shortened, limit=round(STATED_END_MAX_S))
        )
    if report.early:
        parts.append(tr("{count} avant le début de la vidéo").format(count=report.early))
    if report.cut:
        parts.append(tr("{count} après la fin de la vidéo").format(count=report.cut))
    return ", ".join(parts)


def _loss(report: TimingReport) -> str:
    """The warning about the screens of a track that are not on the disc."""
    causes: list[str] = []
    if report.dropped:
        causes.append(tr("{count} de moins de 0,2 s").format(count=report.dropped))
    if report.early:
        causes.append(tr("{count} avant le début de la vidéo").format(count=report.early))
    if report.cut:
        causes.append(tr("{count} après la fin de la vidéo").format(count=report.cut))
    text = trn(
        "{count} écran n'a pas pu être gravé ({causes})",
        "{count} écrans n'ont pas pu être gravés ({causes})",
        report.lost,
    )
    return text.format(count=report.lost, causes=join_list(causes))
