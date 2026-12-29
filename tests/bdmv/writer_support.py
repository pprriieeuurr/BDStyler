"""What the tests of the writer share: a simulated ``bdmvkit`` (a ``Disc`` that records its calls
and "writes" a folder), a simulated analysis of the sources, and the plan of the sample project
with its images. ``tests/bdmv/conftest.py`` makes ``fake_kit`` and ``prepared`` fixtures of the
whole folder.
"""

from __future__ import annotations

import dataclasses
import shutil
import struct
import sys
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, ClassVar

import pytest

from bdstyler.bdmv import bdmvkit_writer, writer_loudness
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _clip_command, _ClipJob, _ClipSubtitle
from bdstyler.bdmv.plan import AudioPlan, DiscPlan, TitlePlan, compile_project
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import PictureDelay
from bdstyler.encoders.loudness import Loudness
from bdstyler.models import (
    FPS_50,
    AudioStreamInfo,
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    TrackSelection,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.tasks import OperationCancelled

BuildClip = Callable[..., Path]


# --------------------------------------------------------------------------- #
# Simulated bdmvkit
# --------------------------------------------------------------------------- #
class FakeBdmvError(Exception):
    pass


@dataclasses.dataclass
class FakeAudioTrack:
    source: str | None = None
    codec: str = "ac3"
    channels: int = 2
    stream: int = 0
    bitrate: int | None = None


@dataclasses.dataclass
class FakeMenuButton:
    id: str
    x: int
    y: int
    selected: str
    activated: str | None = None
    normal: str | None = None
    action: str | None = None
    nav: dict[str, str] = dataclasses.field(default_factory=dict)
    auto: bool = False
    audio: int | None = None
    subtitle: int | None = None
    override: str | None = None


class FakeDisc:
    """Records the calls; ``write`` "moves" the clips as the real one does."""

    instances: ClassVar[list[FakeDisc]] = []
    fail_on_write: ClassVar[bool] = False
    template: ClassVar[Path]
    remembering: ClassVar[bool] = False  # inside the completion of bdmvkit's navigation
    keeping: ClassVar[bool] = False  # inside the other one (the selection of the menus)
    chaptering: ClassVar[bool] = False  # inside the way to the chapters, within remembering

    def __init__(self, first_play: str | None = None, title_key: str | None = None) -> None:
        self.first_play, self.title_key = first_play, title_key
        self.titles: list[dict[str, Any]] = []
        self.menus: list[dict[str, Any]] = []
        self.write_call: dict[str, Any] | None = None
        self.written_remembering = False
        self.written_keeping = False
        self.written_chaptering = False
        FakeDisc.instances.append(self)

    def add_title(self, clip: str, **kwargs: Any) -> int:
        self.titles.append({"clip": clip, **kwargs})
        return len(self.titles)

    def add_menu(self, menu_id: str, background: str, buttons: list[Any], **kwargs: Any) -> None:
        self.menus.append({"id": menu_id, "background": background, "buttons": buttons, **kwargs})

    def write(self, out_dir: str, **kwargs: Any) -> dict[str, int]:
        self.write_call = {"out_dir": out_dir, **kwargs}
        self.written_remembering = FakeDisc.remembering
        self.written_keeping = FakeDisc.keeping
        self.written_chaptering = FakeDisc.chaptering
        if FakeDisc.fail_on_write:
            raise FakeBdmvError("un flux est introuvable")
        stream = Path(out_dir) / "BDMV" / "STREAM"
        stream.mkdir(parents=True, exist_ok=True)
        for number, title in enumerate(self.titles, 1):
            shutil.move(title["clip"], stream / f"{number:05d}.m2ts")
        for number, _ in enumerate(self.menus, len(self.titles) + 1):
            shutil.copy(FakeDisc.template, stream / f"{number:05d}.m2ts")
        (Path(out_dir) / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        return {"titles": len(self.titles), "menus": len(self.menus)}


def media(
    source: Path,
    *,
    seconds: float = 1800.0,
    video_seconds: float | None = None,
    audio: Sequence[int | AudioStreamInfo] = (1, 2),
    video: int | None = 0,
    pgs: Sequence[int] = (),
) -> MediaInfo:
    """Simulated analysis: by default one video (stream 0) and two audio streams (index 1 and 2),
    or the ``AudioStreamInfo`` that ``audio`` gives; ``pgs``: indexes of PGS subtitle streams.
    """
    return MediaInfo(
        path=source,
        duration_ms=round(seconds * 1000),
        video=(
            VideoStreamInfo(
                index=video,
                duration_ms=round(video_seconds * 1000) if video_seconds is not None else None,
            )
            if video is not None
            else None
        ),
        audio=[
            index if isinstance(index, AudioStreamInfo) else AudioStreamInfo(index=index)
            for index in audio
        ],
        subtitles=[SubtitleStreamInfo(index=index, codec="hdmv_pgs_subtitle") for index in pgs],
    )


def sup_segment(kind: int, pts: int, payload: bytes = b"") -> bytes:
    return b"PG" + struct.pack(">IIBH", pts, pts, kind, len(payload)) + payload


#: A PGS track as ffmpeg extracts it from a Matroska file: one empty composition at 2 s, its three
#: segments at the same instant.
PGS_OF_THE_SOURCE = (
    sup_segment(0x16, 180_000, struct.pack(">HHBHBBBB", 1920, 1080, 0x10, 0, 0x80, 0, 0, 0))
    + sup_segment(0x17, 180_000, b"\x00")
    + sup_segment(0x80, 180_000)
)


def option(command: Sequence[str], name: str) -> str:
    """Value of the ``name`` option in a command line."""
    return command[list(command).index(name) + 1]


@pytest.fixture
def fake_kit(monkeypatch: pytest.MonkeyPatch, build_m2ts: BuildClip) -> SimpleNamespace:
    """Installs fake ``bdmvkit`` (+ ``encode``, ``formats``), ffmpeg, ffprobe and analysis."""
    FakeDisc.instances = []
    FakeDisc.fail_on_write = False
    FakeDisc.template = build_m2ts("template.m2ts", packets=200)  # ATS "the ffmpeg way", to fix
    state = SimpleNamespace(
        encodes=[],
        media={"film.mkv": media(Path("film.mkv"), seconds=1800.0), "bonus.mkv": None},
        ffmpeg_error=None,
        copied_video=b"",  # packets of the video stream that a copy (-c:v copy) carries
        #: …and what the same copy made with the parameter sets repeated (``-bsf:v``) carries
        #: instead, if it is not the same
        repeated_video=None,
        copy_error=None,
        #: The error of the copy made with the sets repeated, which the first copy does not have
        repeat_error=None,
        extractions=[],  # commands that extract the PGS tracks of a source
        extracted=PGS_OF_THE_SOURCE,  # what ffmpeg finds in each of them
        extraction_error=None,
        rotations={},  # by file name: the rotation that the file asks its players for
        decoded={},  # by file name: what a music decodes to (s), when its header says else
    )

    def run_ffmpeg(
        command: list[str],
        *,
        duration_s: float,
        on_fraction: Callable[[float], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> None:
        if "sup" in command:  # extraction of the PGS tracks of a source: one file per track
            state.extractions.append(command)
            if state.extraction_error is not None:
                raise FfmpegError(state.extraction_error)
            for k, argument in enumerate(command):
                if argument == "sup":
                    Path(command[k + 1]).write_bytes(state.extracted)
            return
        out = Path(command[-1])
        state.encodes.append({"command": command, "out": out, "duration_s": duration_s})
        shutil.copy(FakeDisc.template, out)  # the clip exists from the start of the encoding
        copy = "-c:v" in command and option(command, "-c:v") == "copy"
        repeated = copy and "-bsf:v" in command
        if copy:
            video = (
                state.repeated_video if repeated and state.repeated_video else state.copied_video
            )
            with out.open("ab") as clip:
                clip.write(video)
        if state.ffmpeg_error is not None:
            raise FfmpegError(state.ffmpeg_error)
        if repeated and state.repeat_error is not None:
            raise FfmpegError(state.repeat_error)
        if copy and not repeated and state.copy_error is not None:
            raise FfmpegError(state.copy_error)
        if on_fraction is not None:
            on_fraction(0.5)  # a cancellation point, like ffmpeg's real progress report
            on_fraction(1.0)

    def probe(self: BdmvkitWriter, source: Path) -> MediaInfo:
        info = state.media.get(source.name)
        return info if info is not None else media(source, seconds=600.0)

    def rotation(self: BdmvkitWriter, source: Path, stream: int) -> int:
        return state.rotations.get(source.name, 0)

    def decoded(self: BdmvkitWriter, music: Path, header_s: float, context: object) -> float:
        return state.decoded.get(music.name, header_s)

    kit = ModuleType("bdmvkit")
    kit.Disc = FakeDisc  # type: ignore[attr-defined]
    kit.MenuButton = FakeMenuButton  # type: ignore[attr-defined]
    kit.BdmvError = FakeBdmvError  # type: ignore[attr-defined]
    encode = ModuleType("bdmvkit.encode")
    encode.fit_filter = lambda fps: f"fit={fps[0]}/{fps[1]}"  # type: ignore[attr-defined]
    encode.video_args = lambda fps, max_bps, fast=False, keys=(), bitrate=None: [  # type: ignore[attr-defined]
        "-c:v", "x264", "-preset", "ultrafast" if fast else "medium",
        *(["-b:v", str(bitrate)] if bitrate else ["-crf", "24" if fast else "19"]),
        "-maxrate", str(max_bps), "-keys", ",".join(f"{time:g}" for time in keys),
    ]  # fmt: skip
    encode.audio_args = lambda codec="ac3", channels=2, k=0, bitrate=None: [  # type: ignore[attr-defined]
        f"-c:a:{k}", codec, *([f"-b:a:{k}", str(bitrate)] if bitrate else []),
        f"-ac:a:{k}", str(channels),
    ]  # fmt: skip
    formats = ModuleType("bdmvkit.formats")
    formats.VIDEO_PID, formats.AUDIO_PID, formats.PMT_PID = 0x1011, 0x1100, 0x0100  # type: ignore[attr-defined]
    formats.MAX_VIDEO_BPS = 40_000_000  # type: ignore[attr-defined]
    formats.PG_PID = 0x1200  # type: ignore[attr-defined]

    @contextmanager
    def remembered_streams(disc_dir: Path) -> Iterator[None]:
        """The real one completes bdmvkit's navigation (test_stream_memory.py)."""
        FakeDisc.remembering = True
        try:
            yield
        finally:
            FakeDisc.remembering = False

    @contextmanager
    def kept_selection() -> Iterator[None]:
        """The real one completes bdmvkit's navigation (test_kept_selection.py)."""
        FakeDisc.keeping = True
        try:
            yield
        finally:
            FakeDisc.keeping = False

    @contextmanager
    def chapters_in_their_title() -> Iterator[None]:
        """The real one completes what remembered_streams writes (test_chapter_jumps.py)."""
        assert FakeDisc.remembering
        FakeDisc.chaptering = True
        try:
            yield
        finally:
            FakeDisc.chaptering = False

    monkeypatch.setitem(sys.modules, "bdmvkit", kit)
    monkeypatch.setitem(sys.modules, "bdmvkit.encode", encode)
    monkeypatch.setitem(sys.modules, "bdmvkit.formats", formats)
    monkeypatch.setattr(bdmvkit_writer, "remembered_streams", remembered_streams)
    monkeypatch.setattr(bdmvkit_writer, "kept_selection", kept_selection)
    # the real one completes bdmvkit's reading of the clips (test_program_map.py)
    monkeypatch.setattr(bdmvkit_writer, "whole_program_maps", nullcontext)
    monkeypatch.setattr(bdmvkit_writer, "chapters_in_their_title", chapters_in_their_title)
    monkeypatch.setattr(shutil, "which", lambda name, *args, **kwargs: f"/fake/{name}")
    monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", run_ffmpeg)
    monkeypatch.setattr(BdmvkitWriter, "_probe", probe)
    monkeypatch.setattr(BdmvkitWriter, "_probe_sound", probe)
    monkeypatch.setattr(BdmvkitWriter, "_probe_delay", lambda self, source, streams: PictureDelay())
    monkeypatch.setattr(BdmvkitWriter, "_rotation", rotation)
    monkeypatch.setattr(BdmvkitWriter, "_decoded_length", decoded)
    return state


@dataclasses.dataclass
class Prepared:
    project: Project
    plan: DiscPlan
    assets: Path
    out: Path


@pytest.fixture
def prepared(tmp_path: Path, sample_project: Project) -> Prepared:
    """Plan of the sample project, with real (empty) sources and fake images."""
    folder = tmp_path / "media"
    folder.mkdir()
    for title in sample_project.titles:
        source = folder / f"{title.name.lower()}.mkv"
        source.write_bytes(b"x")
        title.source_path = source
    sample_project.titles[0].audio_tracks = [TrackSelection(stream_index=2, language="eng")]
    plan = compile_project(sample_project)
    assets = tmp_path / "assets"
    for menu in plan.menus:
        names = [menu.background]
        for button in menu.buttons:
            names += [button.images.normal, button.images.selected, button.images.activated]
        for name in names:
            (assets / name).parent.mkdir(parents=True, exist_ok=True)
            (assets / name).write_bytes(b"png")
    return Prepared(sample_project, plan, assets, tmp_path / "disc")


#: What the simulated meter reads of a sound by default: it takes a gain of 11.24 dB to bring it to
#: the loudness of the disc (-23 LUFS), and its peak leaves 20 dB of room.
QUIET = Loudness(integrated=-34.24, true_peak=-20.0, lra=5.0)


@dataclasses.dataclass(frozen=True)
class Measured:
    """One measure that the writer asked for."""

    source: Path
    stream: int | None
    channels: int
    duration_s: float | None
    ffmpeg: str | None = None
    cancel: Callable[[], bool] | None = None
    sound: bool = False


class FakeLoudness:
    """Stands in for the meter of the measure phase (``writer_loudness.measure_loudness``): records
    each measure, reports its progress as ffmpeg's, stops when it is told to, and answers what
    ``answers`` says of the sound — keyed by ``(file name, stream)``, else by the file name, else
    ``default`` — or raises it, if it is an exception.
    """

    def __init__(self) -> None:
        self.calls: list[Measured] = []
        self.default: Loudness | Exception = QUIET
        self.answers: dict[Any, Loudness | Exception] = {}
        #: Called with each measure once it is made (before its answer): a user who cancels then.
        self.after: Callable[[Measured], None] | None = None

    def __call__(
        self,
        source: Path,
        *,
        stream: int | None,
        channels: int,
        duration_s: float | None,
        ffmpeg: str | None = None,
        on_fraction: Callable[[float], None] | None = None,
        cancel: Callable[[], bool] | None = None,
        sound: bool = False,
    ) -> Loudness:
        call = Measured(source, stream, channels, duration_s, ffmpeg, cancel, sound)
        self.calls.append(call)
        if cancel is not None and cancel():
            raise OperationCancelled
        if on_fraction is not None:
            on_fraction(0.5)
            on_fraction(1.0)
        if self.after is not None:
            self.after(call)
        answer = self.answers.get(
            (source.name, stream), self.answers.get(source.name, self.default)
        )
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def fake_loudness(monkeypatch: pytest.MonkeyPatch) -> FakeLoudness:
    """The meter of the writer, simulated: no ffmpeg runs to measure a sound."""
    meter = FakeLoudness()
    monkeypatch.setattr(writer_loudness, "measure_loudness", meter)
    return meter


def real_clip_command(
    tracks: Sequence[Any],
    *,
    draft: bool = False,
    subtitles: tuple[_ClipSubtitle, ...] = (),
    video_bps: int | None = None,
    high: bool = False,
    audio: Sequence[AudioPlan] = (),
    fps: tuple[int, int] = (24000, 1001),
    video_format: VideoFormat = VideoFormat.HD_1080,
) -> list[str]:
    """The command of the writer for a clip of 59.5 s with ``tracks`` (``_ClipTrack``), made with
    the real ``bdmvkit.encode`` and ``bdmvkit.formats`` (the test is skipped without them).
    ``audio``: the sound of its title in the plan, which the peak rate of the picture follows.
    """
    encode = pytest.importorskip("bdmvkit.encode")
    formats = pytest.importorskip("bdmvkit.formats")
    title = TitlePlan(
        number=1, source_id="t", name="Film", source=Path("film.mkv"),
        chapters=(0.0, 600.0), audio=tuple(audio),
    )  # fmt: skip
    job = _ClipJob(
        title=title, video_stream=0, tracks=tuple(tracks), duration_s=59.5, subtitles=subtitles,
        video_bps=video_bps,
    )  # fmt: skip
    return _clip_command(
        encode, formats, "ffmpeg", job, Path("out.m2ts"), fps=fps, draft=draft, high=high,
        video_format=video_format,
    )  # fmt: skip


#: One picture at 23.976 fps, in PTS ticks.
FRAME = 90_000 * 1001 / 24_000


def copied_video(
    avc: SimpleNamespace,
    folder: Path,
    *,
    seconds: int = 4,
    slices: int = 4,
    idr: bool = True,
    sps: bytes | None = None,
    open_gop: bool = False,
    repeat_headers: bool = False,
    name: str = "copied-video.m2ts",
) -> bytes:
    """Packets of the video stream that a copy carries, as ffmpeg muxes them: a key picture each
    second (an IDR picture with the SPS — ``sps``, a Blu-ray one by default —, unless ``idr`` is
    false), P pictures between. ``open_gop``: the key pictures after the first are I pictures that
    are not IDR pictures and say by a recovery point SEI message that decoding can start there; the
    parameter sets are with them only if ``repeat_headers`` (what x264 writes into a Matroska or
    MP4 file for its IDR pictures only, and into a transport stream for every key picture).
    """
    units = []
    for number in range(24 * seconds):
        key = number % 24 == 0
        opening = key and open_gop and number > 0
        parameters = (sps if sps is not None else avc.Sps().nal()) if key else None
        if opening and not repeat_headers:
            parameters = None
        unit = avc.access_unit(
            "I" if key else "P",
            idr=key and idr and not opening,
            slices=slices,
            sps=parameters,
            recovery=opening,
        )
        units.append((unit, 126_000 + round(number * FRAME), key))
    return bytes(avc.clip(folder / name, units).read_bytes())


def with_sound(prepared: Prepared, *tracks: AudioPlan) -> DiscPlan:
    """The plan of ``prepared`` with ``tracks`` as the sound of its first movie."""
    film, bonus = prepared.plan.titles
    return dataclasses.replace(
        prepared.plan, titles=(dataclasses.replace(film, audio=tracks), bonus)
    )


def sized(plan: DiscPlan, sound: tuple[AudioPlan, ...], *durations: float) -> DiscPlan:
    """``plan`` with each movie as long as the matching duration, and ``sound`` as its audio."""
    titles = tuple(
        dataclasses.replace(title, duration_s=seconds, audio=sound, subtitles=())
        for title, seconds in zip(plan.titles, durations, strict=True)
    )
    return dataclasses.replace(plan, titles=titles)


def work_dirs(out: Path) -> list[Path]:
    return [path for path in out.iterdir() if path.name.startswith(".bdstyler-work")]


def disc_720_of(plan: DiscPlan, **changes: Any) -> DiscPlan:
    """What the plan layer makes of a 720 project: its format, 50 pictures a second, its menus at
    1280×720; ``changes`` replace any of that.
    """
    made: dict[str, Any] = {
        "video_format": VideoFormat.HD_720,
        "frame_rate": FPS_50,
        "menus": tuple(dataclasses.replace(menu, width=1280, height=720) for menu in plan.menus),
    }
    return dataclasses.replace(plan, **(made | changes))
