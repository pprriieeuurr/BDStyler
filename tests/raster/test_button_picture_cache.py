"""The pictures that ffmpeg reads for the menus of one drawing, kept for that drawing only: the
three states of a button that shows one picture ask it once, as do the pages that have one
background; nothing is kept from one drawing to the next, and what is kept changes nothing.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.models import (
    Background,
    BackgroundKind,
    Button,
    ButtonState,
    FitMode,
    ImageElement,
    Menu,
    Project,
    Rect,
)
from bdstyler.raster import menus, picture_decode
from bdstyler.raster.picture_decode import Decoded, decode

from .picture_support import FFMPEG, FakeFfmpeg, button_of, flat, halves, later, style_of
from .test_menus import project_with

pytestmark = pytest.mark.usefixtures("fake_ffmpeg")

WIDE = Rect(100, 100, 620, 110)


def render(project: Project, folder: Path, fonts: Path) -> list[Path]:
    return menus.render_menu_assets(project, compile_project(project), folder, fonts)


class TestTheThreeStatesOfAButton:
    def test_one_shared_picture_is_read_once(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "shared.png", 620, 110, "#FF0000")
        button = Button(label="", rect=WIDE, style=style_of(image_path=picture))
        render(project_with(button), tmp_path / "out", bundled_fonts)
        assert fake_ffmpeg.runs_for("shared.png") == 1

    def test_three_pictures_of_their_own_are_read_three_times(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        style = style_of()
        for state, color in zip(ButtonState, ("#FF0000", "#00FF00", "#0000FF"), strict=True):
            style.for_state(state).image_path = flat(
                tmp_path / f"{state.value}.png", 620, 110, color
            )
        render(
            project_with(Button(label="", rect=WIDE, style=style)), tmp_path / "out", bundled_fonts
        )
        assert len(fake_ffmpeg.runs) == 3

    def test_the_same_picture_in_two_places_of_one_size_is_read_once(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "shared.png", 620, 110, "#FF0000")
        buttons = [
            Button(label="", rect=Rect(100, y, 620, 110), style=style_of(image_path=picture))
            for y in (100, 300, 500)
        ]
        render(project_with(*buttons), tmp_path / "out", bundled_fonts)
        assert len(fake_ffmpeg.runs) == 1

    def test_the_same_picture_at_two_sizes_is_read_twice(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "shared.png", 620, 110, "#FF0000")
        buttons = [
            Button(label="", rect=Rect(100, 100, width, 110), style=style_of(image_path=picture))
            for width in (620, 400)
        ]
        render(project_with(*buttons), tmp_path / "out", bundled_fonts)
        assert sorted(size for *_, size in fake_ffmpeg.runs) == [(400, 110), (620, 110)]

    def test_the_same_picture_with_two_fits_is_read_twice(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "shared.png", 620, 110, "#FF0000")
        buttons = [
            Button(
                label="",
                rect=Rect(100, y, 620, 110),
                style=style_of(image_path=picture, image_fit=fit),
            )
            for y, fit in ((100, FitMode.COVER), (300, FitMode.CONTAIN))
        ]
        render(project_with(*buttons), tmp_path / "out", bundled_fonts)
        assert sorted(fit for _, fit, _ in fake_ffmpeg.runs) == ["contain", "cover"]

    def test_a_picture_that_cannot_be_read_is_asked_of_ffmpeg_once(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        broken = tmp_path / "broken.png"
        broken.write_text("not a picture", encoding="utf-8")
        button = Button(label="", rect=WIDE, style=style_of(image_path=broken))
        render(project_with(button), tmp_path / "out", bundled_fonts)
        assert len(fake_ffmpeg.runs) == 1

    def test_a_file_that_is_not_there_costs_nothing(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        button = Button(label="", rect=WIDE, style=style_of(image_path=tmp_path / "nowhere.png"))
        render(project_with(button), tmp_path / "out", bundled_fonts)
        assert fake_ffmpeg.runs == []

    def test_a_button_drawn_alone_keeps_what_it_is_given_to_keep(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "shared.png", 620, 110, "#FF0000")
        button = button_of(style_of(image_path=picture))
        kept: Decoded = {}
        for state in ButtonState:
            menus.draw_button(button, state, bundled_fonts, kept)
        assert len(fake_ffmpeg.runs) == 1
        assert len(kept) == 1
        for state in ButtonState:  # nothing given to keep, nothing kept
            menus.draw_button(button, state, bundled_fonts)
        assert len(fake_ffmpeg.runs) == 4


class TestTheBackgroundOfSeveralPages:
    def test_one_background_shared_by_two_menus_is_read_once(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "background.png", 320, 180, "#334455")
        background = Background(kind=BackgroundKind.IMAGE, image_path=picture, fit=FitMode.COVER)
        project = project_with(Button(label="Lire"), background=background)
        other = Menu(name="Autre", background=background, elements=[Button(label="Retour")])
        project.add_menu(other)
        other.buttons()[0].actions = project.menus[0].buttons()[0].actions
        render(project, tmp_path / "out", bundled_fonts)
        assert fake_ffmpeg.runs_for("background.png") == 1

    def test_a_picture_that_a_button_and_a_background_share_is_read_by_each_size(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "both.png", 320, 180, "#334455")
        background = Background(kind=BackgroundKind.IMAGE, image_path=picture)
        button = Button(label="", rect=WIDE, style=style_of(image_path=picture))
        picture_element = ImageElement(
            rect=Rect(900, 100, 620, 110), path=picture, fit=FitMode.COVER
        )
        render(
            project_with(button, picture_element, background=background),
            tmp_path / "o",
            bundled_fonts,
        )
        sizes = sorted(size for *_, size in fake_ffmpeg.runs)
        assert sizes == [(620, 110), (1920, 1080)]  # the button and the element: one size


class TestNothingIsKeptBetweenTwoDrawings:
    def project_of(self, tmp_path: Path) -> Project:
        picture = flat(tmp_path / "shared.png", 620, 110, "#FF0000")
        return project_with(Button(label="", rect=WIDE, style=style_of(image_path=picture)))

    def test_each_drawing_reads_the_picture_again(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        project = self.project_of(tmp_path)
        render(project, tmp_path / "one", bundled_fonts)
        render(project, tmp_path / "two", bundled_fonts)
        assert len(fake_ffmpeg.runs) == 2

    def test_a_picture_that_changes_between_two_drawings_is_drawn_as_it_is_then(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        project = self.project_of(tmp_path)
        render(project, tmp_path / "one", bundled_fonts)
        flat(tmp_path / "shared.png", 620, 110, "#00FF00")
        render(project, tmp_path / "two", bundled_fonts)
        first = (tmp_path / "one" / "menus").rglob("button01_normal.png")
        second = (tmp_path / "two" / "menus").rglob("button01_normal.png")
        assert next(first).read_bytes() != next(second).read_bytes()

    def test_what_is_kept_changes_nothing_of_what_is_written(
        self, tmp_path: Path, bundled_fonts: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        picture = halves(tmp_path / "halves.png", 200, 100, "#FF0000", "#0000FF")
        background = Background(kind=BackgroundKind.IMAGE, image_path=picture)
        project = project_with(
            Button(label="", rect=WIDE, style=style_of(image_path=picture)),
            Button(label="", rect=Rect(100, 300, 620, 110), style=style_of(image_path=picture)),
            background=background,
        )
        with_cache = render(project, tmp_path / "kept", bundled_fonts)
        real = menus.decode
        monkeypatch.setattr(
            menus, "decode", lambda path, fit, w, h, kept=None: real(path, fit, w, h)
        )
        without = render(project, tmp_path / "again", bundled_fonts)
        assert [path.name for path in with_cache] == [path.name for path in without]
        for one, other in zip(with_cache, without, strict=True):
            assert one.read_bytes() == other.read_bytes()


class TestDecode:
    def picture(self, tmp_path: Path) -> Path:
        return flat(tmp_path / "picture.png", 40, 20, "#FF0000")

    def test_a_picture_asked_again_is_read_once(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path, kept = self.picture(tmp_path), {}
        first = decode(path, FitMode.COVER, 40, 20, kept)
        assert decode(path, FitMode.COVER, 40, 20, kept) == first
        assert len(fake_ffmpeg.runs) == 1
        assert first is not None
        assert len(first) == 4 * 40 * 20

    def test_without_anything_to_keep_in_nothing_is_kept(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path = self.picture(tmp_path)
        decode(path, FitMode.COVER, 40, 20)
        decode(path, FitMode.COVER, 40, 20)
        assert len(fake_ffmpeg.runs) == 2

    @pytest.mark.parametrize(
        ("fit", "width", "height"),
        [(FitMode.CONTAIN, 40, 20), (FitMode.COVER, 80, 20), (FitMode.COVER, 40, 40)],
    )
    def test_another_fit_or_another_size_is_another_picture(
        self, fit: FitMode, width: int, height: int, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path, kept = self.picture(tmp_path), {}
        decode(path, FitMode.COVER, 40, 20, kept)
        decode(path, fit, width, height, kept)
        assert len(fake_ffmpeg.runs) == 2
        assert len(kept) == 2

    def test_a_file_that_is_written_again_is_read_again(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path, kept = self.picture(tmp_path), {}
        before = decode(path, FitMode.COVER, 40, 20, kept)
        later(flat(path, 40, 20, "#00FF00FF"))  # as large, and written later
        again = decode(path, FitMode.COVER, 40, 20, kept)
        assert len(fake_ffmpeg.runs) == 2
        assert again != before

    def test_a_file_changed_at_another_time_but_as_large_is_read_again(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path, kept = self.picture(tmp_path), {}
        status = path.stat()
        decode(path, FitMode.COVER, 40, 20, kept)
        os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns + 5_000_000_000))
        decode(path, FitMode.COVER, 40, 20, kept)
        assert len(fake_ffmpeg.runs) == 2

    @pytest.mark.parametrize("name", ["a%d.png", "a%03d.png", "shot%d%%.png"])
    def test_a_name_that_ffmpeg_takes_for_a_sequence_is_read_as_the_file_it_is(
        self, name: str, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path = flat(tmp_path / name, 40, 20, "#FF0000")
        pixels = decode(path, FitMode.COVER, 40, 20)
        assert pixels is not None
        assert len(pixels) == 4 * 40 * 20
        first, second = fake_ffmpeg.commands
        assert "-pattern_type" not in first
        assert second[second.index("-pattern_type") : second.index("-pattern_type") + 2] == [
            "-pattern_type",
            "none",
        ]

    def test_a_name_without_a_sequence_in_it_is_read_once_whatever_it_holds(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        good = flat(tmp_path / "50%.png", 40, 20, "#FF0000")
        assert decode(good, FitMode.COVER, 40, 20) is not None
        assert len(fake_ffmpeg.runs) == 1
        assert "-pattern_type" not in fake_ffmpeg.commands[0]

    def test_a_file_that_is_no_picture_is_tried_once_more_only_if_its_name_has_a_percent_sign(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        plain, odd = tmp_path / "broken.png", tmp_path / "broken%d.png"
        for path in (plain, odd):
            path.write_text("not a picture", encoding="utf-8")
        assert decode(plain, FitMode.COVER, 40, 20) is None
        assert len(fake_ffmpeg.runs) == 1
        assert decode(odd, FitMode.COVER, 40, 20) is None
        assert len(fake_ffmpeg.runs) == 3

    def test_a_file_whose_reading_takes_too_long_is_not_tried_once_more(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        fake_ffmpeg.hangs.add("slow%d.png")
        assert (
            decode(flat(tmp_path / "slow%d.png", 40, 20, "#FF0000"), FitMode.COVER, 40, 20) is None
        )
        assert len(fake_ffmpeg.runs) == 1

    def test_a_file_whose_status_cannot_be_read_is_not_there_and_is_not_kept(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        class Denied(type(Path())):  # type: ignore[misc]
            def stat(self, **options: object) -> os.stat_result:
                raise PermissionError(13, "denied")

        path, kept = Denied(self.picture(tmp_path)), {}
        assert decode(path, FitMode.COVER, 40, 20, kept) is None
        assert kept == {}
        assert fake_ffmpeg.runs == []

    def test_a_picture_that_ffmpeg_cannot_read_is_kept_as_one_that_cannot_be_read(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path = tmp_path / "broken.png"
        path.write_text("not a picture", encoding="utf-8")
        kept: Decoded = {}
        assert decode(path, FitMode.COVER, 40, 20, kept) is None
        assert decode(path, FitMode.COVER, 40, 20, kept) is None
        assert len(fake_ffmpeg.runs) == 1
        assert list(kept.values()) == [None]

    @pytest.mark.parametrize("size", [(0, 20), (40, 0), (-1, 20)])
    def test_there_is_nothing_to_read_for_a_picture_of_no_size(
        self, size: tuple[int, int], tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        assert decode(self.picture(tmp_path), FitMode.COVER, *size) is None
        assert fake_ffmpeg.runs == []

    def test_no_more_is_kept_than_the_room_given(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Two pictures of 3200 bytes fit in 6400 exactly, a third does not: it is read again
        each time, and is the same picture as the others.
        """
        monkeypatch.setattr(picture_decode, "BUDGET", 6400)
        paths = [
            flat(tmp_path / f"{name}.png", 40, 20, color)
            for name, color in (("a", "#FF0000"), ("b", "#00FF00"), ("c", "#0000FF"))
        ]
        kept: Decoded = {}
        first = [decode(path, FitMode.COVER, 40, 20, kept) for path in paths]
        assert len(kept) == 2
        assert sum(len(each or b"") for each in kept.values()) == 6400
        again = [decode(path, FitMode.COVER, 40, 20, kept) for path in paths]
        assert again == first
        assert len(fake_ffmpeg.runs) == 4  # a and b once, c twice

    def test_ffmpeg_is_given_a_time(self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg) -> None:
        decode(self.picture(tmp_path), FitMode.COVER, 40, 20)
        (options,) = fake_ffmpeg.options
        assert options["timeout"] == picture_decode.TIMEOUT_S > 0

    def test_a_picture_of_a_hanging_ffmpeg_is_one_that_cannot_be_read(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        fake_ffmpeg.hangs.add("picture.png")
        kept: Decoded = {}
        assert decode(self.picture(tmp_path), FitMode.COVER, 40, 20, kept) is None
        assert list(kept.values()) == [None]

    def test_there_is_no_picture_where_there_is_no_file_to_name(
        self, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        assert decode(None, FitMode.COVER, 40, 20, {}) is None
        assert fake_ffmpeg.runs == []

    def test_a_folder_is_not_a_picture_and_is_not_asked_of_ffmpeg(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        kept: Decoded = {}
        assert decode(tmp_path, FitMode.COVER, 40, 20, kept) is None
        assert fake_ffmpeg.runs == []
        assert kept == {}

    def test_two_files_that_look_alike_are_two_pictures(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        """Another name, the same size and date: a copy is another file."""
        one = self.picture(tmp_path)
        other = tmp_path / "copy.png"
        other.write_bytes(one.read_bytes())
        os.utime(other, ns=(one.stat().st_atime_ns, one.stat().st_mtime_ns))
        kept: Decoded = {}
        decode(one, FitMode.COVER, 40, 20, kept)
        decode(other, FitMode.COVER, 40, 20, kept)
        assert len(fake_ffmpeg.runs) == 2

    def test_a_file_that_is_another_size_at_the_same_date_is_read_again(
        self, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path, kept = self.picture(tmp_path), {}
        first = path.stat()
        before = decode(path, FitMode.COVER, 40, 20, kept)
        halves(path, 400, 300, "#00FF00", "#0000FF")
        os.utime(path, ns=(first.st_atime_ns, first.st_mtime_ns))
        assert path.stat().st_size != first.st_size
        assert decode(path, FitMode.COVER, 40, 20, kept) != before
        assert len(fake_ffmpeg.runs) == 2

    @pytest.mark.parametrize("code", [0, 1])
    @pytest.mark.parametrize("length", [0, 1, 3199, 3201])
    def test_a_frame_that_is_not_whole_is_a_picture_that_cannot_be_read(
        self,
        code: int,
        length: int,
        tmp_path: Path,
        fake_ffmpeg: FakeFfmpeg,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def gives(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(command, code, b"\x01" * length, b"")

        monkeypatch.setattr(subprocess, "run", gives)
        assert decode(self.picture(tmp_path), FitMode.COVER, 40, 20) is None

    def test_a_whole_frame_of_a_failed_run_is_not_a_picture(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def gives(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(command, 1, b"\x01" * 3200, b"")

        monkeypatch.setattr(subprocess, "run", gives)
        assert decode(self.picture(tmp_path), FitMode.COVER, 40, 20) is None

    def test_a_whole_frame_is_the_picture(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def gives(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(command, 0, b"\x01" * 3200, b"")

        monkeypatch.setattr(subprocess, "run", gives)
        assert decode(self.picture(tmp_path), FitMode.COVER, 40, 20) == b"\x01" * 3200

    @pytest.mark.parametrize(
        ("fit", "filters"),
        [
            (FitMode.STRETCH, "scale=40:20"),
            (FitMode.COVER, "scale=40:20:force_original_aspect_ratio=increase,crop=40:20"),
            (
                FitMode.CONTAIN,
                "scale=40:20:force_original_aspect_ratio=decrease,pad=40:20:-1:-1:color=black@0",
            ),
        ],
    )
    def test_the_command_that_reads_a_picture(
        self, fit: FitMode, filters: str, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        """One frame, raw, four bytes a pixel, the colors multiplied by the opacity; the
        orientation that a photograph carries is not applied, as Qt does not apply it.
        """
        path = self.picture(tmp_path)
        decode(path, fit, 40, 20)
        (command,) = fake_ffmpeg.commands
        assert command == [
            FFMPEG, "-v", "error", "-nostdin", "-noautorotate", "-i", str(path),
            "-vf", f"format=gbrap,premultiply=inplace=1,{filters}", "-frames:v", "1",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ]  # fmt: skip
