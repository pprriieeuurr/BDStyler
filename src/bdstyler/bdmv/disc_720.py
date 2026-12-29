"""A 720 disc (1280×720 progressive at 23.976, 50 or 59.94 pictures a second), EXPERIMENTAL and
never tried on a player: what ``bdmvkit`` 0.8.0 does not do for it, done here, and everything
that BDStyler knows about its 720 side in this one module.

``bdmvkit.Disc`` — the façade that :mod:`bdstyler.bdmv.bdmvkit_writer` fills for a 1080 disc — is
1080 only: it refuses a rate that is not in ``formats.FORMATS``, checks the buttons against
1920×1080, and makes the clips of its menus with ``encode.fit_filter`` / ``encode.video_args``,
which are 1080 too. The layers under it write a 720 disc, though: ``program.Program`` has a
``video`` ("1080" or "720"), ``nav.write_program`` declares the format it says in ``index.bdmv``,
the clip information files and the PlayLists (``formats.FORMATS_720``: video format 5, rates 1, 6
and 7), and ``igs.ig_stream`` places its buttons on the frame of ``size``. So a 720 disc is made
as follows, and only through names that ``bdmvkit`` documents (none of its private ones):

1. the writer fills a ``Disc`` as for any disc, but at the rate of :data:`FACADE_RATE` — the one
   rate of the façade that a 720 disc has too — and the clips of the movies come from
   :func:`~bdstyler.bdmv.bdmvkit_writer._clip_command`, which asks :func:`fit_filter` and
   :func:`video_args` for their picture and their coding;
2. :func:`write_disc` takes ``Disc.program()``, :func:`retarget` makes it a 720 program at the
   rate of the disc, the clips of the menus are made here (:func:`menu_command`, run by
   :func:`~bdstyler.encoders.ffmpeg.run_ffmpeg`, so that a cancellation stops them) and
   ``nav.write_program`` writes the folder. This is ``Disc.write`` step by step, and it runs in
   the same ``with`` as the writing of a 1080 disc (:mod:`bdstyler.bdmv.kept_selection`,
   :mod:`bdstyler.bdmv.stream_memory` and :mod:`bdstyler.bdmv.chapter_jumps` complete
   ``nav.Navigation``, which both ``Disc.write`` and ``nav.write_program`` make: so must this).

What is the same as in ``bdmvkit`` stays the same: :func:`video_args` is ``encode.video_args``
of a 23.976 disc (its x264 settings of a Blu-ray, High@4.1, 40 Mbit/s and a 30 Mbit buffer) with
a key picture every second, and :func:`menu_command` is ``encode.encode_menu``'s command with the
720 frame; tests/bdmv/test_disc_720.py compares both with the pinned library, and fails if the
library no longer has what this module relies on (:func:`missing`).

The clip of a menu with a video behind it is made as on a 1080 disc, at the 720 frame
(:mod:`bdstyler.bdmv.video_menu`, since 2.8.0): a video background that is not of one of them is
refused. The pop-up menus of its movies are not made here, nor by ``bdmvkit``
(:mod:`bdstyler.bdmv.popup`): one given to ``Disc.add_popup`` is refused too.

No Qt here.
"""

from __future__ import annotations

import dataclasses
import importlib
import inspect
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.encoders.ffmpeg import FfmpegError, find_ffmpeg, run_ffmpeg
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.i18n import tr
from bdstyler.models import VideoFormat
from bdstyler.tasks import BackendError, TaskContext

if TYPE_CHECKING:  # it imports this module
    from bdstyler.bdmv.video_menu import VideoMenus

__all__ = [
    "FACADE_RATE",
    "SUPPORTED_RATES",
    "VIDEO",
    "fit_filter",
    "ig_stream_of",
    "menu_command",
    "missing",
    "retarget",
    "unsupported",
    "video_args",
    "write_disc",
]

#: ``bdmvkit``'s name of the format (``Program.video``).
VIDEO = "720"
#: The one rate that ``Disc.add_title`` and ``Disc.add_menu`` accept (they know the 1080 table
#: only) and that a 720 disc has too: the writer gives them this one, then :func:`retarget`.
FACADE_RATE = (24000, 1001)
#: The rates of a 720 disc (``formats.FORMATS_720``: 23.976, 50, 59.94), pinned by a test: there
#: is no 24, and 25 and 29.97 go onto the disc at twice their rate, as 50 and 59.94.
SUPPORTED_RATES = frozenset({(24000, 1001), (50, 1), (60000, 1001)})

