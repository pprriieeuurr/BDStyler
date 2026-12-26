"""The frame rate of the disc that suits the videos: one table, one rule, shared by the desktop
(the suggestion of the Compile dialog) and by the Android application (the quick disc).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from bdstyler.core.disc_choices import DISC_RATES
from bdstyler.core.media_import import Analysis, disc_frame_rate, suggest_disc_frame_rate
from bdstyler.core.video_format import RATES
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    AudioStreamInfo,
    EncodingMode,
    FrameRate,
    MediaInfo,
    Project,
    Title,
    VideoFormat,
    VideoStreamInfo,
)

FPS_30 = FrameRate(30)
FPS_60 = FrameRate(60)


def info(rate: FrameRate | None, seconds: float = 60, *, video: bool = True) -> MediaInfo:
    """What ffprobe says of a file: one video at ``rate`` (or none) and some sound."""
    return MediaInfo(
        path=Path("clip.mp4"),
        container="mov,mp4,m4a,3gp,3g2,mj2",
        duration_ms=round(seconds * 1000),
        video=VideoStreamInfo(
            codec="h264", width=1920, height=1080, frame_rate=rate, average_frame_rate=rate
        )
        if video
        else None,
        audio=[AudioStreamInfo(codec="aac", channels=2)],
    )


def analysed(rate: FrameRate | None, seconds: float = 60) -> Analysis:
    return Analysis(Path("clip.mp4"), info=info(rate, seconds))


def title(rate: FrameRate | None, seconds: float = 60, *, source: bool = True) -> Title:
    """A title whose file was analysed; ``source=False``: a slot of a template."""
    return Title(
        name="Titre",
        source_path=Path("clip.mp4") if source else None,
        media=info(rate, seconds) if source else None,
    )


#: What a disc at the closest rate is for a video: the one of the table nearest to its own,
#: after one image out of two for as long as it goes above 40 images per second.
SUITED = [
    pytest.param(FPS_23_976, FPS_23_976, id="23.976"),
    pytest.param(FPS_24, FPS_23_976, id="24: the writer has no 24"),
    pytest.param(FPS_25, FPS_25, id="25"),
    pytest.param(FPS_29_97, FPS_29_97, id="29.97"),
    pytest.param(FPS_30, FPS_29_97, id="30: a phone"),
    pytest.param(FrameRate(48), FPS_23_976, id="48: halved to 24"),
    pytest.param(FPS_50, FPS_25, id="50: halved"),
    pytest.param(FPS_59_94, FPS_29_97, id="59.94: halved"),
    pytest.param(FPS_60, FPS_29_97, id="60: halved"),
    pytest.param(
        FrameRate(100), FPS_25, id="100: halved twice, to 25 (once gives 50, nearer 29.97)"
    ),
    pytest.param(FrameRate(120000, 1001), FPS_29_97, id="119.88: halved twice"),
    pytest.param(FrameRate(200), FPS_25, id="200: halved three times"),
    pytest.param(FrameRate(240), FPS_29_97, id="240: halved three times"),
    pytest.param(FrameRate(15), FPS_23_976, id="15: below the table, the nearest"),
    pytest.param(FrameRate(40), FPS_29_97, id="40: not above 40, not halved"),
    pytest.param(FrameRate(4001, 100), FPS_23_976, id="40.01: above 40, halved to 20"),
]


class TestTheRateOfTheDisc:
    @pytest.mark.parametrize(("rate", "expected"), SUITED)
    def test_the_rate_of_a_video_gives_the_nearest_rate_of_a_disc(
        self, rate: FrameRate, expected: FrameRate
    ) -> None:
        assert disc_frame_rate([analysed(rate)]) == expected
        assert expected in DISC_RATES  # whatever the video, a rate that the writer accepts

    @pytest.mark.parametrize(
        ("rate", "average", "expected"),
        [
            # the grid of the times of a variable-rate video is not the rate of its pictures
            pytest.param(
                FrameRate(600), FrameRate(251, 10), FPS_25, id="600 grid, 25.1 on average"
            ),
            pytest.param(FrameRate(2000), FrameRate(305, 10), FPS_29_97, id="2000 grid, 30.5"),
            pytest.param(FPS_60, FrameRate(24), FPS_23_976, id="60 grid, 24 on average"),
            # a video that comes at the rate it claims is halved as before; so is an unknown one
            pytest.param(FPS_60, FPS_60, FPS_29_97, id="60, steady"),
            pytest.param(FPS_60, None, FPS_29_97, id="60, average unknown"),
        ],
    )
    def test_a_variable_rate_video_counts_at_the_pictures_it_has(
        self, rate: FrameRate, average: FrameRate | None, expected: FrameRate
    ) -> None:
        found = analysed(rate)
        assert found.info is not None and found.info.video is not None
        found.info.video.average_frame_rate = average
        assert disc_frame_rate([found]) == expected
        title_found = title(rate)
        assert title_found.media is not None and title_found.media.video is not None
        title_found.media.video.average_frame_rate = average
        assert suggest_disc_frame_rate([title_found]) == expected

    def test_the_answer_is_always_a_rate_of_the_table(self) -> None:
        for hundredth in range(100, 100_000, 97):  # from 1 to 1000 images per second
            assert disc_frame_rate([analysed(FrameRate(hundredth, 100))]) in DISC_RATES

    def test_nothing_known_gives_23_976(self) -> None:
        assert disc_frame_rate([]) == FPS_23_976
        unknown = [
            analysed(None),  # a video that does not say its rate
            Analysis(Path("absent.mp4")),  # not analysed (an error, or no ffprobe)
            Analysis(Path("clip.mp4"), info=info(FPS_25, video=False)),  # sound only
        ]
        assert disc_frame_rate(unknown) == FPS_23_976

    def test_what_is_not_known_counts_for_nothing(self) -> None:
        mixed = [analysed(None, 600), Analysis(Path("a.mp4")), analysed(FPS_25, 1)]
        assert disc_frame_rate(mixed) == FPS_25

    def test_the_rate_of_most_of_the_length_wins(self) -> None:
        assert disc_frame_rate([analysed(FPS_23_976, 100), analysed(FPS_30, 300)]) == FPS_29_97
        # lengths add up across the videos that land on the same rate: 50 and 25 are both 25
        videos = [analysed(FPS_50, 100), analysed(FPS_25, 100), analysed(FPS_23_976, 150)]
        assert disc_frame_rate(videos) == FPS_25

    def test_on_a_tie_the_first_video_wins(self) -> None:
        assert disc_frame_rate([analysed(FPS_25, 100), analysed(FPS_23_976, 100)]) == FPS_25
        assert disc_frame_rate([analysed(FPS_23_976, 100), analysed(FPS_25, 100)]) == FPS_23_976
        three = [analysed(FPS_30, 50), analysed(FPS_25, 100), analysed(FPS_30, 50)]
        assert disc_frame_rate(three) == FPS_29_97  # 100 and 100: the first video's

    def test_a_video_without_a_length_still_counts_for_a_millisecond(self) -> None:
        assert disc_frame_rate([analysed(FPS_25, 0)]) == FPS_25
        assert disc_frame_rate([analysed(FPS_25, 0), analysed(FPS_30, 0)]) == FPS_25  # tie
        assert disc_frame_rate([analysed(FPS_25, 0), analysed(FPS_30, 0.002)]) == FPS_29_97
        # every video is a millisecond at least: two of them against one is not a tie
        zero = [analysed(FPS_25, 0), analysed(FPS_30, 0), analysed(FPS_30, 0)]
        assert disc_frame_rate(zero) == FPS_29_97


class TestTheSuggestionOfTheDesktop:
    def test_it_is_the_rule_of_the_core_over_the_titles(self) -> None:
        rates = [FPS_25, FPS_23_976, FPS_50, FPS_30]
        titles = [
            title(rate, seconds) for rate, seconds in zip(rates, (100, 100, 50, 400), strict=True)
        ]
        analyses = [Analysis(Path("clip.mp4"), info=each.media) for each in titles]
        assert suggest_disc_frame_rate(titles) == disc_frame_rate(analyses) == FPS_29_97
        for rate in (FPS_23_976, FPS_24, FPS_25, FPS_29_97, FPS_30, FPS_50, FPS_60, FrameRate(100)):
            analysis = analysed(rate)
            assert suggest_disc_frame_rate([title(rate)]) == disc_frame_rate([analysis])

    def test_a_project_is_read_through_its_titles(self) -> None:
        project = Project.new("Essai")
        assert suggest_disc_frame_rate(project.titles) is None  # nothing to suggest
        project.add_title(title(FPS_25))
        assert suggest_disc_frame_rate(project.titles) == FPS_25

    def test_nothing_to_suggest_when_no_video_says_its_rate(self) -> None:
        nothing = [
            Title(name="jamais analysé", source_path=Path("a.mp4")),
            title(None),  # a video without a rate
            Title(name="sans image", source_path=Path("b.mp3"), media=info(FPS_25, video=False)),
            title(FPS_25, source=False),  # a slot: no file
        ]
        assert suggest_disc_frame_rate(nothing) is None
        assert suggest_disc_frame_rate(iter(nothing)) is None  # any iterable

    def test_what_is_not_known_does_not_count_and_a_slot_neither(self) -> None:
        titles = [
            title(FPS_30, 10),
            Title(name="jamais analysé", source_path=Path("a.mp4")),
            title(FPS_25, 10_000, source=False),  # a slot never counts, whatever it holds
        ]
        assert suggest_disc_frame_rate(titles) == FPS_29_97

    def test_a_copy_beyond_the_standard_that_is_forced_does_not_count(self) -> None:
        """A camera's 1080p50 whose copy is forced is declared at 50 whatever the disc: the
        suggestion is that of the other videos, not of the longest one.
        """
        camera = title(FPS_50, 900)
        camera.encoding, camera.copy_unchecked = EncodingMode.REMUX, True
        film = title(FPS_23_976, 300)
        assert suggest_disc_frame_rate([camera, film]) == FPS_23_976
        assert suggest_disc_frame_rate([camera]) is None  # no other video to go by
        camera.copy_unchecked = False  # converted to the rate of the disc: it counts
        assert suggest_disc_frame_rate([camera, film]) == FPS_25
        camera.copy_unchecked, camera.encoding = True, EncodingMode.TRANSCODE
        assert suggest_disc_frame_rate([camera, film]) == FPS_25  # the box has no meaning
        # on a 720p disc nothing goes beyond the standard: the camera counts, at 50 there
        camera.encoding = EncodingMode.REMUX
        assert suggest_disc_frame_rate([camera, film], VideoFormat.HD_720) == FPS_50

    def test_unlike_the_phone_it_never_invents_a_rate(self) -> None:
        # the quick disc of the phone says 23.976 when nothing is known; the desktop keeps the
        # rate the user chose and suggests nothing
        assert suggest_disc_frame_rate([]) is None
        assert disc_frame_rate([]) == FPS_23_976


class TestOnA720Disc:
    """The suggestion follows the format of the disc: a 25 fps video suits 50 on a 720 disc, as
    the writer puts it there (every picture twice), not the 23.976 that is nearer to it.
    """

    @pytest.mark.parametrize(
        ("rate", "expected"),
        [
            pytest.param(FPS_23_976, FPS_23_976, id="23.976"),
            pytest.param(FPS_24, FPS_23_976, id="24: the disc has no 720p24"),
            pytest.param(FPS_25, FPS_50, id="25: every picture twice"),
            pytest.param(FPS_29_97, FPS_59_94, id="29.97: every picture twice"),
            pytest.param(FPS_30, FPS_59_94, id="30: a phone"),
            pytest.param(FPS_50, FPS_50, id="50"),
            pytest.param(FPS_59_94, FPS_59_94, id="59.94"),
            pytest.param(FPS_60, FPS_59_94, id="60"),
            pytest.param(FrameRate(100), FPS_50, id="100: halved twice, to 25, then doubled"),
            pytest.param(FrameRate(120), FPS_59_94, id="120: halved twice, to 30, then doubled"),
        ],
    )
    def test_the_rate_of_a_video_gives_the_rate_it_goes_at(
        self, rate: FrameRate, expected: FrameRate
    ) -> None:
        assert disc_frame_rate([analysed(rate)], VideoFormat.HD_720) == expected
        assert suggest_disc_frame_rate([title(rate)], VideoFormat.HD_720) == expected
        assert expected in RATES[VideoFormat.HD_720]

    def test_the_rate_of_most_of_the_length_wins_as_on_a_1080_disc(self) -> None:
        videos = [analysed(FPS_23_976, 100), analysed(FPS_30, 300)]
        assert disc_frame_rate(videos, VideoFormat.HD_720) == FPS_59_94
        # 50 and 25 land on the same rate on a 720 disc, as they do on a 1080 one
        mixed = [analysed(FPS_50, 100), analysed(FPS_25, 100), analysed(FPS_23_976, 150)]
        assert disc_frame_rate(mixed, VideoFormat.HD_720) == FPS_50

    def test_nothing_known_gives_23_976_or_no_suggestion(self) -> None:
        assert disc_frame_rate([], VideoFormat.HD_720) == FPS_23_976
        assert suggest_disc_frame_rate([], VideoFormat.HD_720) is None

    def test_the_answer_is_always_a_rate_of_the_table(self) -> None:
        for hundredth in range(100, 100_000, 97):
            rate = disc_frame_rate([analysed(FrameRate(hundredth, 100))], VideoFormat.HD_720)
            assert rate in RATES[VideoFormat.HD_720]

    def test_the_1080_answers_are_the_same_with_or_without_the_format(self) -> None:
        for rate in (FPS_23_976, FPS_24, FPS_25, FPS_29_97, FPS_30, FPS_50, FPS_60, FrameRate(100)):
            found = [analysed(rate)]
            assert disc_frame_rate(found, VideoFormat.HD_1080) == disc_frame_rate(found)
            assert suggest_disc_frame_rate([title(rate)], VideoFormat.HD_1080) == (
                suggest_disc_frame_rate([title(rate)])
            )


class TestTheTableIsTheWritersOwn:
    def test_the_rates_of_a_disc_are_the_ones_the_writer_accepts(self) -> None:
        from bdstyler.bdmv.bdmvkit_writer import _SUPPORTED_RATES

        assert {(rate.numerator, rate.denominator) for rate in DISC_RATES} == _SUPPORTED_RATES
        assert len(DISC_RATES) == len(_SUPPORTED_RATES)

    def test_and_the_1080_formats_of_bdmvkit(self) -> None:
        # a new bdmvkit that learns a rate fails here: the table, the writer and the lists of
        # the interface then have to be widened together
        formats = pytest.importorskip("bdmvkit.formats")
        assert {(rate.numerator, rate.denominator) for rate in DISC_RATES} == set(formats.FORMATS)

    def test_the_writer_refuses_the_rates_that_are_not_in_the_table(
        self, sample_project: Project
    ) -> None:
        from bdstyler.bdmv import compile_project
        from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter

        def refusals(rate: FrameRate) -> list[str]:
            sample_project.disc.frame_rate = rate
            return [
                problem
                for problem in BdmvkitWriter().unsupported(compile_project(sample_project))
                if "cadence de" in problem
            ]

        for rate in (FPS_24, FPS_30, FPS_50, FPS_59_94):
            assert refusals(rate), rate
        for rate in DISC_RATES:
            assert not refusals(rate), rate


@pytest.mark.parametrize(
    "module",
    [
        "bdstyler.core.disc_choices",
        "bdstyler.core.media_import",
        "bdstyler.core.video_format",
        "bdstyler.core.menu_scaling",
    ],
)
def test_the_rule_and_the_table_import_without_qt_or_the_disc_writer(module: str) -> None:
    # the Android application reads both, and it has neither Qt nor the libraries of the disc
    code = (
        "import sys\n"
        f"import {module}\n"
        "print(','.join(m for m in ('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') "
        "if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""
