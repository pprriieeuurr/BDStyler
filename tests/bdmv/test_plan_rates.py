"""The rate of a video that is not the disc's, in the plan: which pictures the plan has the encoder
choose, and the warning that says what is done with the others.
"""

from __future__ import annotations

import json

import pytest

from bdstyler.bdmv.plan import DiscPlan, compile_project, plan_from_json, plan_to_json
from bdstyler.bdmv.rate_conversion import RESAMPLED
from bdstyler.core.media_import import describe_title
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    EncodingMode,
    FrameRate,
    Project,
    ScanType,
    Title,
)

from .film_support import analyze_film, film_warnings

FPS_60 = FrameRate(60)
FPS_30 = FrameRate(30)
FPS_47_952 = FrameRate(48000, 1001)
FPS_100 = FrameRate(100)
FPS_119_88 = FrameRate(120000, 1001)


def film_at(
    project: Project,
    rate: FrameRate | None,
    disc: FrameRate = FPS_23_976,
    scan: ScanType = ScanType.PROGRESSIVE,
) -> Title:
    """The film of ``project`` as a 1920x1080 video at ``rate``, the disc at ``disc``."""
    project.disc.frame_rate = disc
    return analyze_film(project, frame_rate=rate, scan=scan)


def notes(plan: DiscPlan, code: str) -> list[str]:
    return [warning.message for warning in plan.warnings if warning.code == code]


ALL_RATES = (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_30,
    FPS_47_952,
    FPS_50,
    FPS_59_94,
    FPS_60,
    FPS_100,
    FPS_119_88,
    None,
)
DISCS = (FPS_23_976, FPS_25, FPS_29_97)


class TestWhichPicturesTheEncoderKeeps:
    @pytest.mark.parametrize(
        ("rate", "disc", "pick"),
        [
            (FPS_50, FPS_25, 2),
            (FPS_59_94, FPS_29_97, 2),
            (FPS_60, FPS_29_97, 2),
            (FPS_47_952, FPS_23_976, 2),
            (FPS_100, FPS_25, 4),
            (FPS_119_88, FPS_29_97, 4),
            (FPS_25, FPS_25, 1),
            (FPS_23_976, FPS_23_976, 1),
            (FPS_30, FPS_29_97, 1),
            (FPS_24, FPS_23_976, 1),
            (FPS_25, FPS_23_976, 1),
            (FPS_50, FPS_29_97, 1),
            (FPS_59_94, FPS_25, 1),
            (FPS_23_976, FPS_29_97, 1),
        ],
    )
    def test_a_progressive_video_at_a_whole_multiple_of_the_disc_rate_keeps_one_picture_in_n(
        self, sample_project: Project, rate: FrameRate, disc: FrameRate, pick: int
    ) -> None:
        film_at(sample_project, rate, disc)
        assert compile_project(sample_project).titles[0].frame_pick == pick

    @pytest.mark.parametrize(("rate", "disc"), [(FPS_50, FPS_25), (FPS_59_94, FPS_29_97)])
    def test_an_interlaced_video_keeps_all_its_pictures_for_the_rate_filter(
        self, sample_project: Project, rate: FrameRate, disc: FrameRate
    ) -> None:
        # the rate of an interlaced stream can be the one of its fields (the filter then does
        # nothing): choosing one picture in two there would halve the motion
        film_at(sample_project, rate, disc, ScanType.INTERLACED)
        assert compile_project(sample_project).titles[0].frame_pick == 1

    def test_a_title_that_is_not_analysed_or_of_unknown_rate_keeps_them_all(
        self, sample_project: Project
    ) -> None:
        film = film_at(sample_project, FPS_50, FPS_25)
        film.media = None
        assert compile_project(sample_project).titles[0].frame_pick == 1
        film_at(sample_project, None, FPS_25)
        assert compile_project(sample_project).titles[0].frame_pick == 1

    def test_a_copied_video_is_never_converted(
        self, sample_project: Project, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the copy check refuses a rate that is not the disc's, so this cannot happen today; if
        # a later release lets another rate through, a copy is still not converted: it goes
        # onto the disc as it is
        monkeypatch.setattr(
            "bdstyler.bdmv.plan.check_copy",
            lambda video, disc_rate=None, video_format=None, unchecked=False: (),
        )
        film = film_at(sample_project, FPS_50, FPS_25)
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video
        assert plan.titles[0].frame_pick == 1
        assert not notes(plan, RESAMPLED)

    def test_a_copy_that_is_refused_is_converted_like_any_encoded_video(
        self, sample_project: Project
    ) -> None:
        film = film_at(sample_project, FPS_50, FPS_25)
        film.encoding = EncodingMode.REMUX  # refused: the rate is not the disc's, nor 23.976
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].frame_pick == 2
        assert len(notes(plan, RESAMPLED)) == 1