#: What this module takes from each module of ``bdmvkit`` it uses.
_REQUIRED = {
    "formats": (
        "FORMATS_720", "FRAMES", "video_codes", "MAX_VIDEO_BPS", "VBV_BUFFER", "VIDEO_PID",
        "AUDIO_PID", "PG_PID", "IG_PID", "PMT_PID",
    ),
    "igs": ("Button", "ig_stream", "patch_ig_stream_type"),
    "nav": ("Navigation", "write_program"),
    "program": ("Program",),
    "m2ts": ("stream_pids",),
    "encode": ("picture", "is_video", "media_seconds", "audio_args"),
}  # fmt: skip


def unsupported(plan: DiscPlan) -> list[str]:
    """What stops the plan of a 720 disc from being written: the rate (23.976, 50 or 59.94 only),
    a menu that is not 1280×720, a movie whose fields are kept, which a disc of progressive
    pictures has no use for (the plan never asks for them; a plan made by hand might). A movie
    whose video is copied is not refused here: the plan asks for the copy of a 1280×720 video only
    (:mod:`bdstyler.bdmv.copy_rules`), and the writer refuses a clip that does not hold to it
    when it examines it, then encodes the video instead, as for any disc.
    """
    problems: list[str] = []
    rate = (plan.frame_rate.numerator, plan.frame_rate.denominator)
    if rate not in SUPPORTED_RATES:
        problems.append(
            tr("cadence de {label} i/s non prise en charge (23.976, 50 ou 59.94 seulement)").format(
                label=plan.frame_rate.label
            )
        )
    problems.extend(
        tr("menu « {name} » en {width}×{height} : seul 1280×720 est géré").format(
            name=menu.name, width=menu.width, height=menu.height
        )
        for menu in plan.menus
        if (menu.width, menu.height) != plan.frame_size
    )
    for title in plan.titles:
        if title.field_coding is not None or title.fields_built:
            problems.append(
                tr("« {title} » : {message}").format(
                    title=title.name,
                    message=tr("le 1080i natif n'existe pas sur un disque 720p"),
                )
            )
    return problems


# --------------------------------------------------------------------------- #
# What the library must have
# --------------------------------------------------------------------------- #
def _library() -> SimpleNamespace:
    """The modules of ``bdmvkit`` that a 720 disc is made with, imported on demand."""
    names: dict[str, Any] = {}
    for name in _REQUIRED:
        try:
            names[name] = importlib.import_module(f"bdmvkit.{name}")
        except ImportError as exc:
            raise BackendError(_cannot(f"bdmvkit.{name}")) from exc
    return SimpleNamespace(**names)


def _cannot(lacking: str) -> str:
    return tr(
        "La bibliothèque « bdmvkit » installée ne sait pas écrire un disque 720p : "
        "il lui manque {lacking}."
    ).format(lacking=lacking)


def missing(library: Any = None) -> list[str]:
    """What the installed ``bdmvkit`` lacks for a 720 disc, as short English lines (empty: it has
    all that this module relies on); ``library`` stands in for the installed one in tests.
    """
    lib = _library() if library is None else library
    lacking = [
        f"{name}.{attribute}"
        for name, attributes in _REQUIRED.items()
        for attribute in attributes
        if not hasattr(getattr(lib, name), attribute)
    ]
    if lacking:
        return lacking  # what is checked next would only add noise
    found: list[str] = []
    if "video" not in {field.name for field in dataclasses.fields(lib.program.Program)}:
        found.append("program.Program.video")
    for function, parameter in ((lib.igs.ig_stream, "size"), (lib.nav.write_program, "move")):
        if parameter not in inspect.signature(function).parameters:
            found.append(f"{function.__module__}.{function.__name__}({parameter}=)")
    frames = lib.formats.FRAMES
    if VIDEO not in frames or set(lib.formats.FORMATS_720) != SUPPORTED_RATES:
        found.append("formats.FRAMES['720'] / formats.FORMATS_720")
    return found


# --------------------------------------------------------------------------- #
# The picture and its coding
# --------------------------------------------------------------------------- #
def fit_filter(formats: Any, fps: tuple[int, int]) -> str:
    """The picture fitted into the 1280×720 frame, square pixels, at ``fps``: what
    ``bdmvkit.encode.fit_filter`` does for 1920×1080 (the frame is ``formats.FRAMES['720']``).
    """
    width, height = formats.FRAMES[VIDEO]
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps[0]}/{fps[1]}"
    )


