"""Native 1080i on a disc of the format that has none (720, EXPERIMENTAL): refused whatever the
video and the rate of the disc, with the reason said; on a 1080 disc the judgments are the ones
that they have always been.
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv.field_coding import (
    BUILT_ORDER,
    FIELD_RATES,
    disc_note,
    field_coding_for,
    field_coding_problems,
    fields_built,
)
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    FieldOrder,
    FrameRate,
    Project,
    ScanType,
    Title,
    VideoFormat,
)

from .film_support import analyze_film

#: Every rate that a disc of either format can be at, and one that neither has.
DISC_RATES = (FPS_23_976, FPS_24, FPS_25, FPS_29_97, FPS_50, FPS_59_94)
REASON_720 = "disque 720p : le 1080i natif n'existe qu'à 25 ou 29.97 i/s sur un disque 1080"


def interlaced_film(project: Project, rate: FrameRate = FPS_25, **video: object) -> Title:
    """The film as a 1920x1080 interlaced 4:2:0 video at ``rate``, which keeps its fields."""
    changes: dict[str, object] = {
        "frame_rate": rate,
        "scan": ScanType.INTERLACED,
        "field_order": FieldOrder.TFF,
    }
    film = analyze_film(project, **{**changes, **video})  # type: ignore[arg-type]
    film.deinterlace = Deinterlace.FIELDS
    return film


def progressive_film(project: Project, rate: FrameRate = FPS_50, **video: object) -> Title:
    """The film as a progressive 4:2:0 video at ``rate``, whose fields the title builds."""
    film = analyze_film(project, frame_rate=rate, **video)  # type: ignore[arg-type]
    film.deinterlace = Deinterlace.FIELDS
    return film


class TestADisc720HasNoFields:
    @pytest.mark.parametrize("rate", DISC_RATES, ids=str)
    def test_a_video_that_would_keep_its_fields_on_1080_does_not_on_720(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        # the video is made for the disc as the 1080 judgment wants it: the format alone refuses
        film = interlaced_film(sample_project, rate)
        assert field_coding_problems(film, rate, VideoFormat.HD_720) == [REASON_720]
        assert field_coding_for(film, rate, VideoFormat.HD_720) is None
        assert not fields_built(film, rate, VideoFormat.HD_720)

    @pytest.mark.parametrize("rate", DISC_RATES, ids=str)
    def test_the_format_is_the_one_reason_whatever_else_is_wrong_with_the_video(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film = interlaced_film(
            sample_project, FPS_59_94, width=1280, height=720, pixel_format="yuv422p"
        )
        film.media.video.field_order = None  # type: ignore[union-attr]
        # on 1080 these are four reasons (disc rate aside); on 720 there is the one that matters
        assert field_coding_problems(film, rate, VideoFormat.HD_720) == [REASON_720]

    def test_it_is_refused_without_a_disc_rate_too(self, sample_project: Project) -> None:
        film = interlaced_film(sample_project)
        assert field_coding_problems(film, None, VideoFormat.HD_720) == [REASON_720]
        assert field_coding_for(film, None, VideoFormat.HD_720) is None

    def test_the_reason_names_the_format_and_what_a_1080_disc_has(self) -> None:
        assert "720p" in REASON_720 and "25 ou 29.97" in REASON_720 and "1080" in REASON_720

    @pytest.mark.parametrize("mode", list(Deinterlace), ids=lambda mode: mode.value)
    @pytest.mark.parametrize("rate", [FPS_25, FPS_50], ids=str)
    def test_no_choice_of_the_title_gives_fields_on_720(
        self, sample_project: Project, mode: Deinterlace, rate: FrameRate
    ) -> None:
        film = interlaced_film(sample_project, rate)
        film.deinterlace = mode
        assert field_coding_for(film, rate, VideoFormat.HD_720) is None
        assert not fields_built(film, rate, VideoFormat.HD_720)

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94], ids=str)
    def test_fields_are_not_built_from_a_progressive_video_either(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film = progressive_film(sample_project, rate)
        assert field_coding_for(film, rate, VideoFormat.HD_720) is None
        assert not fields_built(film, rate, VideoFormat.HD_720)
        assert field_coding_problems(film, rate, VideoFormat.HD_720) == [REASON_720]

    @pytest.mark.parametrize("rate", DISC_RATES, ids=str)
    def test_a_disc_720_is_not_declared_as_1080i(self, rate: FrameRate) -> None:
        # on a 1080 disc this note is the one of the rates 25 and 29.97
        assert disc_note(rate, VideoFormat.HD_720) is None


class TestADisc1080IsJudgedAsBefore:
    """The format argument is not needed for a 1080 disc, and giving it changes nothing."""

    @pytest.mark.parametrize("rate", DISC_RATES, ids=str)
    def test_the_judgments_are_the_same_with_and_without_the_format(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        for film in (interlaced_film(sample_project, rate), progressive_film(sample_project, rate)):
            for disc in (*DISC_RATES, None):
                assert field_coding_problems(film, disc) == field_coding_problems(
                    film, disc, VideoFormat.HD_1080
                )
                assert field_coding_for(film, disc) == field_coding_for(
                    film, disc, VideoFormat.HD_1080
                )
                assert fields_built(film, disc) == fields_built(film, disc, VideoFormat.HD_1080)
        assert disc_note(rate) == disc_note(rate, VideoFormat.HD_1080)

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97], ids=str)
    def test_the_same_video_keeps_its_fields_on_1080(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film = interlaced_film(sample_project, rate)
        assert field_coding_problems(film, rate, VideoFormat.HD_1080) == []
        assert field_coding_for(film, rate, VideoFormat.HD_1080) is FieldOrder.TFF
        assert not fields_built(film, rate, VideoFormat.HD_1080)

    def test_a_progressive_video_at_twice_the_rate_gets_built_fields_on_1080_only(
        self, sample_project: Project
    ) -> None:
        film = progressive_film(sample_project, FPS_50)
        assert field_coding_for(film, FPS_25, VideoFormat.HD_1080) is BUILT_ORDER
        assert fields_built(film, FPS_25, VideoFormat.HD_1080)
        assert field_coding_for(film, FPS_25, VideoFormat.HD_720) is None
        assert not fields_built(film, FPS_25, VideoFormat.HD_720)
        # a video at the very rate of the disc has no pictures to spare for the second field
        film = progressive_film(sample_project, FPS_25)
        assert field_coding_for(film, FPS_25, VideoFormat.HD_1080) is None

    @pytest.mark.parametrize("rate", sorted(FIELD_RATES, key=lambda each: each.value), ids=str)
    def test_a_disc_at_a_rate_of_fields_is_declared_1080i(self, rate: FrameRate) -> None:
        note = disc_note(rate, VideoFormat.HD_1080)
        assert note is not None
        code, text = note
        assert code == "disc.frame_rate_interlaced" and "1080i" in text

    def test_a_disc_at_23_976_has_no_such_note(self) -> None:
        assert disc_note(FPS_23_976, VideoFormat.HD_1080) is None