class TestTheWarning:
    def test_a_title_at_another_rate_gets_one_warning_with_the_numbers(
        self, sample_project: Project
    ) -> None:
        film = film_at(sample_project, FPS_29_97)
        plan = compile_project(sample_project)
        assert notes(plan, RESAMPLED) == [
            "« Film » : 29.97 i/s convertis en 23.976 i/s pour le disque : images supprimées au "
            "rythme de 6 par seconde (une sur 5), léger à-coup à chaque fois."
        ]
        (warning,) = [w for w in plan.warnings if w.code == RESAMPLED]
        assert warning.title_id == film.id

    @pytest.mark.parametrize(
        ("rate", "disc", "words"),
        [
            (FPS_25, FPS_23_976, ("images supprimées", "1 par seconde", "une sur 24")),
            (FPS_23_976, FPS_25, ("images dupliquées", "1 par seconde", "une sur 23")),
            (FPS_24, FPS_23_976, ("une image supprimée toutes les 42 s", "imperceptible")),
            (FPS_50, FPS_25, ("une image sur deux supprimée", "intervalles réguliers")),
            (FPS_59_94, FPS_25, ("tantôt de 2 tantôt de 3", "saccade visible")),
            (FPS_100, FPS_25, ("une image de la source sur 4 seulement",)),
        ],
    )
    def test_each_kind_of_conversion_says_what_it_does(
        self, sample_project: Project, rate: FrameRate, disc: FrameRate, words: tuple[str, ...]
    ) -> None:
        film_at(sample_project, rate, disc)
        (text,) = notes(compile_project(sample_project), RESAMPLED)
        assert text.startswith(f"« Film » : {rate.label} i/s convertis en {disc.label} i/s")
        assert all(word in text for word in words), text

    def test_two_sources_close_to_each_other_are_not_told_alike(
        self, sample_project: Project
    ) -> None:
        film_at(sample_project, FPS_25)
        (a,) = notes(compile_project(sample_project), RESAMPLED)
        film_at(sample_project, FPS_24)
        (b,) = notes(compile_project(sample_project), RESAMPLED)
        assert a != b and "imperceptible" in b and "imperceptible" not in a

    @pytest.mark.parametrize(
        "rate", [FPS_23_976, None], ids=["the rate of the disc", "a rate that is not known"]
    )
    def test_there_is_none_when_nothing_is_converted(
        self, sample_project: Project, rate: FrameRate | None
    ) -> None:
        film_at(sample_project, rate)
        assert not notes(compile_project(sample_project), RESAMPLED)

    def test_there_is_none_for_a_title_that_is_not_analysed(self, sample_project: Project) -> None:
        film = film_at(sample_project, FPS_25)
        film.media = None
        assert not notes(compile_project(sample_project), RESAMPLED)

    def test_a_video_that_is_copied_as_it_is_is_not_said_converted(
        self, sample_project: Project
    ) -> None:
        film = film_at(sample_project, FPS_23_976)
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video
        assert not notes(plan, RESAMPLED)

    def test_only_the_title_that_is_converted_is_named(self, sample_project: Project) -> None:
        film = film_at(sample_project, FPS_25)
        other = sample_project.titles[1]
        other.media = film.media  # an analysis too, at the rate of the disc
        assert other.media is not None and other.media.video is not None
        sample_project.disc.frame_rate = FPS_25
        plan = compile_project(sample_project)
        assert not film_warnings(plan, film) & {RESAMPLED}
        sample_project.disc.frame_rate = FPS_23_976
        plan = compile_project(sample_project)
        assert RESAMPLED in film_warnings(plan, film) and RESAMPLED in film_warnings(plan, other)


