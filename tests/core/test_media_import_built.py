"""The report of the analysis for a title whose fields are built from the pictures of a progressive
video (EXPERIMENTAL): what is said of its rate and of its fields, as the plan decides it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core.media_import import describe_title
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    AudioStreamInfo,
    Deinterlace,
    EncodingMode,
    FrameRate,
    MediaInfo,
    Title,
    VideoStreamInfo,
)

FILM = Path("films/film.mkv")
FPS_60 = FrameRate(60)

BUILT = (
    "Désentrelacement : 1080i natif, trames fabriquées à partir des images de la source "
    "(expérimental)"
)


def report(
    rate: FrameRate | None,
    disc: FrameRate | None,
    mode: Deinterlace = Deinterlace.FIELDS,
    encoding: EncodingMode = EncodingMode.AUTO,
    **video: object,
) -> list[str]:
    """The report of a progressive 1920x1080 4:2:0 movie at ``rate`` on a disc at ``disc``."""
    stream = VideoStreamInfo(
        index=0,
        codec="h264",
        profile="High",
        level="4.1",
        width=1920,
        height=1080,
        frame_rate=rate,
        average_frame_rate=rate,
        pixel_format="yuv420p",
    )
    for name, value in video.items():
        setattr(stream, name, value)
    info = MediaInfo(
        path=FILM,
        container="matroska,webm",
        duration_ms=3_600_000,
        video=stream,
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000)],
    )
    title = Title(name="Film", source_path=FILM, media=info, deinterlace=mode, encoding=encoding)
    return describe_title(title, disc)


def line_of(lines: list[str], start: str) -> str | None:
    found = [line for line in lines if line.startswith(start)]
    assert len(found) <= 1
    return found[0] if found else None


def cadence(lines: list[str]) -> str | None:
    return line_of(lines, "Cadence :")


def fields(lines: list[str]) -> str | None:
    return line_of(lines, "Désentrelacement")


class TestWhenTheyAreBuilt:
    @pytest.mark.parametrize(
        ("rate", "disc", "source", "positions"),
        [
            (FPS_50, FPS_25, "50", "50"),
            (FPS_59_94, FPS_29_97, "59.94", "59.94"),
            (FPS_60, FPS_29_97, "60.000", "59.94"),
        ],
    )
    def test_the_rate_and_the_fields_are_told_as_what_they_are(
        self, rate: FrameRate, disc: FrameRate, source: str, positions: str
    ) -> None:
        lines = report(rate, disc)
        assert fields(lines) == BUILT
        assert cadence(lines) == (
            f"Cadence : {source} i/s convertis en {disc.label} i/s pour le disque — "
            f"vraies trames, 1080i : {positions} positions de mouvement par seconde, la trame "
            "du haut en premier ; expérimental, non essayé sur une platine."
        )

    def test_the_rate_comes_after_the_video_and_before_the_fields(self) -> None:
        lines = report(FPS_50, FPS_25)
        video = next(i for i, line in enumerate(lines) if line.startswith("Vidéo :"))
        assert lines[video + 1] == cadence(lines) and lines[video + 2] == fields(lines)

    def test_nothing_is_said_of_dropped_pictures_or_of_kept_fields(self) -> None:
        text = "\n".join(report(FPS_50, FPS_25))
        for word in ("supprimée", "bwdif", "sont gardées", "copiée sans", "peigne"):
            assert word not in text, word

    @pytest.mark.parametrize("encoding", list(EncodingMode))
    def test_whatever_the_way_the_video_is_encoded(self, encoding: EncodingMode) -> None:
        # a copy is refused for the choice, so the video is encoded and built in every case
        lines = report(FPS_50, FPS_25, encoding=encoding)
        assert fields(lines) == BUILT and "vraies trames" in (cadence(lines) or "")
        assert "copiée sans" not in "\n".join(lines)

    def test_a_copy_asked_with_them_says_it_is_impossible_as_the_plan_does(self) -> None:
        # a 720p50 video is allowed on a disc, so a copy is asked for and refused for the choice
        lines = report(FPS_50, FPS_25, encoding=EncodingMode.REMUX, width=1280, height=720)
        text = "\n".join(lines)
        assert "ré-encodée, copie impossible : " in text and "; 1080i natif demandé" in text
        assert fields(lines) == BUILT and "copiée sans" not in text
        # the same video without the choice has no such reason
        other = "\n".join(
            report(FPS_50, FPS_25, Deinterlace.AUTO, EncodingMode.REMUX, width=1280, height=720)
        )
        assert "1080i natif demandé" not in other

    @pytest.mark.parametrize(
        "change",
        [
            {"width": 1280, "height": 720},
            {"pixel_format": "yuv422p"},
            {"width": 1920, "height": 800},
        ],
    )
    def test_the_size_and_the_colors_do_not_matter(self, change: dict[str, object]) -> None:
        assert fields(report(FPS_50, FPS_25, **change)) == BUILT


class TestWhenTheyAreNot:
    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.ON])
    def test_only_the_choice_builds_them_and_the_other_choices_are_told_what_they_lose(
        self, mode: Deinterlace
    ) -> None:
        lines = report(FPS_50, FPS_25, mode)
        assert BUILT not in lines
        text = cadence(lines)
        assert text is not None and "une image sur deux supprimée" in text
        # and that the choice of the title would keep all of the motion
        assert text.endswith("« 1080i natif (expérimental) » du titre garde tout le mouvement.")

    @pytest.mark.parametrize(
        ("rate", "disc", "reason"),
        [
            (FPS_25, FPS_25, "source à 25 i/s : un disque à 25 i/s demande une source"),
            (FPS_50, FPS_29_97, "source à 50 i/s : un disque à 29.97 i/s demande une source"),
            (None, FPS_25, "cadence de la source inconnue, le disque est à 25 i/s"),
            (FPS_50, FPS_23_976, "disque à 23.976 i/s, il faut 25 ou 29.97 i/s"),
            (FPS_50, None, "disque non précisé"),
        ],
    )
    def test_the_reason_is_said_and_nothing_is_built(
        self, rate: FrameRate | None, disc: FrameRate | None, reason: str
    ) -> None:
        lines = report(rate, disc)
        text = fields(lines)
        assert text is not None and text.startswith("Désentrelacement : 1080i natif impossible (")
        assert reason in text and BUILT not in lines
        assert "vraies trames" not in "\n".join(lines)

    def test_the_conversion_that_is_done_instead_is_told_in_its_own_line(self) -> None:
        lines = report(FPS_50, FPS_29_97)
        text = cadence(lines)
        assert text is not None and "saccade visible" in text
        assert "garde tout le mouvement" not in text  # it could not be built either

    def test_a_disc_that_is_left_out_has_no_rate_to_judge(self) -> None:
        assert cadence(report(FPS_50, None)) is None


@pytest.mark.usefixtures("language")
@pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
def test_the_lines_are_translated(name: str) -> None:
    def lines() -> list[str]:
        built = report(FPS_50, FPS_25)
        refused = report(FPS_50, FPS_29_97)
        # file, container, video, then the rate and the fields
        return [built[3], built[4], refused[4]]

    assert i18n.install("fr") == "fr"
    french = lines()
    assert french[0].startswith("Cadence : ") and french[1] == BUILT
    assert french[2].startswith("Désentrelacement : 1080i natif impossible (")
    assert i18n.install(name) == name
    for line, original in zip(lines(), french, strict=True):
        assert line != original and "{" not in line
        assert line.split(":")[0] != original.split(":")[0]  # the name of the row too
    cadence_line, built_line, refused_line = lines()
    assert "1080i" in built_line and "1080i" in refused_line
    assert "50" in cadence_line and "25" in cadence_line  # the figures survive the translation
    for word in ("fabriquées", "vraies", "trames", "mouvement", "expérimental"):
        assert word not in cadence_line + built_line + refused_line, word  # nothing left in French
