"""What the tests of ``bdstyler.bdmv.disc_720`` share: the simulated layers of ``bdmvkit`` under its
``Disc`` façade (``nav``, ``igs``, ``m2ts``, ``program``, and what ``encode`` and ``formats`` have
for a 720 disc), built on the simulated ``Disc`` of the tests of the writer, and what reads an IG
stream back.

The simulated ``Navigation`` and ``write_program`` record whether the hooks that complete the real
navigation (``kept_selection``, ``remembered_streams`` and ``chapters_in_their_title``, simulated
by ``fake_kit`` with the flags ``FakeDisc.keeping``, ``remembering`` and ``chaptering``) were active
when they were called: a 720 disc must be written inside them as a 1080 one is.
"""

from __future__ import annotations

import dataclasses
import shutil
import struct
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, ClassVar

import pytest

from bdstyler.bdmv import disc_720
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.tasks import OperationCancelled

from .writer_support import FakeBdmvError, FakeDisc


class Record(dict[str, Any]):
    """A movie or a menu of the simulated ``Disc``: the arguments it was added with, as the
    attributes of ``bdmvkit``'s own (``Title``, ``Menu``) with their defaults.
    """

    DEFAULTS: dict[str, Any] = {
        "audio": [],
        "subtitles": [],
        "seconds": None,
        "music": None,
        "loop_point": None,
        "default": None,
        "default_subtitle": None,
        "end": None,
    }

    def __getattr__(self, name: str) -> Any:
        if name in self:
            return self[name]
        if name in self.DEFAULTS:
            return self.DEFAULTS[name]
        raise AttributeError(name)


@dataclasses.dataclass
class FakeProgramButton:
    id: str
    action: str | None = None


@dataclasses.dataclass
class FakeProgramItem:
    """A movie or a menu of the simulated ``Program``."""

    id: str
    clip: str | None = None
    fps: tuple[int, int] | None = None
    buttons: list[FakeProgramButton] = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class FakeProgram:
    """The simulated ``program.Program``: what ``Disc.program`` makes, ``write_program`` takes."""

    titles: list[FakeProgramItem]
    menus: list[FakeProgramItem]
    fps: tuple[int, int] | None = None
    video: str = "1080"
    checked: bool = False

    def check(self) -> None:
        self.checked = True


class Fake720Disc(FakeDisc):
    """``FakeDisc`` with what ``write_720`` asks of a ``Disc``: ``program`` and ``popups``."""

    initial_popups: ClassVar[dict[int, Any]] = {}

    def __init__(self, first_play: str | None = None, title_key: str | None = None) -> None:
        super().__init__(first_play, title_key)
        self.popups: dict[int, Any] = dict(Fake720Disc.initial_popups)
        self.programs: list[tuple[bool, bool, FakeProgram]] = []

    def add_title(self, clip: str, **kwargs: Any) -> int:
        self.titles.append(Record(clip=clip, **kwargs))  # type: ignore[arg-type]
        return len(self.titles)

    def add_menu(self, menu_id: str, background: str, buttons: list[Any], **kwargs: Any) -> None:
        self.menus.append(  # type: ignore[arg-type]
            Record(id=menu_id, background=background, buttons=buttons, **kwargs)
        )

    def program(self, play_all: bool = True, probe: bool = False) -> FakeProgram:
        made = FakeProgram(
            titles=[
                FakeProgramItem(str(number), title["clip"], title["fps"])
                for number, title in enumerate(self.titles, 1)
            ],
            menus=[
                FakeProgramItem(
                    menu["id"],
                    None,
                    menu["fps"],
                    [FakeProgramButton(button.id, button.action) for button in menu["buttons"]],
                )
                for menu in self.menus
            ],
        )
        self.programs.append((play_all, probe, made))
        return made


@dataclasses.dataclass
class FakeIgButton:
    """The simulated ``igs.Button``: the 11 arguments of the real one, in order."""

    id: str
    x: int
    y: int
    width: int
    height: int
    selected: bytes
    activated: bytes | None
    normal: bytes | None
    commands: list[Any]
    nav: dict[str, str]
    auto: bool


FORMATS_720 = {(24000, 1001): (5, 1), (50, 1): (5, 6), (60000, 1001): (5, 7)}
FORMATS_1080 = {(24000, 1001): (6, 1), (25, 1): (4, 3), (30000, 1001): (4, 4)}


