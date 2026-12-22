"""Buttons that show pictures, from project to disc with the real libraries (issue 18, since 2.1.0).

It proves what the chain keeps of the pictures: the stream of a menu read back by the independent
judges of ``bdstyler.diagnostics`` holds the pictures that were asked, as close as the 254 colors
of the page let them be. It does NOT prove that a player shows them: not tried on a player yet.
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.menu_palette import COARSE_ABOVE, MAX_COLORS
from bdstyler.bdmv.plan import DiscPlan, plan_from_json
from bdstyler.core.project_io import save_project
from bdstyler.diagnostics import bdparse, ig_pictures, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ButtonState,
    ButtonStyle,
    FitMode,
    Menu,
    Project,
    Rect,
    StateStyle,
    Title,
)

from .test_disc_pipeline import Built, build_disc, judge, make_source, rgba_picture
from .test_disc_without_qt import ANDROID_PYTHON, COMPILE

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

WIDTH, HEIGHT = 620, 110
BACKGROUNDS = ((0, 0, 0), (255, 255, 255))
CLEAR = "#00000000"
FILL = (0x1F, 0x29, 0x37)  # the fill of the default look of a button: #1F2937, 80 % opaque
#: What 254 colors keep of two pictures of 128,000 colors, measured through this chain (issue 18):
#: the worst difference of a channel was 39 and the mean difference 7.1 to 8.0 over every channel
#: of every pixel (the colors of these pictures run through 240 of the 255 levels of each channel,
#: far wider than a photograph does). The bounds below leave about a fifth.
WORST_LEVELS, MEAN_LEVELS = 48, 9.6


def bars(path: Path, first: int, count: int) -> Path:
    """A flat logo on a transparent background: ``count`` bars of 6 pixels, each of a color of
    its own (a different one from ``first`` on), without antialiasing."""
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    for number in range(count):
        k = first + number  # the red of 37 k is different for each k below 256
        painter.fillRect(
            20 + 6 * number, 15, 6, 80, QColor(37 * k % 256, 91 * k % 256, 40 + k, 255)
        )
    painter.end()
    assert image.save(str(path))
    return path


def smooth(path: Path, seed: int) -> Path:
    """A picture of colors that change slowly, as the sky of a photograph does (no two colors
    next to each other are far apart, and there are tens of thousands of them)."""
    data = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            data += bytes(
                (
                    round(128 + 120 * math.sin(x / 70 + seed)),
                    round(128 + 120 * math.sin(y / 30 + x / 210 + 2 * seed)),
                    round(128 + 120 * math.sin((x + 2 * y) / 90 - seed)),
                    255,
                )
            )
    rgba = QImage(bytes(data), WIDTH, HEIGHT, 4 * WIDTH, QImage.Format.Format_RGBA8888)
    assert rgba.copy().save(str(path))
    return path


def only_picture(
    shared: Path | None = None, states: Sequence[Path | None] = (None,) * 3
) -> ButtonStyle:
    """A button that is its picture and nothing else (no fill, border or corner), the same in
    the three states (``shared``) or one for each (``states``)."""
    normal, selected, activated = (StateStyle(fill=CLEAR, image_path=path) for path in states)
    return ButtonStyle(
        normal=normal, selected=selected, activated=activated, corner_radius=0, image_path=shared
    )


def project_of(film: Path, *menus: Sequence[ButtonStyle], label: str = "") -> Project:
    """A project whose menus hold one button of the given style per style, one under the other
    (without a label, which would be drawn over a picture)."""
    project = Project.new("Images")
    title = Title(name="Film", source_path=film)
    project.add_title(title)
    for number, styles in enumerate(menus):
        if number:
            project.add_menu(Menu(name=f"Menu {number + 1}"))
        for line, style in enumerate(styles):
            project.menus[number].elements.append(
                Button(
                    id=f"b{number}{line}",
                    label=label,
                    rect=Rect(160, 100 + 130 * line, WIDTH, HEIGHT),
                    style=style,
                    actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
                )
            )
    return project


@dataclass
class Art:
    film: Path
    logo: Path  # shared by the three states of a button
    three: tuple[Path, Path, Path]  # one for each state of another
    skies: tuple[Path, Path]  # two buttons of smooth colors


@pytest.fixture(scope="module")
def art(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Art:
    root = tmp_path_factory.mktemp("art")
    film = root / "film.mkv"
    make_source(film, 3, 440, 880)
    return Art(
        film,
        bars(root / "logo.png", 0, 60),  # 60 + 3 x 50 colors: 210 of the 254 of the page
        (
            bars(root / "a.png", 60, 50),
            bars(root / "b.png", 110, 50),
            bars(root / "c.png", 160, 50),
        ),
        (smooth(root / "sky1.png", 1), smooth(root / "sky2.png", 3)),
    )


@pytest.fixture(scope="module")
def pictures(tmp_path_factory: pytest.TempPathFactory, art: Art) -> Built:
    """One disc, two menus: the first with the flat pictures, the second with the smooth ones."""
    flat = [only_picture(shared=art.logo), only_picture(states=art.three)]
    photos = [
        only_picture(shared=art.skies[0]),
        only_picture(states=(art.skies[1], art.skies[0], art.skies[1])),
    ]
    return build_disc(tmp_path_factory.mktemp("pictures"), project_of(art.film, flat, photos))


def stream(disc: Path, plan: DiscPlan, number: int) -> list[dict[str, Any]]:
    """The segments of the IG stream of the clip of menu ``number``."""
    clip = (
        disc / "BDMV" / "STREAM" / f"{plan.menu_title_number(plan.menus[number].number):05d}.m2ts"
    )
    return bdparse.read_m2ts(clip)["ig_segments"]  # type: ignore[no-any-return]


def differences(
    disc: Path, plan: DiscPlan, project: Project, number: int
) -> list[ig_pictures.Difference]:
    """The picture of each state of each button of menu ``number``, as its stream shows it,
    compared with the picture that was asked, over a black and a white background."""
    segments = stream(disc, plan, number)
    page = bdparse.summarize_ig(segments)["ics"]["pages"][0]
    shown = ig_pictures.pictures(segments, page["palette_id"])
    written = [button for group in page["bogs"] for button in group["buttons"]]
    buttons = [e for e in project.menus[number].elements if isinstance(e, Button)]
    found = []
    for button, ids in zip(buttons, written, strict=True):
        for state in ButtonState:
            path = button.style.image_for(state)
            assert path is not None
            found += [
                ig_pictures.compare(shown[ids[state.value]["start"]], rgba_picture(path), color)
                for color in BACKGROUNDS
            ]
    assert len(found) == 12  # 2 buttons x 3 states x 2 backgrounds
    return found


def within_bounds(disc: Path, plan: DiscPlan, project: Project) -> None:
    """The 254 colors and the transparent one: the palette of the smooth menu, and what it keeps."""
    (palette,) = bdparse.summarize_ig(stream(disc, plan, 1))["palettes"]
    assert palette["max_index"] < semantics.TRANSPARENT_ENTRY  # no color in entry 255
    assert palette["entries"] <= MAX_COLORS + 1
    found = differences(disc, plan, project, 1)
    assert max(d.maximum for d in found) <= WORST_LEVELS
    assert max(d.mean for d in found) <= MEAN_LEVELS


def colors_of(paths: Sequence[Path]) -> set[bytes]:
    """The different colors of pictures that are all opaque, or fully transparent."""
    found = set()
    for path in paths:
        rgba = rgba_picture(path).rgba
        found |= {rgba[start : start + 4] for start in range(0, len(rgba), 4)}
    return found


class TestFewColors:
    def test_the_pictures_of_a_menu_that_fit_the_palette_are_kept_as_they_are(
        self, pictures: Built, art: Art
    ) -> None:
        """210 colors in 8 pictures that share one palette: nothing is dropped or merged."""
        assert len(colors_of([art.logo, *art.three])) == 211  # the 210 and the transparent one
        found = differences(pictures.disc, pictures.plan, pictures.project, 0)
        assert max(d.maximum for d in found) <= 4  # the rounding of BT.709 only

    def test_the_judges_accept_the_disc_and_its_image(self, pictures: Built) -> None:
        assert len(judge(pictures.plan, pictures.disc, pictures.iso.path)) >= 70


class TestPhotographs:
    def test_the_smooth_pictures_are_far_over_the_colors_that_are_chosen_among(
        self, art: Art
    ) -> None:
        assert len(colors_of(art.skies)) > 2 * COARSE_ABOVE

    def test_the_palette_keeps_its_bounds_and_the_pictures_stay_close(
        self, pictures: Built
    ) -> None:
        within_bounds(pictures.disc, pictures.plan, pictures.project)


class TestWithoutQt:
    def test_the_pictures_are_written_and_read_back_as_with_qt(
        self, pictures: Built, tmp_path: Path
    ) -> None:
        save_project(pictures.project, tmp_path / "project.bdstyler")
        done = subprocess.run(
            [sys.executable, "-c", COMPILE],
            capture_output=True, text=True, timeout=600, check=False, cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
        )  # fmt: skip
        assert done.returncode == 0, done.stderr
        plan = plan_from_json((tmp_path / "plan.json").read_text(encoding="utf-8"))
        disc = tmp_path / "DISC"
        assert plan.menus[0].buttons[0].images == pictures.plan.menus[0].buttons[0].images
        checks = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(disc))
        assert semantics.failures(checks) == []
        assert max(d.maximum for d in differences(disc, plan, pictures.project, 0)) <= 4
        within_bounds(disc, plan, pictures.project)


class TestWithoutPicture:
    def test_a_button_without_picture_is_written_as_before_whatever_the_rest_says(
        self, tmp_path_factory: pytest.TempPathFactory, art: Art
    ) -> None:
        """No picture asked for (the default), none asked for in every place (with another fit
        than the default), or a picture whose file is not there: the same box in the same stream.
        """
        explicit = ButtonStyle(image_path=None, image_fit=FitMode.CONTAIN)
        for state in ButtonState:
            explicit.for_state(state).image_path = None
        missing = ButtonStyle(image_path=art.film.parent / "absent.png")
        streams = []
        for style in (ButtonStyle(), explicit, missing):
            project = project_of(art.film, [style], label="Lire")
            built = build_disc(tmp_path_factory.mktemp("box"), project)
            segments = stream(built.disc, built.plan, 0)
            streams.append([(s["type"], s["payload"]) for s in segments])
            # ... and that box is the one of the style, as the page of the stream shows it: the
            # translucent fill (#1F2937CC) well inside the border and the rounded corners
            page = bdparse.summarize_ig(segments)["ics"]["pages"][0]
            ids = page["bogs"][0]["buttons"][0][ButtonState.NORMAL.value]["start"]
            rgba = ig_pictures.pictures(segments, page["palette_id"])[ids].rgba
            pixel = rgba[4 * (55 * WIDTH + 20) :][:4]
            assert pixel[3] == 204
            assert all(abs(a - b) <= 4 for a, b in zip(pixel[:3], FILL, strict=True)), tuple(pixel)
        assert streams[0] == streams[1] == streams[2]
        assert len(streams[0]) >= 4  # ICS, PDS, ODS, END: a stream was compared