def _check_rate(formats: Any, fps: tuple[int, int]) -> None:
    if tuple(fps) not in formats.FORMATS_720:
        label = f"{fps[0] / fps[1]:.3f}".rstrip("0").rstrip(".")
        raise BackendError(
            tr("cadence de {label} i/s non prise en charge sur un disque 720p").format(label=label)
        )


def video_args(
    formats: Any,
    fps: tuple[int, int],
    max_bps: int,
    fast: bool,
    keys: Sequence[float],
    bitrate: int | None = None,
) -> list[str]:
    """The x264 options of the video of a 720 disc at ``fps``: those of
    ``bdmvkit.encode.video_args`` of a 23.976 disc (progressive, no picture declared interlaced:
    only the 1080i rates have that), with at most a second between key pictures as it does —
    ``keyint`` is the rate rounded — and the rate ``fps``. ``keys``: the times of the chapters;
    ``bitrate``: the average rate of a video fitted to the disc, else constant quality.
    """
    _check_rate(formats, fps)
    if bitrate is not None and not 0 < bitrate <= max_bps:
        raise BackendError(
            tr("un débit vidéo de {rate} bit/s est hors de 1 à {limit} bit/s").format(
                rate=bitrate, limit=max_bps
            )
        )
    x264 = (
        "bluray-compat=1:slices=4:aud=1:nal-hrd=vbr:"
        f"keyint={round(fps[0] / fps[1])}:min-keyint=1:force-cfr=1"
    )
    rate = ["-b:v", str(int(bitrate))] if bitrate else ["-crf", "24" if fast else "19"]
    args = [
        "-c:v", "libx264", "-preset", "ultrafast" if fast else "medium",
        *rate, "-profile:v", "high", "-level", "4.1",
        "-maxrate", str(max_bps), "-bufsize", str(formats.VBV_BUFFER), "-x264-params", x264,
        "-r", f"{fps[0]}/{fps[1]}", "-pix_fmt", "yuv420p", "-aspect", "16:9",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-forced-idr", "1",
    ]  # fmt: skip
    if keys:
        args += ["-force_key_frames", ",".join(f"{time:.6f}" for time in sorted(keys))]
    return args


def menu_command(
    library: Any,
    ffmpeg: str,
    background: str,
    sup: str,
    out: str,
    fps: tuple[int, int],
    seconds: float,
    *,
    fast: bool,
    music: str | None = None,
    keys: Sequence[float] = (),
) -> list[str]:
    """The command that makes the clip of a menu of a 720 disc: ``bdmvkit.encode.encode_menu``'s
    for a picture (a video behind a menu is made by :mod:`bdstyler.bdmv.video_menu`), at the 720
    frame. The picture ``background``
    held for ``seconds``, the IG stream ``sup`` as its buttons, and with ``music`` that sound
    file (AC-3 stereo, padded with silence to the length of the clip).
    """
    formats = library.formats
    picture = ["-loop", "1", "-framerate", f"{fps[0]}/{fps[1]}", "-t", f"{seconds:.3f}"]
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y"]
    command += [*picture, "-i", background, "-f", "sup", "-i", sup]
    # BDStyler's addition to bdmvkit's command: the music is read in the formats of sounds only
    command += [*SOUND_INPUT, "-i", music] if music else []
    graph = f"[0:v]{fit_filter(formats, fps)},format=yuv420p[v]"
    maps = ["-map", "[v]", "-map", "1:0"]
    ids = ["-streamid", f"0:{formats.VIDEO_PID}", "-streamid", f"1:{formats.IG_PID}"]
    sound: list[str] = []
    if music:
        graph += ";[2:a:0]apad[a]"
        maps += ["-map", "[a]"]
        ids += ["-streamid", f"2:{formats.AUDIO_PID}"]
        sound = library.encode.audio_args("ac3", 2)
    stops = [time for time in keys if time and time > 0]
    video = video_args(formats, fps, formats.MAX_VIDEO_BPS, fast, stops)
    command += ["-filter_complex", graph, *maps, *video, *sound, "-c:s", "copy", *ids]
    command += [
        "-t", f"{seconds:.3f}", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
        "-mpegts_pmt_start_pid", str(formats.PMT_PID), out,
    ]  # fmt: skip
    return command


# --------------------------------------------------------------------------- #
# The disc
# --------------------------------------------------------------------------- #
def retarget(program: Any, fps: tuple[int, int]) -> None:
    """Makes ``program`` (``bdmvkit.program.Program``, from a ``Disc`` filled at
    :data:`FACADE_RATE`) a 720 program at ``fps``: its format, its rate and that of every movie
    and menu, which is what ``nav.write_program`` writes into the files of the disc.
    """
    program.video = VIDEO
    program.fps = fps
    for item in (*program.titles, *program.menus):
        item.fps = fps


