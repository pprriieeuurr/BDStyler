"""A video that is not at the rate of the disc, really written (real ffmpeg, x264 and ``bdmvkit``):
the pictures that the clip keeps are the ones that the table of ``bdstyler.bdmv.rate_conversion``
(and so the warning of the plan, and the report of the analysis) says.

The judge is a counted clip: every picture of the source has its number drawn in its top rows
(``numbered_clip``), and the number is read back from the clip of the disc, whatever the encoder
did to the pixels. The numbers that come out say which pictures of the source were dropped or
shown twice, and how far apart (in pictures of the source) the pictures that stay are.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.bdmv.rate_conversion import conversion
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    FrameRate,
)

from .interlace_support import write_disc

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

SECONDS = 10
FPS_30 = FrameRate(30)
FPS_48 = FrameRate(48)
FPS_47_952 = FrameRate(48000, 1001)
FPS_60 = FrameRate(60)
FPS_100 = FrameRate(100)
FPS_119_88 = FrameRate(120000, 1001)

#: The movies of each disc: the container of the source and its rate. The container is Matroska
#: for most (it rounds the time of a picture to the millisecond: the case that went wrong), with
#: an MP4 and a transport stream where the same material must give the same pictures.
MOVIES: dict[FrameRate, list[tuple[str, FrameRate]]] = {
    FPS_23_976: [
        ("mkv", FPS_23_976),
        ("mkv", FPS_24),
        ("mkv", FPS_25),
        ("mkv", FPS_29_97),
        ("mkv", FPS_47_952),
        ("mkv", FPS_48),
        ("mkv", FPS_50),
        ("mkv", FPS_59_94),
    ],
    FPS_25: [
        ("mkv", FPS_25),
        ("mkv", FPS_23_976),
        ("mkv", FPS_29_97),
        ("mkv", FPS_50),
        ("mkv", FPS_59_94),
        ("mkv", FPS_100),
    ],
    FPS_29_97: [
        ("mkv", FPS_29_97),
        ("mkv", FPS_23_976),
        ("mkv", FPS_25),
        ("mkv", FPS_30),
        ("mkv", FPS_50),
        ("mkv", FPS_59_94),
        ("mkv", FPS_60),
        ("mkv", FPS_119_88),
        ("mp4", FPS_59_94),
        ("ts", FPS_60),
    ],
}
#: What the disc of each rate is made of, once for all the tests: ``clips[disc][name]`` is the
#: path of the clip of the movie named ``name`` (``"mkv 59.94"``).
Clips = dict[FrameRate, dict[str, Path]]


def name_of(container: str, rate: FrameRate) -> str:
    return f"{container} {rate.label}"


def ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    assert found is not None
    return found


def numbers_of(clip: Path) -> list[int]:
    """The number of the picture of the source that each picture of ``clip`` shows, in order.

    The 16 cells of 4 pixels of the top rows are read as bits; the picture is read at 64x6 (the
    clip is the 64x36 source scaled to 1920x1080, so 180 rows are 6 rows of the source).
    """
    command = [
        ffmpeg(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip), "-map", "0:v:0",
        "-vf", "crop=1920:180:0:0,scale=64:6:flags=area,format=gray",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]  # fmt: skip
    raw = subprocess.run(command, capture_output=True, check=True, timeout=300).stdout
    size = 64 * 6
    assert raw and len(raw) % size == 0
    found = []
    for start in range(0, len(raw), size):
        picture = raw[start : start + size]
        number = 0
        for cell in range(16):
            # the two middle rows of the strip, the 4 pixels of the cell
            pixels = [picture[row * 64 + 4 * cell + dx] for row in (2, 3) for dx in range(4)]
            number |= (sum(pixels) / len(pixels) > 128) << cell
        found.append(number)
    return found


@dataclass(frozen=True)
class Measure:
    """What a clip did to the pictures of its counted source."""

    numbers: list[int]

    @property
    def steps(self) -> list[int]:
        """Pictures of the source from each picture of the clip to the next (0: shown twice)."""
        return [b - a for a, b in zip(self.numbers, self.numbers[1:], strict=False)]

    @property
    def dropped(self) -> int:
        """Pictures of the source that the clip skips between its first picture and its last."""
        return self.numbers[-1] - self.numbers[0] + 1 - len(set(self.numbers))

    @property
    def repeated(self) -> int:
        """Pictures of the clip that show the picture before them again."""
        return len(self.numbers) - len(set(self.numbers))


@pytest.fixture(scope="module")
def clips(tmp_path_factory: pytest.TempPathFactory, numbered_clip: Callable[..., Path]) -> Clips:
    """One disc at each rate, with a movie for each source of ``MOVIES`` (the draft preset)."""
    found: Clips = {}
    for disc, movies in MOVIES.items():
        sources = {
            name_of(container, rate): (
                numbered_clip(
                    container, seconds=SECONDS, fps=Fraction(rate.numerator, rate.denominator)
                ),
                Deinterlace.AUTO,
            )
            for container, rate in movies
        }
        _, folder = write_disc(tmp_path_factory.mktemp(f"rates-{disc.label}"), sources, disc)
        found[disc] = {
            name: folder / "BDMV" / "STREAM" / f"{number:05d}.m2ts"
            for number, name in enumerate(sources, 1)
        }
    return found


@pytest.fixture(scope="module")
def measured(clips: Clips) -> Callable[[FrameRate, str, FrameRate], Measure]:
    """``measured(disc, container, rate)``: what the clip of that movie did to its pictures."""
    done: dict[tuple[FrameRate, str, FrameRate], Measure] = {}

    def measure(disc: FrameRate, container: str, rate: FrameRate) -> Measure:
        key = (disc, container, rate)
        if key not in done:
            done[key] = Measure(numbers_of(clips[disc][name_of(container, rate)]))
        return done[key]

    return measure


Measured = Callable[[FrameRate, str, FrameRate], Measure]

#: Every pair of the movies above that is not at the rate of its disc, as (source, disc).
PAIRS = [
    pytest.param(rate, disc, id=f"{rate.label} on {disc.label}")
    for disc, movies in MOVIES.items()
    for container, rate in movies
    if container == "mkv" and rate != disc
]


class TestTheNumbersOfTheTable:
    """What the table says in numbers (the dropped or repeated pictures of ten seconds) is what
    ffmpeg does; the table is not a guess.
    """

    @pytest.mark.parametrize(("rate", "disc"), PAIRS)
    def test_the_pictures_dropped_or_repeated_are_the_ones_of_the_table(
        self, measured: Measured, rate: FrameRate, disc: FrameRate
    ) -> None:
        found = conversion(rate, disc)
        assert found is not None
        clip = measured(disc, "mkv", rate)
        expected = found.per_second * SECONDS
        # two pictures of leeway in ten seconds (the clip does not start and end on a whole
        # second), and one in a hundred of what is dropped
        leeway = 2 + expected / 100
        if found.faster:
            assert abs(clip.dropped - expected) <= leeway, (clip.dropped, expected)
            assert clip.repeated == 0
        else:
            assert abs(clip.repeated - expected) <= leeway, (clip.repeated, expected)
            assert clip.dropped == 0

    @pytest.mark.parametrize(("rate", "disc"), PAIRS)
    def test_the_steps_between_the_pictures_that_stay_are_the_ones_the_sentence_says(
        self, measured: Measured, rate: FrameRate, disc: FrameRate
    ) -> None:
        found = conversion(rate, disc)
        assert found is not None
        steps = set(measured(disc, "mkv", rate).steps)
        if not found.faster:
            assert steps <= {0, 1}, steps  # a picture shown twice is a step of 0
        elif found.pick > 1:
            assert steps == {found.pick}, steps  # all the same: the plan chose the pictures
        elif found.regular:
            assert steps <= {1, 2}, steps  # single pictures dropped, if any in ten seconds
        else:
            low = int(found.ratio)
            assert steps == {low, low + 1}, steps  # the "tantôt de 2 tantôt de 3" of the warning

    @pytest.mark.parametrize(("rate", "disc"), [(FPS_25, FPS_23_976), (FPS_23_976, FPS_25)])
    def test_one_picture_in_twenty_five_is_the_whole_of_the_difference_of_25_and_23_976(
        self, measured: Measured, rate: FrameRate, disc: FrameRate
    ) -> None:
        # the figure of the user guide: about one picture a second, ten in ten seconds
        clip = measured(disc, "mkv", rate)
        assert 9 <= (clip.dropped or clip.repeated) <= 11


class TestAnExactMultipleOfTheRateOfTheDisc:
    """Twice the rate (or four times): the plan picks every second (fourth) picture and the
    steps are all the same, whatever the container rounds the times of its pictures to.
    """

    @pytest.mark.parametrize(
        ("container", "rate", "disc", "step"),
        [
            ("mkv", FPS_50, FPS_25, 2),
            ("mkv", FPS_59_94, FPS_29_97, 2),
            ("mkv", FPS_60, FPS_29_97, 2),
            ("mkv", FPS_47_952, FPS_23_976, 2),
            ("mkv", FPS_48, FPS_23_976, 2),
            ("mkv", FPS_100, FPS_25, 4),
            ("mkv", FPS_119_88, FPS_29_97, 4),
            ("mp4", FPS_59_94, FPS_29_97, 2),
            ("ts", FPS_60, FPS_29_97, 2),
        ],
        ids=lambda value: str(value) if not isinstance(value, FrameRate) else value.label,
    )
    def test_the_steps_are_all_the_same(
        self, measured: Measured, container: str, rate: FrameRate, disc: FrameRate, step: int
    ) -> None:
        clip = measured(disc, container, rate)
        assert set(clip.steps) == {step}, {s: clip.steps.count(s) for s in set(clip.steps)}
        assert clip.repeated == 0

    def test_the_clip_has_as_many_pictures_as_the_seconds_of_the_disc_rate(
        self, measured: Measured
    ) -> None:
        # one picture of the disc for each 1/29.97 s: 300 for ten seconds, none lost at the ends
        for rate in (FPS_59_94, FPS_60, FPS_119_88):
            assert 298 <= len(measured(FPS_29_97, "mkv", rate).numbers) <= 302


@pytest.fixture(scope="module")
def unknown_average(
    tmp_path_factory: pytest.TempPathFactory, numbered_clip: Callable[..., Path]
) -> tuple[DiscPlan, Path]:
    source = numbered_clip("mkv", seconds=SECONDS, fps=Fraction(60000, 1001))
    plan, folder = write_disc(
        tmp_path_factory.mktemp("unknown-average"),
        {"mkv 59.94": (source, Deinterlace.AUTO)},
        FPS_29_97,
        forget_average=True,
    )
    return plan, folder / "BDMV" / "STREAM" / "00001.m2ts"


class TestATitleWhoseAverageIsNotKnown:
    """A title analysed by release 1.1 has no average frame rate: the plan does not choose the
    pictures of an exact multiple of the rate of the disc, the rate filter alone does (in
    Matroska it can leave steps of 1, 2 and 3 pictures: measured on 59.94 on 29.97, see
    ``docs/ARCHITECTURE.md``; not asserted here, as it depends on the version of ffmpeg), and the
    warning says that and asks to analyse the file again, instead of promising regular intervals.
    """

    def test_the_plan_chooses_no_picture_and_says_so(
        self, unknown_average: tuple[DiscPlan, Path]
    ) -> None:
        plan, _ = unknown_average
        assert plan.titles[0].frame_pick == 1
        (warning,) = [w for w in plan.warnings if w.code == "title.frame_rate_resampled"]
        assert "laissé au filtre de cadence" in warning.message
        assert "analysez de nouveau le fichier" in warning.message
        assert "à intervalles réguliers" not in warning.message.split("analysez")[0]

    def test_the_disc_still_has_the_pictures_of_a_disc_at_the_rate(
        self, unknown_average: tuple[DiscPlan, Path]
    ) -> None:
        numbers = numbers_of(unknown_average[1])
        assert 298 <= len(numbers) <= 302  # one picture for each 1/29.97 s of the ten seconds
        # about half of the pictures of the source are there, whichever the steps
        assert 0.45 < len(set(numbers)) / (max(numbers) + 1) < 0.55


class TestARateThatIsTheOneOfTheDisc:
    @pytest.mark.parametrize("disc", list(MOVIES), ids=lambda rate: rate.label)
    def test_every_picture_of_the_source_is_shown_once_in_order(
        self, measured: Measured, disc: FrameRate
    ) -> None:
        clip = measured(disc, "mkv", disc)
        assert set(clip.steps) == {1} and clip.numbers[0] == 0
        assert abs(len(clip.numbers) - SECONDS * disc.value) <= 1

    @pytest.mark.parametrize(
        ("disc", "whole"), [(FPS_23_976, True), (FPS_25, False), (FPS_29_97, False)],
        ids=lambda value: value.label if isinstance(value, FrameRate) else str(value),
    )  # fmt: skip
    def test_the_stream_of_whole_pictures_is_declared_the_way_the_rate_of_the_disc_is(
        self, clips: Clips, disc: FrameRate, whole: bool
    ) -> None:
        # measured: at 25 and 29.97 the writer codes the whole pictures as a stream that can hold
        # fields ("fake interlaced", PsF: the picture is a frame, the stream says it can be two
        # fields); at 23.976 it is a plain progressive stream. No comb, no macroblock pairs.
        sps = scan_video(clips[disc][name_of("mkv", disc)]).sps
        assert sps is not None
        assert sps.frame_mbs_only is whole
        assert not sps.mb_adaptive_frame_field


#: A variable-rate movie for each container, on each disc: the grid of the times of its pictures
#: (4 times the rate of the disc, which picks one picture in four of a constant-rate video of
#: that rate) and the ``select`` expression of the pictures that stay (about 40 a second).
VARIABLE_MOVIES = {
    FPS_29_97: (120, "eq(mod(n\\,4)\\,0)+eq(mod(n\\,9)\\,5)"),
    FPS_25: (100, "eq(mod(n\\,3)\\,0)+eq(mod(n\\,7)\\,4)"),
}
Variable = dict[tuple[FrameRate, str], tuple[Path, DiscPlan]]


@pytest.fixture(scope="module")
def variable(
    tmp_path_factory: pytest.TempPathFactory, numbered_clip: Callable[..., Path]
) -> Variable:
    """``variable[disc, container]``: the clip of that movie on the disc, and its plan."""
    found: Variable = {}
    for disc, (grid, pictures) in VARIABLE_MOVIES.items():
        sources = {
            f"{container} {grid}": (
                numbered_clip(container, seconds=SECONDS, fps=grid, pictures=pictures),
                Deinterlace.AUTO,
            )
            for container in ("mkv", "mp4")
        }
        plan, folder = write_disc(tmp_path_factory.mktemp(f"variable-{disc.label}"), sources, disc)
        for number, container in enumerate(("mkv", "mp4")):
            clip = folder / "BDMV" / "STREAM" / f"{number + 1:05d}.m2ts"
            found[disc, container] = (clip, plan)
    return found


class TestAVariableRateVideo:
    """A video whose pictures come at irregular times has no steady rate, whatever its file
    claims (a phone video, a screen recording): its pictures are not chosen by their count.

    The movies have the grid of ``VARIABLE_MOVIES`` as their rate (what ffprobe gives them) and
    about 40 pictures a second. The disc keeps what a 29.97 or 25 disc can show of them: about
    three pictures of the source in four, or three in five. Choosing one in four, as the plan
    does for a video of constant rate, would leave one in four: a slideshow.
    """

    @pytest.mark.parametrize("container", ["mkv", "mp4"])
    @pytest.mark.parametrize("disc", [FPS_29_97, FPS_25], ids=lambda rate: rate.label)
    def test_the_plan_does_not_pick_the_pictures(
        self, variable: Variable, disc: FrameRate, container: str
    ) -> None:
        _, plan = variable[disc, container]
        assert plan.titles[0 if container == "mkv" else 1].frame_pick == 1

    @pytest.mark.parametrize("container", ["mkv", "mp4"])
    @pytest.mark.parametrize("disc", [FPS_29_97, FPS_25], ids=lambda rate: rate.label)
    def test_most_of_the_pictures_of_the_source_are_on_the_disc(
        self, variable: Variable, disc: FrameRate, container: str
    ) -> None:
        numbers = numbers_of(variable[disc, container][0])
        shown = len(set(numbers)) / (max(numbers) + 1)
        assert shown > 0.45, shown  # 29.97 of 40 is 0.75, 25 of 42 is 0.6; one in four is 0.25
