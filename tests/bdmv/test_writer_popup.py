"""The pop-up menus of the movies in the writer: what stops it before anything is encoded, when
their pictures are read and their files added, and the room that they are given.

``bdmvkit`` is simulated (``writer_support.py``). What the menus are made of is judged in
``test_popup.py`` and ``test_popup_stream.py``, a real disc in
``tests/integration/test_popup_disc.py``.
"""

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.ats import ats_regressions
from bdstyler.bdmv.backend import WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import AudioPlan, DiscPlan, MenuPlan, TitlePlan, compile_project
from bdstyler.bdmv.popup import PopupFiles
from bdstyler.bdmv.popup_stream import PopupPage
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Button,
    FrameRate,
    Menu,
    Rect,
    VideoFormat,
    VideoQuality,
)
from bdstyler.tasks import BackendError, UnsupportedPlanError

from .popup_support import flat
from .writer_support import FakeDisc, Prepared, disc_720_of

#: The real library, read before ``fake_kit`` takes its place: the codes of the rates.
kit_formats = pytest.importorskip("bdmvkit.formats")

NAME = "Menu pop-up de « Film »"


def button(name: str, x: int = 100, width: int = 300) -> Button:
    return Button(id=name, label=name, rect=Rect(x, 900, width, 80))


def with_popup(prepared: Prepared, *buttons: Button) -> DiscPlan:
    """The plan of ``prepared`` once « Film » has a pop-up menu, the pictures of which are there."""
    prepared.project.titles[0].popup = Menu(elements=list(buttons) or [button("close")])
    plan = compile_project(prepared.project)
    popup = popup_of(plan)
    for name in pictures_of(popup):
        (prepared.assets / name).parent.mkdir(parents=True, exist_ok=True)
        (prepared.assets / name).write_bytes(b"png")
    return plan


def popup_of(plan: DiscPlan) -> MenuPlan:
    popup = plan.titles[0].popup
    assert popup is not None
    return popup


def pictures_of(menu: MenuPlan) -> list[str]:
    states = [
        name
        for each in menu.buttons
        for name in (each.images.normal, each.images.selected, each.images.activated)
    ]
    return [menu.background, *states]


def changed(plan: DiscPlan, **fields: Any) -> DiscPlan:
    """``plan`` with other ``fields`` in its pop-up menu than those that the project gave."""
    film, *others = plan.titles
    popup = dataclasses.replace(popup_of(plan), **fields)
    return dataclasses.replace(plan, titles=(dataclasses.replace(film, popup=popup), *others))


@dataclasses.dataclass
class Reader:
    """Stands for ``bdmvkit.encode.picture``: every file holds a picture of one color, or none."""

    kit: SimpleNamespace
    asked: list[str] = dataclasses.field(default_factory=list)
    encoded_before: int = 0
    unreadable: str | None = None

    def __call__(self, path: str, size: tuple[int, int]) -> tuple[int, int, bytes]:
        self.asked.append(Path(path).as_posix())
        self.encoded_before = max(self.encoded_before, len(self.kit.encodes))
        if self.unreadable is not None and path.endswith(self.unreadable):
            raise sys.modules["bdmvkit"].BdmvError(f"cannot read the picture {Path(path).name}")
        return (*size, flat(Rect(0, 0, *size), (40, 90, 200, 255)))