def write_disc(
    disc: Any,
    plan: DiscPlan,
    out_dir: Path,
    *,
    draft: bool,
    work_dir: Path,
    context: TaskContext,
    message: str,
    videos: VideoMenus | None = None,
) -> None:
    """Writes the folder of ``disc`` (a ``bdmvkit.Disc`` filled for ``plan``) into ``out_dir``,
    moving the clips into it: ``Disc.write`` for a 1080 disc — exactly its call: no play-all, the
    menus of a draft encoded fast —, :func:`write_720` for a 720 one. ``work_dir``: where the
    files that a step needs for a while go; ``message``: what the progress says while the menus
    are made; ``videos``: the menus with a video behind them, whose clips they make.
    """
    if plan.video_format is not VideoFormat.HD_720:
        if videos:
            videos.attach(disc, draft=draft, context=context)
        disc.write(str(out_dir), move=True, play_all=False, fast=draft)
        return
    write_720(
        disc, plan, out_dir, draft=draft, work_dir=work_dir, context=context, message=message,
        videos=videos,
    )  # fmt: skip


def write_720(
    disc: Any,
    plan: DiscPlan,
    out_dir: Path,
    *,
    draft: bool,
    work_dir: Path,
    context: TaskContext,
    message: str,
    videos: VideoMenus | None = None,
) -> None:
    """``Disc.write`` for a 720 disc, step by step (see the module): the checks, the program made
    a 720 one, the clip of each menu with its IG stream on the 1280×720 frame, then the folder.
    """
    library = _library()
    if lacking := missing(library):
        raise BackendError(_cannot(", ".join(lacking)))
    if disc.popups:
        raise BackendError(tr("le menu pop-up de bdmvkit n'est pas géré sur un disque 720p"))
    names = {menu.slug: menu.name for menu in plan.menus}
    for menu in disc.menus:
        of_videos = videos is not None and menu.id in videos
        if not of_videos and library.encode.is_video(menu.background):
            raise BackendError(
                tr(
                    "menu « {menu} » : un fond animé n'est pas encore géré sur un disque 720p"
                ).format(menu=names.get(menu.id, menu.id))
            )
    fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
    _check_rate(library.formats, fps)
    disc.program(play_all=False).check()  # before any file is read, as Disc.write does
    program = disc.program(play_all=False, probe=True)
    retarget(program, fps)
    for number, title in enumerate(disc.titles, 1):
        _check_streams(library, number, title)
    navigation = library.nav.Navigation(program)
    streams = out_dir / "BDMV" / "STREAM"
    streams.mkdir(parents=True, exist_ok=True)
    ffmpeg = find_ffmpeg()
    for position, (menu, planned) in enumerate(zip(disc.menus, program.menus, strict=True)):
        number = len(disc.titles) + position + 1
        planned.clip = str(streams / f"{number:05d}.m2ts")
        start, end = position / len(disc.menus), (position + 1) / len(disc.menus)
        if videos is not None and menu.id in videos:
            videos.make(
                library, navigation, menu, planned, fps,
                frame=library.formats.FRAMES[VIDEO],
                code=library.formats.video_codes(fps, VIDEO)[1],
                video_args=partial(video_args, library.formats), draft=draft, number=number,
                context=context, start=start, end=end,
            )  # fmt: skip
            continue
        _menu_clip(
            library, navigation, menu, planned, fps, ffmpeg=ffmpeg, draft=draft,
            work_dir=work_dir, context=context, number=number,
            name=names.get(menu.id, menu.id),
            on_fraction=context.window(start, end, message),
        )  # fmt: skip
    library.nav.write_program(program, str(out_dir), move=True)


def _check_streams(library: Any, number: int, title: Any) -> None:
    """The sound and subtitle tracks of a movie must be in its clip, with the PIDs that the
    PlayList gives them (``Disc.write`` checks the same).
    """
    pids = library.m2ts.stream_pids(title.clip)
    formats = library.formats
    for track in range(len(title.audio)):
        if formats.AUDIO_PID + track not in pids:
            raise BackendError(
                tr(
                    "film {number} : la piste de son {track} manque dans {clip} (aucun flux "
                    "de PID {pid})"
                ).format(
                    number=number,
                    track=track + 1,
                    clip=title.clip,
                    pid=hex(formats.AUDIO_PID + track),
                )
            )
    for track in range(len(title.subtitles)):
        if formats.PG_PID + track not in pids:
            raise BackendError(
                tr(
                    "film {number} : la piste de sous-titres {track} manque dans {clip} "
                    "(aucun flux de PID {pid})"
                ).format(
                    number=number, track=track + 1, clip=title.clip, pid=hex(formats.PG_PID + track)
                )
            )


