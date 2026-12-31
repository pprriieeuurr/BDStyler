"""A menu with a video behind it (since 2.8.0), EXPERIMENTAL and never tried on a player: its clip
is made here, for a 1080 disc as for a 720 one.

``bdmvkit`` 0.8.0 fits a video into the frame as it fits a picture, and lays nothing over it: the
texts and the shapes of the menu would be lost. The clip is made of:

* the video, fitted into the frame as the background of the menu says (covering it, its edges cut,
  by default) over the background color, which shows around it and through its transparent parts;
* over it, the transparent picture of the menu (its elements and the pictures of the videos in its
  buttons, :mod:`bdstyler.gui.menu_raster`);
* the IG stream of its buttons;
* the music of the menu as its only sound: that of the video is never used.

The video track is coded as any of the disc, at constant quality, at most at
:attr:`~bdstyler.bdmv.plan.MenuPlan.video_max_bps` (and never above what the disc takes).

A video shorter than the clip is played again and again. ``-stream_loop`` on the file itself hangs
or freezes on real files (H.264 and HEVC transport streams, AVI and WMV with B-frames hang, an
MPEG-2 stream freezes where it starts again): one period of it is first made, through the same
filters, into a clean intermediate (H.264 without B-frames) which loops exactly. A video at least
as long as the clip is read as it is.

``bdmvkit.Disc.write``, which writes a 1080 disc, makes the clip of each menu with its method
``_encode_menu``: on the disc being written, the video menus take its place
(:meth:`VideoMenus.attach`). A 720 disc is written step by step (:mod:`bdstyler.bdmv.disc_720`),
which asks here for them.

No Qt here.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from bdstyler.bdmv import disc_720
from bdstyler.bdmv.clip_layout import SERVICE_NAME
from bdstyler.bdmv.plan import MenuPlan
from bdstyler.encoders.ffmpeg import FfmpegError, find_ffmpeg, run_ffmpeg
from bdstyler.encoders.tools import SOUND_INPUT, VIDEO_INPUT
from bdstyler.i18n import tr
from bdstyler.models import FitMode
from bdstyler.tasks import BackendError, TaskContext

__all__ = ["VideoMenus", "background_graph", "check_disc", "clip_command", "period_command"]

#: Quality (x264 CRF) of the intermediate that loops: well above that of the disc.
_PERIOD_CRF = 16
#: The colors of the video of a disc (those of ``bdmvkit.encode.video_args``), which the
#: intermediate is given too: ffmpeg then converts into them once, not again in the second pass.
_COLORS = ("-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709")


# --------------------------------------------------------------------------- #
# The commands
# --------------------------------------------------------------------------- #
def _fit(fit: FitMode, width: int, height: int) -> list[str]:
    """The filters that give the pictures of a video their place in a ``width`` × ``height``
    frame, in one scaling, their pixels made square (``dar``: the shape they are shown with),
    in limited range.
    """
    if fit is FitMode.STRETCH:
        return [f"scale={width}:{height}:out_range=tv"]
    if fit is FitMode.CONTAIN:  # inside the frame: the color of the menu around it
        wide = f"'max(2,2*round(min({width},{height}*dar)/2))'"
        high = f"'max(2,2*round(min({height},{width}/dar)/2))'"
        return [f"scale=w={wide}:h={high}:out_range=tv"]
    wide = f"'2*round(max({width},{height}*dar)/2)'"  # covering it, then cut to it
    high = f"'2*round(max({height},{width}/dar)/2)'"
    return [f"scale=w={wide}:h={high}:out_range=tv", f"crop={width}:{height}"]


def background_graph(
    menu: MenuPlan,
    source: str,
    size: tuple[int, int],
    fps: tuple[int, int],
    *,
    hold: bool = False,
) -> str:
    """The filtergraph of the background of the clip of ``menu``, to ``[bg]``: the video that
    ``source`` (a label such as ``[0:0]``) reads, from its first picture, deinterlaced where it is
    interlaced, fitted into the frame ``size`` at ``fps``, over the color of the menu. ``hold``:
    its last picture stays if it ends before what takes it. A video shorter than a picture of the
    disc gives its last one: ``fps`` would round a video shorter than half of it away, and the
    color behind it, which has no end, would be all there is.
    """
    width, height = size
    rate = f"{fps[0]}/{fps[1]}"
    pictures = f"fps={rate}"
    if menu.video_s is not None and menu.video_s * fps[0] < fps[1]:
        pictures += ":eof_action=pass"
    chain = [
        "setpts=PTS-STARTPTS",
        "bwdif=deint=interlaced",
        *_fit(menu.video_fit, width, height),
        "setsar=1",
        pictures,
        "format=yuva420p",
    ]
    if hold:
        chain.append("tpad=stop=-1:stop_mode=clone")
    color = menu.background_color.removeprefix("#")
    return (
        f"color=c=0x{color}:s={width}x{height}:r={rate},format=rgb24,format=yuv420p[base];"
        f"{source}{','.join(chain)}[video];"
        # not format=auto: it moves a flat color by a level
        "[base][video]overlay=x=(W-w)/2:y=(H-h)/2:shortest=1:format=yuv420[bg]"
    )


def _source(menu: MenuPlan) -> str:
    """The label of the video stream of ``menu`` in the first input."""
    return "[0:v:0]" if menu.video_stream is None else f"[0:{menu.video_stream}]"


def period_command(
    ffmpeg: str,
    menu: MenuPlan,
    out: Path,
    *,
    size: tuple[int, int],
    fps: tuple[int, int],
    seconds: float,
) -> list[str]:
    """The command that makes one period of the background of ``menu`` into ``out``, without sound:
    H.264 without B-frames, which loops exactly (``-stream_loop``). ``seconds``: the length of the
    clip, past which (and one second) nothing is encoded whatever the video holds. The color
    behind the video has no end: a video that gives no picture would be encoded forever.
    """
    return [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        *VIDEO_INPUT, "-i", str(menu.video),
        "-filter_complex", background_graph(menu, _source(menu), size, fps), "-map", "[bg]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(_PERIOD_CRF), "-bf", "0",
        "-pix_fmt", "yuv420p", *_COLORS, "-t", f"{seconds + 1:.3f}", "-f", "matroska", str(out),
    ]  # fmt: skip


def clip_command(
    formats: Any,
    ffmpeg: str,
    menu: MenuPlan,
    sup: Path,
    overlay: Path,
    out: str,
    *,
    size: tuple[int, int],
    fps: tuple[int, int],
    seconds: float,
    coding: Sequence[str],
    sound: Sequence[str] = (),
    music: str | None = None,
    period: Path | None = None,
) -> list[str]:
    """The command that makes the clip of ``menu``, ``seconds`` long: its background (``period``,
    looped, or else its video itself), the transparent picture ``overlay`` over it, the IG stream
    ``sup`` as its buttons and, with ``music``, that sound file as its sound track (``sound``: its
    options), padded with silence to the end. ``coding``: the options of the video track.
    """
    if period is None:
        # no more of the video is read than the clip takes
        inputs = ["-t", f"{seconds + 1:.3f}", *VIDEO_INPUT, "-i", str(menu.video)]
        background = background_graph(menu, _source(menu), size, fps, hold=True)
    else:
        inputs = ["-stream_loop", "-1", "-i", str(period)]
        background = "[0:v]null[bg]"
    inputs += ["-f", "sup", "-i", str(sup)]
    if music is not None:
        inputs += [*SOUND_INPUT, "-i", music]
    over = 3 if music is not None else 2
    inputs += ["-i", str(overlay)]
    graph = (
        f"{background};[{over}:v]format=yuva420p[fg];"
        "[bg][fg]overlay=format=yuv420,format=yuv420p[v]"
    )
    maps = ["-map", "[v]", "-map", "1:0"]
    ids = ["-streamid", f"0:{formats.VIDEO_PID}", "-streamid", f"1:{formats.IG_PID}"]
    if music is not None:
        graph += ";[2:a:0]apad[a]"
        maps += ["-map", "[a]"]
        ids += ["-streamid", f"2:{formats.AUDIO_PID}"]
    return [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", *inputs,
        "-filter_complex", graph, *maps, *coding, *(sound if music is not None else ()),
        "-c:s", "copy", *ids, *SERVICE_NAME,  # not the video's title, which can be too long
        "-t", f"{seconds:.3f}", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
        "-mpegts_pmt_start_pid", str(formats.PMT_PID), out,
    ]  # fmt: skip


# --------------------------------------------------------------------------- #
# The menus of a disc
# --------------------------------------------------------------------------- #
def check_disc(disc: Any) -> None:
    """:class:`~bdstyler.tasks.BackendError` if ``disc`` (``bdmvkit.Disc``, or one of its
    instances) has not the method that makes the clip of a menu, which :meth:`VideoMenus.attach`
    replaces.
    """
    if not callable(getattr(disc, "_encode_menu", None)):
        raise BackendError(_cannot("Disc._encode_menu"))


class VideoMenus:
    """The menus of a disc that have a video behind them, whose clips are made here; ``menus``:
    all those of the plan (the others are not looked at).
    """

    def __init__(self, menus: Sequence[MenuPlan], *, assets_dir: Path, work_dir: Path) -> None:
        self._menus = {menu.slug: menu for menu in menus if menu.video is not None}
        self._made: set[str] = set()
        self._assets_dir = assets_dir
        self._work_dir = work_dir

    def __len__(self) -> int:
        return len(self._menus)

    def __contains__(self, slug: object) -> bool:
        return slug in self._menus

    def not_made(self) -> list[str]:
        """The names of the menus whose clip was not made (yet)."""
        return [menu.name for slug, menu in self._menus.items() if slug not in self._made]

    def attach(self, disc: Any, *, draft: bool, context: TaskContext) -> None:
        """Makes ``disc`` (a ``bdmvkit.Disc`` of a 1080 disc) make the clips of these menus here,
        and those of the others as it does: ``Disc.write`` calls ``_encode_menu`` for each.
        """
        check_disc(disc)
        original = disc._encode_menu
        library = _library()

        def encode_menu(menu: Any, planned: Any, navigation: Any, fast: bool) -> None:
            if menu.id not in self:
                original(menu, planned, navigation, fast)
                return
            position = next(k for k, other in enumerate(disc.menus) if other is menu)
            self.make(
                library, navigation, menu, planned, menu.fps,
                frame=library.formats.FRAMES["1080"],
                code=library.formats.FORMATS[menu.fps][1],
                video_args=library.encode.video_args,
                draft=draft or fast, number=len(disc.titles) + position + 1, context=context,
                start=position / len(disc.menus), end=(position + 1) / len(disc.menus),
            )  # fmt: skip

        disc._encode_menu = encode_menu

    def make(
        self,
        library: Any,
        navigation: Any,
        menu: Any,
        planned: Any,
        fps: tuple[int, int],
        *,
        frame: tuple[int, int],
        code: int,
        video_args: Callable[..., list[str]],
        draft: bool,
        number: int,
        context: TaskContext,
        start: float,
        end: float,
    ) -> None:
        """The clip ``planned.clip`` of ``menu`` (``bdmvkit``'s ``Disc.menus`` and its program):
        ``frame`` and ``code``: the frame of the disc and the rate code of the IG stream;
        ``video_args``: the x264 options of the video of that frame; ``number``: that of the clip;
        ``start`` and ``end``: its share of the progress of ``context``.
        """
        plan = self._menus[menu.id]
        message = tr("Encodage du menu à fond vidéo « {menu} » (quelques minutes)…").format(
            menu=plan.name
        )
        context.report(message, start)
        ffmpeg = find_ffmpeg()
        seconds = float(menu.seconds)  # the writer gives it
        assert plan.video_s is not None  # measured by the writer
        sup = self._work_dir / f"menu{number:02d}.sup"
        looped = plan.video_s < seconds  # else the video lasts at least as long as the clip
        period = self._work_dir / f"menu{number:02d}-period.mkv" if looped else None
        middle = start
        if looped:
            middle += (end - start) * plan.video_s / (plan.video_s + seconds)
        sup.write_bytes(
            disc_720.ig_stream_of(
                library, navigation, menu, planned, plan.name, code=code, frame=frame
            )
        )
        formats = library.formats
        clip = Path(planned.clip)
        try:
            if period is not None:
                run_ffmpeg(
                    period_command(ffmpeg, plan, period, size=frame, fps=fps, seconds=seconds),
                    duration_s=plan.video_s,
                    on_fraction=context.window(start, middle, message),
                    cancel=context.cancel,
                )
            run_ffmpeg(
                clip_command(
                    formats, ffmpeg, plan, sup, self._assets_dir / plan.background,
                    planned.clip, size=frame, fps=fps, seconds=seconds,
                    coding=_coding(video_args, formats, plan, fps, draft),
                    sound=library.encode.audio_args("ac3", 2), music=menu.music, period=period,
                ),
                duration_s=seconds,
                on_fraction=context.window(middle, end, message),
                cancel=context.cancel,
            )  # fmt: skip
        except FfmpegError as exc:
            clip.unlink(missing_ok=True)
            raise BackendError(
                tr("Encodage du menu « {menu} » impossible — {error}").format(
                    menu=plan.name, error=exc
                )
            ) from exc
        except BaseException:
            clip.unlink(missing_ok=True)  # partial clip of a canceled encoding
            raise
        finally:
            sup.unlink(missing_ok=True)
            if period is not None:
                period.unlink(missing_ok=True)
        library.igs.patch_ig_stream_type(planned.clip)
        self._made.add(menu.id)


def _coding(
    video_args: Callable[..., list[str]],
    formats: Any,
    menu: MenuPlan,
    fps: tuple[int, int],
    draft: bool,
) -> list[str]:
    """The options of the video of the clip of ``menu``: those of the disc, with its peak rate and
    a buffer no larger (both never above what ``formats`` says now: less on an AVCHD disc).
    """
    peak = min(menu.video_max_bps, formats.MAX_VIDEO_BPS)
    args = list(video_args(fps, peak, draft, []))
    buffer = ["-bufsize", str(min(formats.VBV_BUFFER, peak))]
    if "-bufsize" in args:
        at = args.index("-bufsize")
        args[at : at + 2] = buffer
    else:
        args += buffer
    return args


def _library() -> SimpleNamespace:
    """The modules of ``bdmvkit`` that the clip of a menu takes, imported on demand."""
    names: dict[str, Any] = {}
    for name in ("formats", "igs", "encode"):
        try:
            names[name] = importlib.import_module(f"bdmvkit.{name}")
        except ImportError as exc:
            raise BackendError(_cannot(f"bdmvkit.{name}")) from exc
    return SimpleNamespace(**names)


def _cannot(lacking: str) -> str:
    return tr(
        "La bibliothèque « bdmvkit » installée ne sait pas écrire un menu à fond vidéo : il lui "
        "manque {lacking}."
    ).format(lacking=lacking)