@pytest.fixture
def reader(fake_kit: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> Reader:
    made = Reader(fake_kit)
    monkeypatch.setattr(sys.modules["bdmvkit.encode"], "picture", made, raising=False)
    return made


def write(prepared: Prepared, plan: DiscPlan) -> WriteResult:
    return BdmvkitWriter().write(plan, prepared.assets, prepared.out)


class TestWhatStopsIt:
    """Before the hours that the encoding of a movie takes, and nothing is left behind."""

    def nothing_done(self, kit: SimpleNamespace, prepared: Prepared) -> bool:
        return not kit.encodes and not FakeDisc.instances and not prepared.out.exists()

    @pytest.mark.parametrize(
        ("size", "video_format", "problems"),
        [
            ((1920, 1080), VideoFormat.HD_1080, []),
            (
                (1280, 720),
                VideoFormat.HD_1080,
                [f"{NAME} : 1280×720, alors que les images du disque sont en 1920×1080"],
            ),
            ((1280, 720), VideoFormat.HD_720, []),
            (
                (1920, 1080),
                VideoFormat.HD_720,
                [f"{NAME} : 1920×1080, alors que les images du disque sont en 1280×720"],
            ),
        ],
        ids=["1080 on 1080", "720 on 1080", "720 on 720", "1080 on 720"],
    )
    def test_a_menu_that_is_not_of_the_size_of_the_pictures(
        self,
        prepared: Prepared,
        size: tuple[int, int],
        video_format: VideoFormat,
        problems: list[str],
    ) -> None:
        """The player draws it on a plane as large as the pictures of the movie."""
        plan = changed(with_popup(prepared), width=size[0], height=size[1])
        if video_format is VideoFormat.HD_720:
            plan = disc_720_of(plan)
        assert BdmvkitWriter().unsupported(plan) == problems

    def test_it_is_refused_with_its_reason(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = changed(with_popup(prepared), width=1280, height=720)
        with pytest.raises(UnsupportedPlanError, match=f"{NAME} : 1280×720"):
            write(prepared, plan)
        assert self.nothing_done(fake_kit, prepared)

    @pytest.mark.parametrize("which", range(4), ids=["panel", "normal", "selected", "activated"])
    def test_a_picture_that_is_missing(
        self, fake_kit: SimpleNamespace, prepared: Prepared, which: int
    ) -> None:
        plan = with_popup(prepared)
        name = pictures_of(popup_of(plan))[which]
        (prepared.assets / name).unlink()
        with pytest.raises(BackendError, match=f"image manquante : {name}"):
            write(prepared, plan)
        assert self.nothing_done(fake_kit, prepared)

    def test_a_picture_that_cannot_be_read(
        self, fake_kit: SimpleNamespace, reader: Reader, prepared: Prepared
    ) -> None:
        plan = with_popup(prepared)
        reader.unreadable = "button01_selected.png"
        with pytest.raises(
            BackendError, match=r"^bdmvkit : cannot read the picture button01_selected\.png$"
        ):
            write(prepared, plan)
        assert self.nothing_done(fake_kit, prepared)

    def test_a_menu_that_the_format_does_not_allow(
        self, fake_kit: SimpleNamespace, reader: Reader, prepared: Prepared
    ) -> None:
        """A page counts its buttons in one byte."""
        plan = with_popup(prepared)
        (one,) = popup_of(plan).buttons
        many = tuple(
            dataclasses.replace(one, id=f"b{k}", rect=Rect(8 * (k % 200), 8 * (k // 200), 8, 8))
            for k in range(256)
        )
        with pytest.raises(BackendError, match=f"^{NAME} : trop de boutons"):
            write(prepared, changed(plan, buttons=many, default_button="b0"))
        assert self.nothing_done(fake_kit, prepared)


class TestTheSteps:
    """The disc of ``bdmvkit`` is whole before the menus come beside it."""

    @pytest.fixture
    def steps(
        self, fake_kit: SimpleNamespace, reader: Reader, monkeypatch: pytest.MonkeyPatch
    ) -> list[tuple[str, Any]]:
        """What the writer asks of the modules of the pop-up menus, in its order."""
        done: list[tuple[str, Any]] = []

        def declare(disc: Any, titles: Any, action: Callable[[Any], str]) -> None:
            assert disc.write_call is None  # the navigation is made as the disc is written
            done.append(("declare", (len(disc.titles), len(disc.menus))))

        def program(disc: FakeDisc, *, play_all: bool) -> str:
            assert play_all is False  # as for the writing: the same numbers, the same objects
            return "program"

        def files(
            navigation: Any,
            plan: DiscPlan,
            pages: Mapping[int, PopupPage],
            relisted: Any,
            rate: int,
        ) -> list[PopupFiles]:
            (disc,) = FakeDisc.instances
            assert disc.write_call is not None  # the copies of the PlayLists are known by then
            # commands as those of the menus
            assert FakeDisc.remembering and FakeDisc.keeping and FakeDisc.chaptering
            assert navigation == ("navigation of", "program")
            done.append(("files", (list(pages), rate)))
            return [PopupFiles((1,), ())]

        def add(out_dir: Path, popups: list[PopupFiles], step: int | None = None) -> list[Path]:
            assert not (FakeDisc.remembering or FakeDisc.keeping or FakeDisc.chaptering)
            assert step is None  # a Blu-ray: its packets arrive as fast as a Blu-ray's
            streams = sorted((out_dir / "BDMV" / "STREAM").glob("*.m2ts"))
            # the clips of the disc have their arrival times already
            assert all(ats_regressions(clip) == 0 for clip in streams)
            done.append(("add", [clip.name for clip in streams]))
            path = out_dir / "BDMV" / "STREAM" / "00005.m2ts"
            path.write_bytes(b"clip of the menu")
            return [path]

        nav = ModuleType("bdmvkit.nav")
        nav.Navigation = lambda made: ("navigation of", made)  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "bdmvkit.nav", nav)
        monkeypatch.setattr(sys.modules["bdmvkit.formats"], "video_codes", codes, raising=False)
        monkeypatch.setattr(FakeDisc, "program", program, raising=False)
        monkeypatch.setattr(bdmvkit_writer, "declare_buttons", declare)
        monkeypatch.setattr(bdmvkit_writer, "popup_files", files)
        monkeypatch.setattr(bdmvkit_writer, "write_popups", add)
        return done

    def test_pictures_first_then_the_disc_then_its_menus(
        self,
        fake_kit: SimpleNamespace,
        reader: Reader,
        prepared: Prepared,
        steps: list[tuple[str, Any]],
    ) -> None:
        plan = with_popup(prepared)
        result = write(prepared, plan)
        names = {(prepared.assets / name).as_posix() for name in pictures_of(popup_of(plan))}
        assert set(reader.asked) == names and len(reader.asked) == len(names) == 4
        assert reader.encoded_before == 0 and len(fake_kit.encodes) == 2  # the two movies
        disc = [f"0000{number}.m2ts" for number in range(1, 5)]
        assert steps == [("declare", (2, 2)), ("files", ([1], 1)), ("add", disc)]
        assert [clip.name for clip in result.clips] == [*disc, "00005.m2ts"]
        assert (prepared.out / "BDMV/STREAM/00005.m2ts").read_bytes() == b"clip of the menu"
        assert result.warnings == ()


def codes(rate: tuple[int, int], video: str = "1080") -> Any:
    return kit_formats.video_codes(rate, video)


class TestTheRate:
    @pytest.mark.parametrize(
        ("video_format", "rate", "code"),
        [
            (VideoFormat.HD_1080, FPS_23_976, 1),
            (VideoFormat.HD_1080, FPS_25, 3),
            (VideoFormat.HD_1080, FPS_29_97, 4),
            (VideoFormat.HD_720, FPS_23_976, 1),
            (VideoFormat.HD_720, FPS_50, 6),
            (VideoFormat.HD_720, FPS_59_94, 7),
        ],
        ids=lambda value: str(getattr(value, "value", value)),
    )
    def test_the_menu_says_the_rate_of_the_pictures_of_the_disc(
        self,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
        video_format: VideoFormat,
        rate: FrameRate,
        code: int,
    ) -> None:
        """The codes of the format: 1 is 24000/1001, 3 is 25, 4 is 30000/1001 — the interlaced
        1080 discs too, by their frames —, 6 is 50, 7 is 60000/1001."""
        pytest.importorskip("bdmvkit.nav")
        found: list[int] = []
        monkeypatch.setattr(
            bdmvkit_writer,
            "popup_files",
            lambda navigation, plan, pages, relisted, rate: found.append(rate) or [],
        )
        monkeypatch.setattr(sys.modules["bdmvkit.nav"], "Navigation", lambda program: program)
        plan = dataclasses.replace(with_popup(prepared), video_format=video_format, frame_rate=rate)
        disc = SimpleNamespace(program=lambda **_options: None)
        page: Any = object()
        bdmvkit_writer._popup_files(disc, kit_formats, plan, {1: page}, {})
        assert found == [code]


class TestTheRoom:
    """The menus count before anything is drawn: a disc that may be too full is said to be."""

    @staticmethod
    def long(plan: DiscPlan, quality: VideoQuality, sounds: int = 1) -> DiscPlan:
        """Two movies of two hours and one hour, with as many sounds, no subtitles."""
        titles: list[TitlePlan] = [
            dataclasses.replace(
                title, duration_s=seconds, audio=(AudioPlan(),) * sounds, subtitles=()
            )
            for title, seconds in zip(plan.titles, (7200.0, 3600.0), strict=True)
        ]
        return dataclasses.replace(plan, titles=tuple(titles), video_quality=quality)

    def test_a_menu_is_counted_as_large_as_its_pictures(self, prepared: Prepared) -> None:
        """A byte for each pixel of the frame and of the states of its button, once for each of the
        PlayLists that the movie can have: here its own, and one more without a choice of sound."""
        writer = BdmvkitWriter()
        without = writer.size_bound(self.long(prepared.plan, VideoQuality.STANDARD))
        plan = self.long(with_popup(prepared), VideoQuality.STANDARD)
        bound = writer.size_bound(plan)
        assert without is not None and bound is not None
        pixels = 1920 * 1080 + 3 * 300 * 80
        assert 2 * pixels < bound - without < 3 * pixels

    def test_a_sound_to_choose_makes_twice_as_many(self, prepared: Prepared) -> None:
        """Wherever it is chosen: the PlayList of the movie has a copy that lists it first, with a
        clip of its own."""
        writer = BdmvkitWriter()
        without = writer.size_bound(self.long(prepared.plan, VideoQuality.STANDARD, sounds=2))
        plan = self.long(with_popup(prepared), VideoQuality.STANDARD, sounds=2)
        quiet = writer.size_bound(plan)
        (own,) = popup_of(plan).buttons
        in_popup = changed(plan, buttons=(dataclasses.replace(own, audio=2),))
        main, *others = plan.menus
        first, *rest = main.buttons
        voiced = dataclasses.replace(main, buttons=(dataclasses.replace(first, audio=2), *rest))
        in_menu = dataclasses.replace(plan, menus=(voiced, *others))
        assert without is not None and quiet is not None
        for chosen in (in_popup, in_menu):
            bound = writer.size_bound(chosen)
            assert bound is not None and bound - without == 2 * (quiet - without)

    def test_fit_to_disc_leaves_the_menu_its_room(self, prepared: Prepared) -> None:
        """The pictures of the movies give it up, and the disc is as full as it was."""
        writer = BdmvkitWriter()
        silent = self.long(prepared.plan, VideoQuality.FIT)
        plan = self.long(with_popup(prepared), VideoQuality.FIT)
        before, after = writer.video_rates(silent), writer.video_rates(plan)
        assert before is not None and after is not None
        assert all(new < old < 40_000_000 for old, new in zip(before, after, strict=True))
        usable = int(25_025_000_000 * 0.97)  # a BD-25, less what is kept in reserve
        for each in (silent, plan):
            bound = writer.size_bound(each)
            assert bound is not None and usable * 0.9999 <= bound <= usable
