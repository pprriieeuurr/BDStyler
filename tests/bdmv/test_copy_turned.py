"""A video that its file says to turn, as a phone records upright or upside down, and the copy of
it: a copy takes the pictures as they are stored, so none is made. A forced copy of such a video
stops the compilation; any other is encoded, which turns the pictures, with the warning of a
refused copy. (The copy beyond the standard has its own tests, ``test_copy_off_standard.py``; the
disc is written for real in ``tests/integration/test_video_copy_turned.py``.)
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.tasks import BackendError

from .writer_support import FakeDisc, Prepared, copied_video, media, option

# The writer imports bdmvkit.pgs (bounded graphics): the real one has to be there before the
# fake kit of ``fake_kit`` stands in for the package.
pytest.importorskip("bdmvkit.pgs")

#: What the probe gives: from -180 to 179 degrees, a half turn being -180.
DEGREES = [90, -90, -180]


def reason(degrees: int) -> str:
    return f"vidéo tournée de {abs(degrees)}°, qu'une copie ne redresse pas"


@pytest.fixture
def copying(
    fake_kit: SimpleNamespace, prepared: Prepared, avc: SimpleNamespace, tmp_path: Path
) -> DiscPlan:
    """The plan of the sample project, its film (4 s) to be copied, its bonus to be encoded."""
    fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=4.0)
    fake_kit.copied_video = copied_video(avc, tmp_path)
    film, bonus = prepared.plan.titles
    film = dataclasses.replace(film, copy_video=True, chapters=(0.0,))
    return dataclasses.replace(prepared.plan, titles=(film, bonus))


def forced(plan: DiscPlan) -> DiscPlan:
    """``plan`` with the copy of its first movie forced (``Title.copy_unchecked``)."""
    film, bonus = plan.titles
    film = dataclasses.replace(film, copy_unchecked=True)
    return dataclasses.replace(plan, titles=(film, bonus))


def write(plan: DiscPlan, prepared: Prepared, **kwargs: Any) -> Any:
    return BdmvkitWriter().write(plan, prepared.assets, prepared.out, **kwargs)


def codecs(fake_kit: SimpleNamespace) -> list[str]:
    """What each clip was made with, in the order of the work: copied, or encoded."""
    return [option(made["command"], "-c:v") for made in fake_kit.encodes]


class TestACopyThatIsNotForced:
    @pytest.mark.parametrize("degrees", DEGREES)
    def test_it_is_not_made_and_the_title_is_encoded_which_turns_it(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, degrees: int
    ) -> None:
        fake_kit.rotations["film.mkv"] = degrees
        said: list[str] = []
        result = write(copying, prepared, progress=lambda text, _: said.append(text))
        assert codecs(fake_kit) == ["x264", "x264"]  # no copy of the film was made
        assert (
            f"Copie de la vidéo refusée ({reason(degrees)}) : la vidéo de « Film » va être "
            "ré-encodée"
        ) in said
        # and no box to tick is suggested: forcing the copy would not keep it
        assert result.warnings == (
            f"« Film » : copie de la vidéo refusée après examen ({reason(degrees)}) ; elle a été "
            "ré-encodée.",
        )

    def test_a_video_that_is_upright_is_copied(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        write(copying, prepared)
        assert codecs(fake_kit) == ["copy", "x264"]

    def test_only_a_title_that_is_copied_is_asked_for_its_rotation(
        self, prepared: Prepared, copying: DiscPlan, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[str] = []

        def rotation(writer: BdmvkitWriter, source: Path, stream: int) -> int:
            asked.append(source.name)
            return 0

        monkeypatch.setattr(BdmvkitWriter, "_rotation", rotation)
        write(copying, prepared)
        assert asked == ["film.mkv"]  # FFmpeg turns what it encodes

    def test_the_bar_never_goes_back_while_it_is_encoded(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        """The bar had given the copy that is not made a share, and gives the encoding its own."""
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=4.0)
        fake_kit.rotations["film.mkv"] = 90
        film, bonus = copying.titles
        bonus = dataclasses.replace(bonus, copy_video=True, chapters=(0.0,))
        fractions: list[float] = []
        write(
            dataclasses.replace(copying, titles=(film, bonus)),
            prepared,
            progress=lambda _, fraction: fractions.append(fraction),
        )
        assert codecs(fake_kit) == ["copy", "x264"]  # the bonus is copied, then the film encoded
        assert fractions == sorted(fractions) and fractions[-1] == 1.0


class TestAForcedCopy:
    @pytest.mark.parametrize("degrees", DEGREES)
    def test_it_stops_the_compilation_before_anything_is_made(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, degrees: int
    ) -> None:
        fake_kit.rotations["film.mkv"] = degrees
        refused = f"la copie forcée de la vidéo est impossible ({reason(degrees)})"
        with pytest.raises(BackendError, match=re.escape(refused)):
            write(forced(copying), prepared)
        assert not fake_kit.encodes and not FakeDisc.instances

    def test_a_video_that_is_upright_is_copied(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        write(forced(copying), prepared)
        assert codecs(fake_kit) == ["copy", "x264"]