def _buttons(
    library: Any, navigation: Any, menu: Any, planned: Any, name: str, frame: tuple[int, int]
) -> list[Any]:
    """The buttons of ``menu`` as ``igs.Button``: their pictures read, their commands those of the
    navigation (``Disc.write`` does the same, but checks the buttons against 1920×1080 only: here,
    against ``frame``).
    """
    frame_width, frame_height = frame
    found = []
    for button, program_button in zip(menu.buttons, planned.buttons, strict=True):
        width, height, selected = library.encode.picture(button.selected)
        if (
            button.x < 0
            or button.y < 0
            or button.x + width > frame_width
            or button.y + height > frame_height
        ):
            raise BackendError(
                tr(
                    "menu « {menu} » : le bouton « {button} » ({width}×{height} en {x}, {y}) "
                    "n'est pas dans le cadre de {frame_width}×{frame_height}"
                ).format(
                    menu=name, button=button.id, width=width, height=height, x=button.x,
                    y=button.y, frame_width=frame_width, frame_height=frame_height,
                )
            )  # fmt: skip
        size = (width, height)
        activated = library.encode.picture(button.activated, size)[2] if button.activated else None
        normal = library.encode.picture(button.normal, size)[2] if button.normal else None
        commands = navigation.button(program_button) if button.action else []
        found.append(
            library.igs.Button(
                button.id, button.x, button.y, width, height, selected, activated, normal,
                commands, dict(button.nav), button.auto,
            )
        )  # fmt: skip
    return found


def ig_stream_of(
    library: Any,
    navigation: Any,
    menu: Any,
    planned: Any,
    name: str,
    *,
    code: int,
    frame: tuple[int, int],
) -> bytes:
    """The IG stream of the buttons of ``menu`` (``bdmvkit``'s ``Disc.menus``, its program
    ``planned``), on a frame of ``frame`` pixels at the rate of code ``code``; ``name``: that of
    the menu, for the messages.
    """
    stream: bytes = library.igs.ig_stream(
        _buttons(library, navigation, menu, planned, name, frame),
        code,
        default=menu.default,
        follow_selection=navigation.follows_selection(menu.id),
        size=frame,
    )
    return stream


def _seconds(library: Any, menu: Any) -> float:
    """How long the clip of ``menu`` lasts: what it says, else its music, else a second."""
    if menu.seconds is not None:
        return float(menu.seconds)
    return float(library.encode.media_seconds(menu.music)) if menu.music else 1.0


def _menu_clip(
    library: Any,
    navigation: Any,
    menu: Any,
    planned: Any,
    fps: tuple[int, int],
    *,
    ffmpeg: str,
    draft: bool,
    work_dir: Path,
    context: TaskContext,
    number: int,
    name: str,
    on_fraction: Callable[[float], None],
) -> None:
    """The clip ``planned.clip`` of ``menu``: its buttons as an IG stream on the 1280×720 frame,
    muxed with its picture (and its music), the stream type of the IG stream corrected.
    """
    formats = library.formats
    stream = ig_stream_of(
        library, navigation, menu, planned, name,
        code=formats.video_codes(fps, VIDEO)[1], frame=formats.FRAMES[VIDEO],
    )  # fmt: skip
    sup = work_dir / f"menu{number:02d}.sup"
    sup.write_bytes(stream)
    seconds = _seconds(library, menu)
    keys = [menu.loop_point] if menu.loop_point else []
    command = menu_command(
        library, ffmpeg, menu.background, str(sup), planned.clip, fps, seconds,
        fast=draft, music=menu.music, keys=keys,
    )  # fmt: skip
    clip = Path(planned.clip)
    try:
        run_ffmpeg(command, duration_s=seconds, on_fraction=on_fraction, cancel=context.cancel)
    except FfmpegError as exc:
        clip.unlink(missing_ok=True)
        raise BackendError(
            tr("Encodage du menu « {menu} » impossible — {error}").format(menu=name, error=exc)
        ) from exc
    except BaseException:
        clip.unlink(missing_ok=True)  # partial clip of a canceled encoding
        raise
    finally:
        sup.unlink(missing_ok=True)
    library.igs.patch_ig_stream_type(planned.clip)
