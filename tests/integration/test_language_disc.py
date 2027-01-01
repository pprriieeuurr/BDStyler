"""Real discs whose buttons choose sound and subtitles by their language (real ffmpeg, x264 and
``bdmvkit``, the draft preset), read back by the independent judges of
``bdstyler.diagnostics``: they run the commands of the buttons and of the movies, registers
included, and read the PlayList that each movie then plays.

Nothing has been tried on a player.
"""

from __future__ import annotations

import dataclasses
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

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
    Menu,
    Navigation,
    Project,
    Rect,
    SubtitleTrack,
    Title,
    TrackSelection,
)

from .copy_support import has_libx264

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]


def make_source(path: Path, *languages: str) -> Path:
    """A small real movie of 2 s: 640×360, one sound track of each language, coded by x264."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=2",
    ]  # fmt: skip
    for number, _ in enumerate(languages):
        tone = f"sine=frequency={400 + 100 * number}:sample_rate=48000:duration=2"
        command += ["-f", "lavfi", "-i", tone]
    command += ["-map", "0:v"]
    for number, language in enumerate(languages):
        command += ["-map", f"{number + 1}:a", f"-metadata:s:a:{number}", f"language={language}"]
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path)]
    subprocess.run(command, check=True, timeout=120)
    return path


def subtitles(root: Path, language: str) -> SubtitleTrack:
    path = root / f"{language}.srt"
    path.write_text("1\n00:00:00,200 --> 00:00:01,500\n…\n", encoding="utf-8")
    return SubtitleTrack(path=path, language=language)


def title_of(root: Path, name: str, sounds: list[str], texts: list[str]) -> Title:
    source = make_source(root / f"{name}.mkv", *sounds)
    media = probe_media(source)
    title = Title(name=name, source_path=source, media=media)
    title.audio_tracks = [
        TrackSelection(stream_index=stream.index, language=stream.language)
        for stream in media.audio
    ]
    title.subtitle_tracks = [subtitles(root, language) for language in texts]
    return title


def stacked(buttons: list[Button]) -> list[Button]:
    """The buttons one under the other, linked by the arrows."""
    for place, button in enumerate(buttons):
        button.rect = Rect(160, 80 + 100 * place, 600, 80)
        up = buttons[place - 1].id if place else None
        down = buttons[place + 1].id if place + 1 < len(buttons) else None
        button.navigation = Navigation(up=up, down=down)
    return buttons


def sound_of(language: str) -> Action:
    return Action(kind=ActionKind.SET_AUDIO, language=language)


def text_of(language: str) -> Action:
    return Action(kind=ActionKind.SET_SUBTITLE, language=language)


def project_of(root: Path) -> Project:
    """A film in French and English, a bonus the other way round, another in English only that
    shows its English subtitles at start; buttons that choose languages (and one by number), and
    a pop-up menu over the film and the bonus that do too.
    """
    project = Project.new("Langues")
    film = title_of(root, "Film", ["fre", "eng"], ["fre", "eng"])
    bonus = title_of(root, "Bonus", ["eng", "fre"], ["eng", "fre"])
    other = title_of(root, "Autre", ["eng"], ["eng"])
    other.subtitle_tracks = [dataclasses.replace(other.subtitle_tracks[0], default=True)]
    for title in (film, bonus, other):
        project.add_title(title)
    buttons = [
        Button(id="vf", label="Français", actions=[sound_of("fre")]),
        Button(id="en", label="English", actions=[sound_of("eng")]),
        Button(id="st", label="Sous-titres", actions=[text_of("fre")]),
        Button(
            id="off",
            label="Sans",
            actions=[Action(kind=ActionKind.SET_SUBTITLE)],
        ),
        Button(
            id="one",
            label="Piste 1",
            actions=[Action(kind=ActionKind.SET_AUDIO, stream_number=1)],
        ),
        Button(
            id="vost",
            label="VOST",
            actions=[
                sound_of("eng"),
                text_of("fre"),
                Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id),
            ],
        ),
        Button(
            id="play",
            label="Film",
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
        ),
    ]
    project.menus[0].elements.extend(stacked(buttons))
    project.menus[0].default_button_id = "vf"
    for title in (film, bonus):
        popup = [
            Button(id="pvf", label="VF", actions=[sound_of("fre")]),
            Button(id="pst", label="EN", actions=[text_of("eng")]),
            Button(
                id="pgo",
                label="Autre",
                actions=[
                    sound_of("eng"),
                    Action(kind=ActionKind.JUMP_TITLE, title_id=other.id),
                ],
            ),
            Button(id="close", label="Fermer"),
        ]
        title.popup = Menu(name="Pop-up", elements=stacked(popup))
        title.popup.default_button_id = "pvf"
    return project


@dataclass
class Written:
    """What was asked of the disc, and the disc read back."""

    expected: semantics.ExpectedDisc
    disc: dict[str, Any]


@pytest.fixture(scope="module")
def written(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Written:
    """The disc of the project, written through the pipeline of the application."""
    root = tmp_path_factory.mktemp("languages")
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


class TestADiscThatChoosesLanguages:
    def test_the_judges_follow_the_choices(self, checked: list[str]) -> None:
        for text in (
            "menu Menu principal / 'Français': sound in fre kept by the movies",
            "menu Menu principal / 'Sous-titres': subtitles in fre kept by the movies",
            "menu Menu principal / 'VOST': sound in eng kept by the movies",
            "menu Menu principal / 'VOST': subtitles in fre kept by the movies",
        ):
            assert text in checked
        assert any("sound in fre listed first by what plays" in text for text in checked)
        for title in (1, 2):
            start = f"pop-up menu of title {title} / "
            assert start + "'VF': sound in fre kept by the movies" in checked
            assert start + "'EN': subtitles in eng kept by the movies" in checked

    def test_the_judges_see_another_order_of_the_languages(self, written: Written) -> None:
        film, bonus, other = written.expected.titles
        swapped = dataclasses.replace(bonus, sound_languages=tuple(reversed(bonus.sound_languages)))
        wrong = dataclasses.replace(written.expected, titles=(film, swapped, other))
        failed = semantics.failures(semantics.check_disc(wrong, written.disc))
        assert any("sound in fre" in text for text in failed)

    def test_the_judges_see_subtitles_of_another_language(self, written: Written) -> None:
        film, bonus, other = written.expected.titles
        swapped = dataclasses.replace(film, text_languages=tuple(reversed(film.text_languages)))
        wrong = dataclasses.replace(written.expected, titles=(swapped, bonus, other))
        failed = semantics.failures(semantics.check_disc(wrong, written.disc))
        assert any("subtitles in fre" in text for text in failed)
