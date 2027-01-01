"""Real discs whose buttons play several titles one after the other (real ffmpeg, x264 and
``bdmvkit``, the draft preset), read back by the independent judges of
``bdstyler.diagnostics``: they run the commands of the buttons and of the titles, registers
included, from each button to the end of the last movie.

Nothing has been tried on a player.
"""

from __future__ import annotations

import copy
import shutil
import struct
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import title_sequences
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    Menu,
    Navigation,
    Project,
    Rect,
    SubtitleTrack,
    Title,
)

from .copy_support import has_libx264

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]


def make_source(path: Path, tone: int) -> Path:
    """A small real movie of 2 s: 640×360, one sound track, coded by x264."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=2",
        "-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate=48000:duration=2",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    return path


def subtitles(root: Path, language: str) -> SubtitleTrack:
    path = root / f"{language}.srt"
    path.write_text("1\n00:00:00,200 --> 00:00:01,500\n…\n", encoding="utf-8")
    return SubtitleTrack(path=path, language=language)


def in_turn(*titles: Title) -> Action:
    return Action(kind=ActionKind.PLAY_TITLES, title_ids=[title.id for title in titles])


def stacked(buttons: list[Button]) -> list[Button]:
    """The buttons one under the other, linked by the arrows."""
    for place, button in enumerate(buttons):
        button.rect = Rect(160, 80 + 100 * place, 600, 80)
        up = buttons[place - 1].id if place else None
        down = buttons[place + 1].id if place + 1 < len(buttons) else None
        button.navigation = Navigation(up=up, down=down)
    return buttons


def project_of(root: Path) -> Project:
    """Three titles (the second goes on to the first one once it ends, two with subtitles),
    "Play all" with and without subtitles, a button for one title, a chapter button, and a
    pop-up menu over the first title that plays lists too.
    """
    sources = [make_source(root / f"{n}.mkv", 300 + 100 * n) for n in (1, 2, 3)]
    project = Project.new("Tout lire")
    for number, source in enumerate(sources, 1):
        title = Title(name=f"Titre {number}", source_path=source, media=probe_media(source))
        project.add_title(title)
    first, second, third = project.titles
    for title in (first, second):
        title.subtitle_tracks = [subtitles(root, "fre"), subtitles(root, "eng")]
    second.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=first.id)
    french = Action(kind=ActionKind.SET_SUBTITLE, stream_number=2)
    buttons = [
        Button(id="all", label="Tout lire", actions=[in_turn(first, second, third)]),
        Button(id="vost", label="Tout lire sous-titré", actions=[french, in_turn(first, second)]),
        Button(
            id="two",
            label="Titre 2",
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)],
        ),
        Button(
            id="chapter",
            label="Chapitre",
            actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=first.id, chapter_number=2)],
        ),
    ]
    project.menus[0].elements.extend(stacked(buttons))
    project.menus[0].default_button_id = "all"
    popup = [
        Button(id="on", label="La suite", actions=[in_turn(second, third)]),
        Button(id="again", label="Tout relire", actions=[in_turn(first, second, third)]),
        Button(id="close", label="Fermer"),
    ]
    first.popup = Menu(name="Pop-up", elements=stacked(popup))
    first.popup.default_button_id = "on"
    first.chapters = [Chapter(time_ms=0, name="A"), Chapter(time_ms=1000, name="B")]
    return project


@dataclass
class Written:
    """What was asked of the disc, and the disc read back."""

    expected: semantics.ExpectedDisc
    disc: dict[str, Any]


@pytest.fixture(scope="module")
def written(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Written:
    """The disc of the project, written through the pipeline of the application."""
    root = tmp_path_factory.mktemp("play-all")
    settings = CompileSettings(root / "disc", None, draft=True)
    job = prepare(
        project_of(root),
        settings,
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Written(expectations_from_plan(job.plan), bdparse.read_disc(settings.disc_dir))


@pytest.fixture(scope="module")
def checked(written: Written) -> list[str]:
    """What the judges have checked of the disc: none of it may fail."""
    checks = semantics.check_disc(written.expected, written.disc)
    assert semantics.failures(checks) == []
    return [check.text for check in checks]


def buttons_of(node: Any) -> Iterator[dict[str, Any]]:
    """The buttons of the interactive menus of a disc read back."""
    if isinstance(node, dict):
        if "neighbors" in node and "commands" in node:
            yield node
        for value in node.values():
            yield from buttons_of(value)
    elif isinstance(node, list):
        for value in node:
            yield from buttons_of(value)


def texts_about(checked: list[str], start: str) -> list[str]:
    return [text for text in checked if text.startswith(start)]


class TestADiscThatPlaysSeveralTitles:
    def test_the_menu_buttons_play_their_lists(self, checked: list[str]) -> None:
        assert (
            "menu Menu principal / 'Tout lire': plays title:1, title:2, title:3, menu:"
            in " ".join(checked)
        )

    def test_the_titles_alone_keep_their_end_actions(self, checked: list[str]) -> None:
        assert "title 2: end: -> title:1 (expected title:1)" in checked
        assert texts_about(checked, "First Playback") and texts_about(checked, "title 1: end:")

    def test_the_buttons_of_one_title_end_as_alone(self, checked: list[str]) -> None:
        assert any(
            text.startswith("menu Menu principal / 'Titre 2': the movie ends as alone")
            for text in checked
        )

    def test_the_pop_up_menu_plays_its_lists(self, checked: list[str]) -> None:
        assert any("'La suite': plays title:2, title:3" in text for text in checked)
        assert any("'Tout relire': plays title:1, title:2, title:3" in text for text in checked)

    def test_the_judges_see_a_list_played_in_another_order(self, written: Written) -> None:
        menu = written.expected.menus[0]
        all_of_them, *others = menu.buttons
        wrong = replace(all_of_them, sequence=(1, 3, 2))
        menus = (replace(menu, buttons=(wrong, *others)),)
        checks = semantics.check_disc(replace(written.expected, menus=menus), written.disc)
        assert any(
            text.startswith("menu Menu principal / 'Tout lire': plays")
            for text in semantics.failures(checks)
        )

    def test_the_judges_see_a_button_that_keeps_the_list_being_played(
        self, written: Written
    ) -> None:
        hdmv = pytest.importorskip("bdmvkit.hdmv")
        clear = struct.unpack(">III", hdmv.move(title_sequences.SEQUENCE_REGISTER, 0))
        disc = copy.deepcopy(written.disc)
        buttons = list(buttons_of(disc))
        assert any(clear in button["commands"] for button in buttons)
        for button in buttons:
            button["commands"] = [each for each in button["commands"] if each != clear]
        failed = semantics.failures(semantics.check_disc(written.expected, disc))
        assert any("as alone" in text for text in failed)