def install(monkeypatch: pytest.MonkeyPatch, *, size_parameter: bool = True) -> SimpleNamespace:
    """Gives the simulated ``bdmvkit`` of ``fake_kit`` what a 720 disc is written with; returns
    what the simulation records. ``size_parameter`` false: an ``ig_stream`` that does not know
    ``size`` (a library too old for a 720 disc).
    """
    kit = sys.modules["bdmvkit"]
    encode, formats = sys.modules["bdmvkit.encode"], sys.modules["bdmvkit.formats"]
    state = SimpleNamespace(
        log=[],  # what happened, in order
        flags=[],  # (step, kept the selection, remembered the streams, went to chapters)
        igs=[],  # the arguments of each ig_stream
        commands=[],  # ffmpeg commands of the menus
        written=None,  # the program that write_program was given
        write_call=None,
        patched=[],  # clips whose IG stream type was patched
        pids=None,  # None: every PID a movie needs; else the PIDs of the clips
        picture_size=(320, 60),  # the size of every picture of a button
        videos=False,  # the backgrounds are videos
        seconds={},  # sound file → length
        menu_error=None,
        write_error=None,
        navigations=[],
    )

    def mark(step: str) -> None:
        state.log.append(step)
        state.flags.append((step, FakeDisc.keeping, FakeDisc.remembering, FakeDisc.chaptering))

    class FakeNavigation:
        def __init__(self, program: FakeProgram) -> None:
            mark("Navigation")
            self.program = program
            state.navigations.append(self)

        def button(self, program_button: FakeProgramButton) -> list[str]:
            mark("button")
            return [f"go:{program_button.action}"]

        def follows_selection(self, menu_id: str) -> bool:
            mark("follows_selection")
            return menu_id.endswith("1")

    def write_program(program: FakeProgram, out_dir: str, move: bool = True) -> dict[str, int]:
        mark("write_program")
        state.written, state.write_call = program, {"out_dir": out_dir, "move": move}
        if state.write_error is not None:
            raise FakeBdmvError(state.write_error)
        stream = Path(out_dir) / "BDMV" / "STREAM"
        stream.mkdir(parents=True, exist_ok=True)
        for number, title in enumerate(program.titles, 1):
            shutil.move(title.clip or "", stream / f"{number:05d}.m2ts")
        (Path(out_dir) / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        return {"playlists": len(program.titles), "chapters": 0}

    def ig_stream(
        buttons: list[Any],
        frame_rate: int,
        default: str | None = None,
        popup: bool = False,
        button_offset: int = 0,
        follow_selection: bool = False,
        size: tuple[int, int] = (1920, 1080),
    ) -> bytes:
        state.igs.append(
            {
                "buttons": buttons,
                "frame_rate": frame_rate,
                "default": default,
                "follow_selection": follow_selection,
                "size": size,
            }
        )
        return b"SUP" + bytes([frame_rate])

    def ig_stream_without_size(
        buttons: list[Any],
        frame_rate: int,
        default: str | None = None,
        popup: bool = False,
        button_offset: int = 0,
        follow_selection: bool = False,
    ) -> bytes:
        return b""

    def patch_ig_stream_type(path: str) -> None:
        mark("patch_ig_stream_type")
        state.patched.append(path)

    def stream_pids(path: str, pmt_pid: int = 256) -> set[int]:
        if state.pids is not None:
            return set(state.pids)
        return {0x1011, 0x1100, 0x1101, 0x1102, 0x1200, 0x1201}

    def picture(path: str, size: tuple[int, int] | None = None) -> tuple[int, int, bytes]:
        width, height = size or state.picture_size
        return width, height, bytes(width * height * 4)

    def is_video(path: str) -> bool:
        return bool(state.videos)

    def media_seconds(path: str) -> float:
        return float(state.seconds.get(path, 12.0))

    def run_ffmpeg(
        command: list[str],
        *,
        duration_s: float,
        on_fraction: Callable[[float], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> None:
        state.commands.append({"command": command, "duration_s": duration_s})
        mark("encode")
        out = Path(command[-1])
        shutil.copy(FakeDisc.template, out)
        if state.menu_error is not None:
            raise FfmpegError(state.menu_error)
        if on_fraction is not None:
            on_fraction(0.5)
            on_fraction(1.0)
        if cancel is not None and cancel():
            raise OperationCancelled

    module = ModuleType
    nav = module("bdmvkit.nav")
    nav.Navigation = FakeNavigation  # type: ignore[attr-defined]
    nav.write_program = write_program  # type: ignore[attr-defined]
    igs = module("bdmvkit.igs")
    igs.Button = FakeIgButton  # type: ignore[attr-defined]
    igs.ig_stream = ig_stream if size_parameter else ig_stream_without_size  # type: ignore[attr-defined]
    igs.patch_ig_stream_type = patch_ig_stream_type  # type: ignore[attr-defined]
    m2ts = module("bdmvkit.m2ts")
    m2ts.stream_pids = stream_pids  # type: ignore[attr-defined]
    program = module("bdmvkit.program")
    program.Program = FakeProgram  # type: ignore[attr-defined]
    for name, value in {"nav": nav, "igs": igs, "m2ts": m2ts, "program": program}.items():
        monkeypatch.setitem(sys.modules, f"bdmvkit.{name}", value)
    monkeypatch.setattr(kit, "Disc", Fake720Disc)
    monkeypatch.setattr(Fake720Disc, "initial_popups", {})
    encode.picture = picture
    encode.is_video = is_video
    encode.media_seconds = media_seconds
    formats.FORMATS_720 = FORMATS_720
    formats.FRAMES = {"1080": (1920, 1080), "720": (1280, 720)}
    formats.VBV_BUFFER = 30_000_000
    formats.IG_PID = 0x1400
    formats.video_codes = lambda fps, video: (FORMATS_720 if video == "720" else FORMATS_1080)[
        tuple(fps)
    ]
    monkeypatch.setattr(disc_720, "run_ffmpeg", run_ffmpeg)
    monkeypatch.setattr(disc_720, "find_ffmpeg", lambda: "/fake/ffmpeg")
    return state


def segments(sup: bytes) -> list[tuple[int, bytes]]:
    """The segments of a PGS or IG stream (``.sup``): their type and their payload."""
    found, position = [], 0
    while position < len(sup):
        assert sup[position : position + 2] == b"PG"
        kind = sup[position + 10]
        (size,) = struct.unpack_from(">H", sup, position + 11)
        found.append((kind, sup[position + 13 : position + 13 + size]))
        position += 13 + size
    return found


def interactive_composition(sup: bytes) -> dict[str, Any]:
    """The Interactive Composition Segment of an IG stream, read by the independent judge."""
    (payload,) = [payload for kind, payload in segments(sup) if kind == 0x18]
    return bdparse.parse_ics(payload)
