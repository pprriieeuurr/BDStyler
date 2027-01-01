"""The video of a slideshow title, made before its clip (EXPERIMENTAL, since 2.11.0).

Each photo is first composed once in the picture of the disc (turned as the camera held it,
:mod:`bdstyler.encoders.pictures`); a short segment is then encoded for the time it is held alone,
and one for each fade into the next, and the segments are joined without being encoded again,
with the music of the show (repeated to its length, faded out at its end) as 48 kHz stereo PCM.
The writer then makes the clip of the title from this file, as from any video. A segment at a time
keeps the memory that the photos take bounded, whatever their number.

The pictures of the file are those of the disc's size and rate, BT.709 limited range, H.264 at a
constant quality well above that of the clips, so that the second encoding costs little.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from bdstyler.bdmv.plan import DiscPlan, SlideshowPlan
from bdstyler.encoders.ffmpeg import FfmpegError, run_ffmpeg
from bdstyler.encoders.pictures import (
    PictureError,
    composition_filters,
    input_arguments,
    probe_picture,
)
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.i18n import tr
from bdstyler.models import FrameRate
from bdstyler.tasks import BackendError, TaskContext

__all__ = ["Segment", "frames_at", "render_slideshow", "segments", "work_bytes"]

_QUALITY: Final = ("-c:v", "libx264", "-preset", "superfast", "-crf", "16", "-bf", "0")
_COLORS: Final = (
    "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
    "-colorspace", "bt709", "-color_range", "tv",
)  # fmt: skip
#: The last seconds of the music of a show fade out.
_FADE_OUT_S: Final = 2.0
_SOUND_RATE: Final = 48_000
#: A WAV file smaller than this holds no sound that could be repeated.
_LEAST_SOUND_BYTES: Final = 4096
#: Progress weights, in frames of video: composing a photo, and the music and the joining for each
#: frame of the show.
_STILL_WEIGHT: Final = 10
_SOUND_WEIGHT: Final = 0.05
_JOIN_WEIGHT: Final = 0.05
#: What the work files of a show may take, on the large side: a held photo, a second of fade, a
#: second of video beyond them, a second of PCM sound.
_HOLD_BYTES: Final = 2_500_000
_FADE_BYTES_PER_S: Final = 4_000_000
_VIDEO_BYTES_PER_S: Final = 100_000
_SOUND_BYTES_PER_S: Final = _SOUND_RATE * 4


@dataclass(frozen=True, slots=True)
class Segment:
    """A part of the video: photo ``photo`` held for ``frames`` pictures, or, with ``next``, its
    fade into photo ``next`` (both from 0).
    """

    photo: int
    frames: int
    next: int | None = None


def frames_at(time_ms: int, rate: FrameRate) -> int:
    """The number of the first picture of the instant ``time_ms`` of a video at ``rate``."""
    return (time_ms * rate.numerator + rate.denominator * 500) // (rate.denominator * 1000)


def segments(show: SlideshowPlan, rate: FrameRate) -> list[Segment]:
    """The parts of the video of ``show``, in order. Photo ``k`` is held from its start to where
    its fade into the next begins, that fade ends where the next starts: the pictures add up to
    those of the whole show.
    """
    parts: list[Segment] = []
    for number, slide in enumerate(show.slides):
        last = number == len(show.slides) - 1
        start = frames_at(slide.start_ms, rate)
        if last:
            end = frames_at(show.duration_ms, rate)
        else:
            end = frames_at(show.slides[number + 1].start_ms - show.fade_ms, rate)
        if end > start:
            parts.append(Segment(number, end - start))
        if not last:
            joined = frames_at(show.slides[number + 1].start_ms, rate)
            if joined > end:
                parts.append(Segment(number, joined - end, number + 1))
    return parts


def work_bytes(plan: DiscPlan) -> int:
    """What the work files of the slideshows of ``plan`` may take on the disc's volume while they
    are made (the segments, and the file that joins them), on the large side; 0 without one.
    """
    total = 0.0
    for title in plan.titles:
        show = title.slideshow
        if show is None:
            continue
        seconds = show.duration_ms / 1000
        fades = max(0, len(show.slides) - 1) if show.fade_ms else 0
        video = (
            len(show.slides) * _HOLD_BYTES
            + fades * show.fade_ms / 1000 * _FADE_BYTES_PER_S
            + seconds * _VIDEO_BYTES_PER_S
        )
        total += 2 * video + seconds * _SOUND_BYTES_PER_S
    return round(total)


def render_slideshow(
    show: SlideshowPlan,
    target: Path,
    folder: Path,
    *,
    name: str,
    rate: FrameRate,
    size: tuple[int, int],
    ffmpeg: str,
    context: TaskContext,
) -> None:
    """Makes the video of ``show`` (``name``: its title, for the messages) into ``target``, a
    ``.mov`` file, at ``rate`` pictures a second and ``size``, its work files in ``folder``, an
    existing folder that the caller removes.

    :class:`~bdstyler.tasks.BackendError` for a photo or a music that cannot be read, or an
    ffmpeg that fails; :class:`~bdstyler.tasks.OperationCancelled` on cancellation.
    """
    maker = _Maker(show, folder, name, rate, size, ffmpeg, context)
    maker.make(target)


class _Maker:
    """The steps of :func:`render_slideshow`, in the folder of its work files."""

    def __init__(
        self,
        show: SlideshowPlan,
        folder: Path,
        name: str,
        rate: FrameRate,
        size: tuple[int, int],
        ffmpeg: str,
        context: TaskContext,
    ) -> None:
        self.show, self.folder, self.name = show, folder, name
        self.rate, (self.width, self.height) = rate, size
        self.ffmpeg, self.context = ffmpeg, context
        # ffmpeg takes a rate as a fraction; the time base of the segments counts them exactly
        self.fps = f"{rate.numerator}/{rate.denominator}"
        self.timescale = rate.numerator if rate.denominator != 1 else rate.numerator * 1000
        self.total = frames_at(show.duration_ms, rate)
        self.parts = segments(show, rate)
        self.weight = (
            len(show.slides) * _STILL_WEIGHT
            + self.total
            + self.total * (_JOIN_WEIGHT + (_SOUND_WEIGHT if show.music else 0))
        )
        self.done = 0.0

    def make(self, target: Path) -> None:
        names: list[str] = []
        stills: dict[int, str] = {}
        for number, part in enumerate(self.parts):
            for photo in [part.photo] if part.next is None else [part.photo, part.next]:
                if photo not in stills:
                    stills[photo] = self._still(photo)
            for photo in [photo for photo in stills if photo < part.photo]:
                (self.folder / stills.pop(photo)).unlink(missing_ok=True)
            names.append(self._segment(number, part, stills))
        for still in stills.values():
            (self.folder / still).unlink(missing_ok=True)
        music = self._music() if self.show.music is not None else None
        self._join(names, music, target)
        for name in [*names, *([music] if music else [])]:
            (self.folder / name).unlink(missing_ok=True)

    def _run(
        self,
        arguments: list[str],
        weight: float,
        message: str,
        seconds: float,
    ) -> None:
        start = self.done / self.weight
        self.done += weight
        window: Callable[[float], None] = self.context.window(
            start, self.done / self.weight, message
        )
        window(0.0)
        command = [self.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", *arguments]
        run_ffmpeg(
            command,
            duration_s=seconds,
            on_fraction=window,
            cancel=self.context.cancel,
            cwd=self.folder,
        )

    def _photo_message(self, photo: int) -> str:
        return tr("Diaporama « {name} » : photo {number} sur {count}").format(
            name=self.name, number=photo + 1, count=len(self.show.slides)
        )

    def _still(self, photo: int) -> str:
        """The photo composed in the picture of the disc, as raw RGB."""
        path = self.show.slides[photo].path
        still = f"photo{photo:03d}.raw"
        try:
            picture = probe_picture(path)
            filters = composition_filters(picture, self.width, self.height, self.show.fit)
            self._run(
                [
                    *input_arguments(picture), "-vf", ",".join([*filters, "format=rgb24"]),
                    "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", still,
                ],
                _STILL_WEIGHT, self._photo_message(photo), 1.0,
            )  # fmt: skip
        except (PictureError, FfmpegError) as exc:
            raise BackendError(
                tr(
                    "Diaporama « {name} » : la photo {number} ({path}) ne peut pas être lue : "
                    "{error}"
                ).format(name=self.name, number=photo + 1, path=path, error=exc)
            ) from exc
        # ffmpeg succeeds without writing a picture when the file holds none
        expected = self.width * self.height * 3
        written = self.folder / still
        if not written.is_file() or written.stat().st_size != expected:
            raise BackendError(
                tr(
                    "Diaporama « {name} » : la photo {number} ({path}) ne peut pas être lue : "
                    "{error}"
                ).format(
                    name=self.name,
                    number=photo + 1,
                    path=path,
                    error=tr("aucune image dans le fichier"),
                )
            )
        return still

    def _still_input(self, still: str) -> list[str]:
        return [
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.width}x{self.height}",
            "-r", self.fps, "-i", still,
        ]  # fmt: skip

    def _held(self, frames: int) -> str:
        """The filters that make ``frames`` pictures of the video out of a still, and one more,
        which ``-frames:v`` cuts: ``fps`` can drop the last picture after ``setpts``.
        """
        return (
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
            f"loop=loop={frames}:size=1:start=0,setpts=N/({self.fps})/TB,fps={self.fps}"
        )

    def _segment(self, number: int, part: Segment, stills: dict[int, str]) -> str:
        segment = f"part{number:04d}.mov"
        if part.next is None:
            inputs = self._still_input(stills[part.photo])
            chain = ["-vf", self._held(part.frames)]
        else:
            inputs = [
                *self._still_input(stills[part.photo]),
                *self._still_input(stills[part.next]),
            ]
            seconds = part.frames * self.rate.denominator / self.rate.numerator
            held = self._held(part.frames)
            chain = [
                "-filter_complex",
                f"[0:v]{held}[a];[1:v]{held}[b];"
                f"[a][b]xfade=transition=fade:duration={seconds:.9f}:offset=0,format=yuv420p[v]",
                "-map",
                "[v]",
            ]
        try:
            self._run(
                [
                    *inputs, *chain, "-frames:v", str(part.frames), *_QUALITY, *_COLORS,
                    "-video_track_timescale", str(self.timescale), segment,
                ],
                part.frames,
                self._photo_message(part.photo if part.next is None else part.next),
                part.frames * self.rate.denominator / self.rate.numerator,
            )  # fmt: skip
        except FfmpegError as exc:
            raise self._not_encoded(exc) from exc
        return segment

    def _music(self) -> str:
        """The music played once, as 48 kHz stereo PCM: what is repeated under the show."""
        music = self.show.music
        assert music is not None
        target = "music.wav"
        seconds = self.total * self.rate.denominator / self.rate.numerator
        message = tr("Diaporama « {name} » : musique").format(name=self.name)
        filters = f"asetpts=N/SR/TB,aresample={_SOUND_RATE},aformat=channel_layouts=stereo"
        try:
            self._run(
                [
                    *SOUND_INPUT, "-i", str(music.absolute()), "-map", "0:a:0", "-af", filters,
                    "-t", f"{seconds + 1:.3f}", "-c:a", "pcm_s16le", "-rf64", "auto", target,
                ],
                self.total * _SOUND_WEIGHT, message, seconds,
            )  # fmt: skip
        except FfmpegError as exc:
            raise self._music_unreadable(str(exc)) from exc
        written = self.folder / target
        if not written.is_file() or written.stat().st_size < _LEAST_SOUND_BYTES:
            raise self._music_unreadable(tr("aucun son dans le fichier"))
        return target

    def _join(self, names: list[str], music: str | None, target: Path) -> None:
        listing = "parts.txt"
        lines = "".join(f"file '{name}'\n" for name in names)
        (self.folder / listing).write_text(lines, encoding="utf-8", newline="\n")
        seconds = self.total * self.rate.denominator / self.rate.numerator
        arguments = ["-f", "concat", "-safe", "0", "-i", listing]
        sound: list[str] = ["-map", "0:v:0"]
        if music is not None:
            fade = min(_FADE_OUT_S, seconds)
            arguments += ["-stream_loop", "-1", "-i", music]
            sound += [
                "-filter_complex",
                f"[1:a:0]afade=t=out:st={seconds - fade:.6f}:d={fade:.6f}[a]",
                "-map",
                "[a]",
                "-c:a",
                "pcm_s16le",
            ]
        message = tr("Diaporama « {name} » : assemblage").format(name=self.name)
        try:
            self._run(
                [
                    *arguments, *sound, "-c:v", "copy", "-video_track_timescale",
                    str(self.timescale), "-t", f"{seconds:.6f}", str(target.absolute()),
                ],
                self.total * _JOIN_WEIGHT, message, seconds,
            )  # fmt: skip
        except FfmpegError as exc:
            raise self._not_encoded(exc) from exc
        (self.folder / listing).unlink(missing_ok=True)

    def _not_encoded(self, exc: FfmpegError) -> BackendError:
        return BackendError(
            tr("Diaporama « {name} » : ffmpeg n'a pas pu l'encoder : {error}").format(
                name=self.name, error=exc
            )
        )

    def _music_unreadable(self, error: str) -> BackendError:
        return BackendError(
            tr(
                "Diaporama « {name} » : la musique « {path} » ne peut pas être lue : {error}"
            ).format(name=self.name, path=self.show.music, error=error)
        )