class TestTheReportAndTheWarningAgree:
    """The plan warns and the report of the analysis tells, from the same table: whatever the
    rates, they speak of the same title, or of none, and with the same words.
    """

    @pytest.mark.parametrize("encoding", [EncodingMode.AUTO, EncodingMode.REMUX])
    @pytest.mark.parametrize("scan", [ScanType.PROGRESSIVE, ScanType.INTERLACED])
    @pytest.mark.parametrize("disc", DISCS, ids=lambda rate: rate.label)
    def test_the_report_has_a_line_when_the_plan_has_a_warning_and_they_say_the_same(
        self,
        sample_project: Project,
        disc: FrameRate,
        scan: ScanType,
        encoding: EncodingMode,
    ) -> None:
        said = 0
        for rate in ALL_RATES:
            film = film_at(sample_project, rate, disc, scan)
            film.encoding = encoding
            warned = notes(compile_project(sample_project), RESAMPLED)
            told = [line for line in describe_title(film, disc) if line.startswith("Cadence :")]
            assert len(warned) == len(told) <= 1, (rate, disc, scan, encoding, warned, told)
            if warned:
                said += 1
                # « Film » : 25 i/s convertis en 23.976 i/s pour le disque : <sentence>
                # Cadence : 25 i/s convertis en 23.976 i/s pour le disque — <sentence>
                assert (
                    warned[0].split(" pour le disque : ", 1)[1]
                    == (told[0].split(" pour le disque — ", 1)[1])
                )
        # eleven rates, one of them the disc's: no pair is lost without a word, none is invented
        assert said == len([r for r in ALL_RATES if r is not None and r != disc])


class TestThePlanTravelsAsJson:
    def test_the_pick_is_in_the_json_and_comes_back(self, sample_project: Project) -> None:
        film_at(sample_project, FPS_59_94, FPS_29_97)
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan
        assert plan_from_json(plan_to_json(plan)).titles[0].frame_pick == 2

    def test_a_plan_written_before_it_existed_picks_every_picture(
        self, sample_project: Project
    ) -> None:
        film_at(sample_project, FPS_59_94, FPS_29_97)
        data = json.loads(plan_to_json(compile_project(sample_project)))
        for title in data["titles"]:
            del title["frame_pick"]
        assert plan_from_json(json.dumps(data)).titles[0].frame_pick == 1


class TestTheDiscDeclaredAs1080i:
    """A disc at 25 or 29.97 is 1080i in the format and has not been tried on a player: the plan
    says it once, for the disc, whatever its titles are.
    """

    CODE = "disc.frame_rate_interlaced"

    @pytest.mark.parametrize("disc", DISCS, ids=lambda rate: rate.label)
    def test_only_a_disc_that_has_fields_says_it(
        self, sample_project: Project, disc: FrameRate
    ) -> None:
        sample_project.disc.frame_rate = disc
        found = [w for w in compile_project(sample_project).warnings if w.code == self.CODE]
        if disc == FPS_23_976:
            assert found == []
            return
        (note,) = found
        assert note.title_id is None
        assert note.message == (
            f"Disque à {disc.label} i/s : le format le déclare en 1080i (les images entières sont "
            "signalées comme entrelacées) ; expérimental, essayé en partie sur une seule platine."
        )

    @pytest.mark.parametrize("disc", [FPS_25, FPS_29_97], ids=lambda rate: rate.label)
    def test_it_is_said_once_whatever_the_number_of_titles(
        self, sample_project: Project, disc: FrameRate
    ) -> None:
        film_at(sample_project, disc, disc)  # a film at the rate of the disc: no conversion
        assert len(sample_project.titles) >= 2
        plan = compile_project(sample_project)
        assert [w.code for w in plan.warnings].count(self.CODE) == 1

    def test_the_plan_travels_as_json_with_it(self, sample_project: Project) -> None:
        sample_project.disc.frame_rate = FPS_25
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize(
        ("name", "words"),
        [
            ("en", "tried in part on a single player"),
            ("de", "nur teilweise auf einem einzigen Player ausprobiert"),
            ("es", "probado solo en parte en un único reproductor"),
            ("it", "provato solo in parte su un unico lettore"),
            ("pl", "częściowo wypróbowana tylko na jednym odtwarzaczu"),
        ],
    )
    def test_it_is_said_in_the_language_of_the_interface(
        self, sample_project: Project, name: str, words: str
    ) -> None:
        from bdstyler import i18n

        assert i18n.install(name) == name
        sample_project.disc.frame_rate = FPS_29_97
        plan = compile_project(sample_project)
        (note,) = [w.message for w in plan.warnings if w.code == self.CODE]
        assert words in note and "29.97" in note and "{" not in note
        assert "1080i" in note
