"""``bdstyler.bdmv.disc_720``: what a 720 disc (EXPERIMENTAL, never tried on a player) is written
with, against the pinned ``bdmvkit`` 0.8.0.

* ``TestPinnedLibrary`` fails loudly if the library is not what this module was written for: the
  tables, the signatures and the fields it relies on, and that it names no private name of it.
* ``TestSameAsBdmvkit`` compares the x264 options, the fit filter and the command of a menu with
  what ``bdmvkit`` makes for a 1080 disc: only the frame and the rate may differ.
* ``TestWrite`` writes a disc with a simulated library below the façade (what is called, in what
  order, inside which hooks); ``TestWithTheRealLibrary`` does it with the real navigation and the
  real hooks, and reads back the IG stream that comes out.

A real disc written by ffmpeg is in ``tests/integration/test_disc_720.py``.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import disc_720
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.tasks import BackendError

from .disc_720_support import FakeProgram, FakeProgramItem

RATES = {"23.976": (24000, 1001), "50": (50, 1), "59.94": (60000, 1001)}
CODES = {"23.976": 1, "50": 6, "59.94": 7}
MODULES = ("formats", "igs", "nav", "program", "m2ts", "encode")


@pytest.fixture
def library() -> SimpleNamespace:
    """The modules of the pinned ``bdmvkit`` that a 720 disc is made with."""
    pytest.importorskip("bdmvkit")
    return disc_720._library()


# --------------------------------------------------------------------------- #
class TestPinnedLibrary:
    def test_the_library_has_what_this_module_relies_on(self, library: SimpleNamespace) -> None:
        assert disc_720.missing(library) == []
        assert disc_720.missing() == []

    def test_the_formats_of_a_720_disc(self, library: SimpleNamespace) -> None:
        formats = library.formats
        # video format 5 is 1280×720 progressive; rate codes 1 (23.976), 6 (50), 7 (59.94)
        assert formats.FORMATS_720 == {
            (24000, 1001): (5, 1),
            (50, 1): (5, 6),
            (60000, 1001): (5, 7),
        }
        assert formats.FRAMES == {"1080": (1920, 1080), "720": (1280, 720)}
        assert set(formats.FORMATS_720) == disc_720.SUPPORTED_RATES

    def test_the_façade_knows_the_1080_rates_only(self, library: SimpleNamespace) -> None:
        # which is why the façade is filled at one rate that a 720 disc has too
        formats = library.formats
        assert (50, 1) not in formats.FORMATS and (60000, 1001) not in formats.FORMATS
        assert disc_720.FACADE_RATE in formats.FORMATS
        assert disc_720.FACADE_RATE in formats.FORMATS_720

    def test_a_1080i_rate_is_a_720p_rate_twice_as_fast(self, library: SimpleNamespace) -> None:
        codes = library.formats.video_codes
        assert codes((25, 1), "720") == (5, 6)
        assert codes((30000, 1001), "720") == (5, 7)
        assert codes((24000, 1001), "720") == (5, 1)
        assert codes((24000, 1001), "1080") == (6, 1)
        assert codes((25, 1), "1080") == (4, 3)

    def test_the_signatures_it_calls(self, library: SimpleNamespace) -> None:
        kit = importlib.import_module("bdmvkit")
        parameters = {
            "ig_stream": (
                library.igs.ig_stream,
                ["frame_rate", "default", "follow_selection", "size"],
            ),
            "write_program": (library.nav.write_program, ["program", "out_dir", "move"]),
            "program": (kit.Disc.program, ["play_all", "probe"]),
            "write": (kit.Disc.write, ["out_dir", "move", "play_all", "fast"]),
            "add_title": (
                kit.Disc.add_title,
                ["clip", "fps", "chapters", "audio", "subtitles", "default_subtitle", "end"],
            ),
            "add_menu": (kit.Disc.add_menu, ["menu_id", "background", "buttons", "fps", "default"]),
            "stream_pids": (library.m2ts.stream_pids, ["path"]),
            "picture": (library.encode.picture, ["path", "size"]),
            "patch_ig_stream_type": (library.igs.patch_ig_stream_type, ["path"]),
        }
        for name, (function, wanted) in parameters.items():
            found = list(inspect.signature(function).parameters)
            assert set(wanted) <= set(found), (name, found)
        assert inspect.signature(library.igs.ig_stream).parameters["size"].default == (1920, 1080)

    def test_the_fields_of_what_the_disc_is_made_of(self, library: SimpleNamespace) -> None:
        kit = importlib.import_module("bdmvkit")
        disc_module = importlib.import_module("bdmvkit.disc")

        def fields(cls: type) -> set[str]:
            return {field.name for field in dataclasses.fields(cls)}

        assert {"clip", "fps", "audio", "subtitles"} <= fields(disc_module.Title)
        assert {
            "id",
            "background",
            "buttons",
            "fps",
            "default",
            "seconds",
            "music",
            "loop_point",
        } <= (fields(disc_module.Menu))
        assert {"id", "x", "y", "selected", "activated", "normal", "action", "nav", "auto"} <= (
            fields(kit.MenuButton)
        )
        assert {"titles", "menus", "fps", "video"} <= fields(library.program.Program)
        assert {"id", "clip", "fps"} <= fields(library.program.Title)
        assert {"id", "clip", "buttons", "fps"} <= fields(library.program.Menu)
        assert fields(library.igs.Button) >= {"id", "x", "y"}
        # a Button of the IG stream takes the eleven arguments in this order
        assert list(inspect.signature(library.igs.Button).parameters)[:11] == [
            "id", "x", "y", "w", "h", "selected", "activated", "normal", "commands", "nav", "auto",
        ]  # fmt: skip

    def test_the_navigation_has_what_the_menus_ask_of_it(self, library: SimpleNamespace) -> None:
        navigation = library.nav.Navigation
        assert callable(navigation.button) and callable(navigation.follows_selection)
        assert list(inspect.signature(navigation.button).parameters) == ["self", "button"] or (
            len(inspect.signature(navigation.button).parameters) == 2
        )
        assert len(inspect.signature(navigation.follows_selection).parameters) == 2

    def test_the_program_of_the_facade_is_a_1080_one_that_retarget_makes_720(
        self, library: SimpleNamespace
    ) -> None:
        kit = importlib.import_module("bdmvkit")
        disc = kit.Disc()
        disc.add_title("nowhere.m2ts", fps=disc_720.FACADE_RATE)
        program = disc.program(play_all=False)
        assert program.video == "1080"
        disc_720.retarget(program, (50, 1))
        assert program.video == "720" and program.fps == (50, 1)
        assert [title.fps for title in program.titles] == [(50, 1)]

    def test_the_module_names_no_private_name_of_the_library(self) -> None:
        source = Path(disc_720.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        private = [
            ast.unparse(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and node.attr.startswith("_")
            and not node.attr.startswith("__")
        ]
        assert private == []
        for node in ast.walk(tree):  # it imports nothing from the library by name
            assert not isinstance(node, ast.ImportFrom) or not (node.module or "").startswith(
                "bdmvkit"
            )
            assert not isinstance(node, ast.Import) or all(
                not alias.name.startswith("bdmvkit") for alias in node.names
            )
        assert not re.search(r"\bbdmvkit(?:\.\w+)*\._[a-z]", source)

    def test_every_name_it_takes_from_the_library_is_in_the_list_it_checks(self) -> None:
        # missing() can only be as good as _REQUIRED: what the code takes from a module of the
        # library (library.<module>.<name>, or formats.<name>) is in the list of that module
        source = Path(disc_720.__file__).read_text(encoding="utf-8")
        taken: dict[str, set[str]] = {name: set() for name in MODULES}
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.Attribute):
                continue
            owner = node.value
            if isinstance(owner, ast.Name) and owner.id == "formats":
                taken["formats"].add(node.attr)
            elif (
                isinstance(owner, ast.Attribute)
                and isinstance(owner.value, ast.Name)
                and owner.value.id in ("library", "lib")
                and owner.attr in taken
            ):
                taken[owner.attr].add(node.attr)
        for module, names in taken.items():
            assert names <= set(disc_720._REQUIRED[module]), (module, names)
        assert taken["formats"] and taken["igs"] and taken["nav"] and taken["encode"]


class TestWhatTheLibraryLacks:
    @staticmethod
    def without(library: SimpleNamespace, module: str, name: str) -> SimpleNamespace:
        stripped = {k: v for k, v in vars(getattr(library, module)).items() if k != name}
        return SimpleNamespace(**{**vars(library), module: SimpleNamespace(**stripped)})

    @pytest.mark.parametrize(
        ("module", "name"),
        [
            ("formats", "FORMATS_720"),
            ("formats", "FRAMES"),
            ("formats", "IG_PID"),
            ("igs", "ig_stream"),
            ("nav", "write_program"),
            ("nav", "Navigation"),
            ("m2ts", "stream_pids"),
            ("encode", "picture"),
        ],
    )
    def test_a_name_that_is_gone_is_named(
        self, library: SimpleNamespace, module: str, name: str
    ) -> None:
        assert disc_720.missing(self.without(library, module, name)) == [f"{module}.{name}"]

    def test_a_program_without_a_format_is_named(self, library: SimpleNamespace) -> None:
        old = dataclasses.make_dataclass("Program", [("titles", list)])
        program = SimpleNamespace(Program=old)
        found = disc_720.missing(SimpleNamespace(**{**vars(library), "program": program}))
        assert found == ["program.Program.video"]

    def test_an_igs_that_does_not_take_a_size_is_named(self, library: SimpleNamespace) -> None:
        def ig_stream(buttons: Any, frame_rate: Any, default: Any = None) -> bytes:
            return b""

        igs = SimpleNamespace(**{**vars(library.igs), "ig_stream": ig_stream})
        found = disc_720.missing(SimpleNamespace(**{**vars(library), "igs": igs}))
        assert found == [f"{ig_stream.__module__}.ig_stream(size=)"]

    def test_a_table_of_other_rates_is_named(self, library: SimpleNamespace) -> None:
        formats = SimpleNamespace(**{**vars(library.formats), "FORMATS_720": {(25, 1): (5, 6)}})
        found = disc_720.missing(SimpleNamespace(**{**vars(library), "formats": formats}))
        assert found == ["formats.FRAMES['720'] / formats.FORMATS_720"]

    def test_a_module_that_is_not_there_says_it_in_the_message(
        self, library: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "bdmvkit.igs", None)
        with pytest.raises(BackendError, match=r"720p.*bdmvkit\.igs"):
            disc_720._library()


# --------------------------------------------------------------------------- #
def rebased(args: list[str], fps: tuple[int, int]) -> list[str]:
    """The options that a 23.976 disc has, for a disc at ``fps``: its rate and its key picture
    every second (the only two things that depend on it).
    """
    old, new = "24000/1001", f"{fps[0]}/{fps[1]}"
    return [
        re.sub(r"(?<=:)keyint=\d+:", f"keyint={round(fps[0] / fps[1])}:", arg.replace(old, new))
        for arg in args
    ]


class TestSameAsBdmvkit:
    @pytest.mark.parametrize("rate", RATES)
    @pytest.mark.parametrize("fast", [False, True], ids=["standard", "fast"])
    @pytest.mark.parametrize("keys", [(), (600.0, 1200.5)], ids=["no keys", "keys"])
    @pytest.mark.parametrize("bitrate", [None, 12_345_678], ids=["crf", "average"])
    def test_the_video_args_are_those_of_bdmvkit_at_23_976(
        self, library: SimpleNamespace, rate: str, fast: bool, keys: tuple[float, ...], bitrate: Any
    ) -> None:
        encode, formats = library.encode, library.formats
        fps = RATES[rate]
        theirs = encode.video_args(
            (24000, 1001), formats.MAX_VIDEO_BPS, fast, list(keys), bitrate=bitrate
        )
        ours = disc_720.video_args(formats, fps, formats.MAX_VIDEO_BPS, fast, list(keys), bitrate)
        assert ours == rebased(theirs, fps)

    def test_that_comparison_sees_what_it_is_for(self, library: SimpleNamespace) -> None:
        # (the two things that differ, and that nothing else does)
        encode, formats = library.encode, library.formats
        theirs = encode.video_args((24000, 1001), formats.MAX_VIDEO_BPS, False, [])
        ours = disc_720.video_args(formats, (50, 1), formats.MAX_VIDEO_BPS, False, [])
        assert [(a, b) for a, b in zip(theirs, ours, strict=True) if a != b] != []
        assert "keyint=24:" in theirs[theirs.index("-x264-params") + 1]
        assert ours[ours.index("-x264-params") + 1].count("keyint=50:") == 1
        assert ours[ours.index("-r") + 1] == "50/1"

    def test_a_1080i_rate_is_not_one_of_a_720_disc(self, library: SimpleNamespace) -> None:
        with pytest.raises(BackendError, match="720p"):
            disc_720.video_args(library.formats, (25, 1), 40_000_000, False, [])

    @pytest.mark.parametrize("bitrate", [0, -1, 40_000_001])
    def test_a_rate_outside_what_a_disc_holds_is_refused_as_bdmvkit_does(
        self, library: SimpleNamespace, bitrate: int
    ) -> None:
        encode, formats = library.encode, library.formats
        with pytest.raises(Exception, match="outside 1 to") as theirs:
            encode.video_args((24000, 1001), formats.MAX_VIDEO_BPS, False, [], bitrate=bitrate)
        assert type(theirs.value).__name__ == "BdmvError"
        with pytest.raises(BackendError, match="hors de 1 à 40000000 bit/s"):
            disc_720.video_args(formats, (50, 1), formats.MAX_VIDEO_BPS, False, [], bitrate)

    @pytest.mark.parametrize("rate", RATES)
    def test_the_fit_filter_is_the_one_of_bdmvkit_at_the_frame_of_a_720_disc(
        self, library: SimpleNamespace, rate: str
    ) -> None:
        fps = RATES[rate]
        theirs = library.encode.fit_filter(fps) if fps == (24000, 1001) else None
        ours = disc_720.fit_filter(library.formats, fps)
        if theirs is not None:
            assert ours == theirs.replace("1920:1080", "1280:720")
        base = library.encode.fit_filter((24000, 1001)).replace("1920:1080", "1280:720")
        assert ours == base.replace("fps=24000/1001", f"fps={fps[0]}/{fps[1]}")

    @staticmethod
    def bdmvkit_command(
        library: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, **options: Any
    ) -> list[str]:
        """The command that ``bdmvkit.encode.encode_menu`` runs for a 1080 disc at 23.976."""
        ran: list[list[str]] = []

        def run(command: list[str], **kwargs: Any) -> SimpleNamespace:
            ran.append(command)
            return SimpleNamespace(returncode=0, stderr="", stdout="")

        monkeypatch.setattr(library.encode.subprocess, "run", run)
        monkeypatch.setattr(library.igs, "patch_ig_stream_type", lambda path: None)
        library.encode.encode_menu(
            "bg.png", "menu.sup", "out.m2ts", (24000, 1001), ffmpeg="ffmpeg", **options
        )
        (command,) = ran
        return command

    @pytest.mark.parametrize("rate", RATES)
    @pytest.mark.parametrize("fast", [False, True], ids=["standard", "fast"])
    @pytest.mark.parametrize("music", [None, "music.ac3"], ids=["silent", "music"])
    @pytest.mark.parametrize(
        "keys", [(), (30.0,), (0.0, -1.0, 30.0)], ids=["no keys", "key", "keys"]
    )
    def test_the_menu_command_is_the_one_bdmvkit_runs_at_the_frame_of_a_720_disc(
        self,
        library: SimpleNamespace,
        monkeypatch: pytest.MonkeyPatch,
        rate: str,
        fast: bool,
        music: str | None,
        keys: tuple[float, ...],
    ) -> None:
        fps = RATES[rate]
        theirs = self.bdmvkit_command(
            library, monkeypatch, seconds=12.5, fast=fast, music=music, keys=list(keys)
        )
        ours = disc_720.menu_command(
            library, "ffmpeg", "bg.png", "menu.sup", "out.m2ts", fps, 12.5,
            fast=fast, music=music, keys=keys,
        )  # fmt: skip
        expected = [argument.replace("1920:1080", "1280:720") for argument in rebased(theirs, fps)]
        if music:  # what BDStyler adds: the music read in the formats of sounds only
            at = ours.index(music) - 1 - len(SOUND_INPUT)
            assert ours[at : at + len(SOUND_INPUT)] == list(SOUND_INPUT)
            del ours[at : at + len(SOUND_INPUT)]
        assert ours == expected

    def test_that_comparison_is_made_of_a_real_command(
        self, library: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        theirs = self.bdmvkit_command(library, monkeypatch, seconds=3.0, music="m.ac3")
        assert theirs[0] == "ffmpeg" and "-filter_complex" in theirs and "m.ac3" in theirs
        assert any("1920:1080" in argument for argument in theirs)
        assert theirs[-1] == "out.m2ts"

    def test_a_menu_without_music_has_no_sound_and_no_second_input(
        self, library: SimpleNamespace
    ) -> None:
        command = disc_720.menu_command(
            library, "ffmpeg", "bg.png", "menu.sup", "out.m2ts", (50, 1), 1.0, fast=False
        )
        assert (
            command.count("-i") == 2 and "-c:a:0" not in command and "apad" not in " ".join(command)
        )
        assert command[command.index("-framerate") + 1] == "50/1"
        assert command[command.index("-t") + 1] == "1.000"


class TestRetarget:
    def test_the_program_becomes_a_720_one_at_the_rate_of_the_disc(self) -> None:
        program = FakeProgram(
            titles=[
                FakeProgramItem("1", fps=(24000, 1001)),
                FakeProgramItem("2", fps=(24000, 1001)),
            ],
            menus=[FakeProgramItem("m1", fps=(24000, 1001))],
        )
        disc_720.retarget(program, (60000, 1001))
        assert program.video == "720" and program.fps == (60000, 1001)
        assert [item.fps for item in (*program.titles, *program.menus)] == [(60000, 1001)] * 3
