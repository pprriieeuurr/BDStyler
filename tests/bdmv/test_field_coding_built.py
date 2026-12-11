"""Fields built from the pictures of a progressive video (EXPERIMENTAL): when the plan can, the
reason when it cannot, and that the route of an interlaced video is the one it always was.
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv.field_coding import (
    BUILT_ORDER,
    FIELD_RATES,
    field_coding_for,
    field_coding_problems,
    fields_built,
    first_field_name,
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
)

from .film_support import analyze_film

FPS_60 = FrameRate(60)
FPS_100 = FrameRate(100)
FPS_47_952 = FrameRate(48000, 1001)
UNKNOWN = None

AVAILABLE = {(FPS_25, FPS_50), (FPS_29_97, FPS_59_94), (FPS_29_97, FPS_60)}

#: The texts that say what the disc and the source have to be, as the user reads them.
NOT_A_DISC = "disque à 23.976 i/s, il faut 25 ou 29.97 i/s"
NO_DISC = "disque non précisé"
NO_RATE = "cadence de la source inconnue, le disque est à {disc} i/s"
WRONG_RATE = (
    "source à {source} i/s : un disque à {disc} i/s demande une source progressive à "
    "{double} i/s ou entrelacée à {disc} i/s"
)


def progressive(
    project: Project,
    rate: FrameRate | None,
    mode: Deinterlace = Deinterlace.FIELDS,
    **video: object,
) -> Title:
    """The film of ``project`` as a progressive video at ``rate`` (what ``video`` changes), the
    choice ``mode``.
    """
    film = analyze_film(project, frame_rate=rate, scan=ScanType.PROGRESSIVE, **video)  # type: ignore[arg-type]
    film.deinterlace = mode
    return film


def expected(disc: FrameRate | None, source: FrameRate | None) -> list[str]:
    """What the plan says against fields built from a progressive ``source``, spelled out."""
    if disc is None:
        return [NO_DISC]
    if disc == FPS_23_976:
        return [NOT_A_DISC]
    if source is None:
        return [NO_RATE.format(disc=disc.label)]
    if (disc, source) in AVAILABLE:
        return []
    double = "50" if disc == FPS_25 else "59.94"
    return [WRONG_RATE.format(source=source.label, disc=disc.label, double=double)]


class TestWhichRatesCanHaveThem:
    @pytest.mark.parametrize(
        "source", [FPS_25, FPS_29_97, FPS_50, FPS_59_94, FPS_60, FPS_100, FPS_47_952, UNKNOWN]
    )
    @pytest.mark.parametrize("disc", [FPS_23_976, FPS_25, FPS_29_97, None])
    def test_the_rate_of_the_source_is_twice_that_of_a_disc_that_has_fields(
        self, sample_project: Project, disc: FrameRate | None, source: FrameRate | None
    ) -> None:
        film = progressive(sample_project, source)
        found = field_coding_problems(film, disc)
        assert found == expected(disc, source), (disc, source)
        can = (disc, source) in AVAILABLE
        assert (field_coding_for(film, disc) is BUILT_ORDER) is can
        assert fields_built(film, disc) is can

    def test_the_three_pairs_are_the_only_ones(self) -> None:
        assert set(FIELD_RATES) == {FPS_25, FPS_29_97}
        assert {(disc.label, source.label) for disc, source in AVAILABLE} == {
            ("25", "50"),
            ("29.97", "59.94"),
            ("29.97", "60.000"),
        }

    @pytest.mark.parametrize(
        ("rate", "can"),
        [
            pytest.param(FrameRate(50195, 1000), True, id="0.39 % over"),
            pytest.param(FrameRate(49805, 1000), True, id="0.39 % under"),
            pytest.param(FrameRate(50205, 1000), False, id="0.41 % over"),
            pytest.param(FrameRate(49795, 1000), False, id="0.41 % under"),
            pytest.param(FrameRate(51), False, id="2 % over"),
            pytest.param(FrameRate(52500, 1000), False, id="5 % over"),
        ],
    )
    def test_the_rate_of_a_source_is_twice_the_disc_within_four_thousandths(
        self, sample_project: Project, rate: FrameRate, can: bool
    ) -> None:
        # the tolerance that tells 60 from 59.94 on a disc at 29.97 (the same as the table of the
        # conversions), not a wider one: 51 pictures a second are not twice 25
        film = progressive(sample_project, rate)
        assert (field_coding_problems(film, FPS_25) == []) is can
        assert fields_built(film, FPS_25) is can

    @pytest.mark.parametrize("disc", [FPS_25, FPS_29_97])
    def test_the_reason_names_the_two_rates_the_disc_asks_for(
        self, sample_project: Project, disc: FrameRate
    ) -> None:
        film = progressive(sample_project, disc)  # a progressive video at the rate of the disc
        (reason,) = field_coding_problems(film, disc)
        double = FrameRate(disc.numerator * 2, disc.denominator).label
        assert reason == (
            f"source à {disc.label} i/s : un disque à {disc.label} i/s demande une source "
            f"progressive à {double} i/s ou entrelacée à {disc.label} i/s"
        )

    def test_a_disc_without_fields_is_the_only_thing_said_about_it(
        self, sample_project: Project
    ) -> None:
        # the rate of the source is not judged against a disc that has no fields at all
        film = progressive(sample_project, FPS_47_952)
        assert field_coding_problems(film, FPS_23_976) == [NOT_A_DISC]
        film = progressive(sample_project, FPS_24)
        assert field_coding_problems(film, FPS_24) == ["disque à 24 i/s, il faut 25 ou 29.97 i/s"]

    def test_a_disc_that_is_not_given_is_not_judged_to_have_them(
        self, sample_project: Project
    ) -> None:
        # the fields of a progressive video depend on the disc entirely
        film = progressive(sample_project, FPS_50)
        assert field_coding_problems(film, None) == [NO_DISC]
        assert field_coding_for(film, None) is None and not fields_built(film, None)


class TestWhatDoesNotMatter:
    @pytest.mark.parametrize(
        "change",
        [
            pytest.param({"width": 1280, "height": 720}, id="720p"),
            pytest.param({"width": 3840, "height": 2160}, id="2160p"),
            pytest.param({"width": 1440, "height": 1080}, id="1440x1080"),
            pytest.param({"width": 1920, "height": 800}, id="1920x800"),
            pytest.param({"width": 853, "height": 479}, id="odd size"),
            pytest.param({"pixel_format": "yuv422p"}, id="4:2:2"),
            pytest.param({"pixel_format": "yuv444p"}, id="4:4:4"),
            pytest.param({"pixel_format": "yuv420p10le"}, id="10 bits"),
            pytest.param({"pixel_format": None}, id="unknown colors"),
            pytest.param({"field_order": FieldOrder.BFF}, id="an order that nothing uses"),
        ],
    )
    def test_the_size_the_colors_and_the_order_are_not_conditions(
        self, sample_project: Project, change: dict[str, object]
    ) -> None:
        # the picture is scaled, padded and brought to 4:2:0 as a whole picture before the fields
        # are made of it: nothing is blended (measured on the real clips)
        film = progressive(sample_project, FPS_50, **change)
        assert field_coding_problems(film, FPS_25) == []
        assert fields_built(film, FPS_25)

    def test_the_fields_built_have_the_top_field_first_whatever_the_file_says(
        self, sample_project: Project
    ) -> None:
        film = progressive(sample_project, FPS_50, field_order=FieldOrder.BFF)
        assert field_coding_for(film, FPS_25) is FieldOrder.TFF is BUILT_ORDER
        assert first_field_name(BUILT_ORDER) == "la trame du haut"


class TestWhatItNeeds:
    def test_a_title_that_is_not_analysed_is_not_judged_to_have_them(
        self, sample_project: Project
    ) -> None:
        film = progressive(sample_project, FPS_50)
        film.media = None
        assert field_coding_problems(film, FPS_25) == ["titre non analysé"]
        assert field_coding_for(film, FPS_25) is None and not fields_built(film, FPS_25)
        # the disc is said first, as for the other route
        assert field_coding_problems(film, FPS_23_976) == [NOT_A_DISC, "titre non analysé"]

    def test_a_file_without_a_video_stream_is_not_judged_to_have_them(
        self, sample_project: Project
    ) -> None:
        film = progressive(sample_project, FPS_50)
        assert film.media is not None
        film.media.video = None
        assert field_coding_problems(film, FPS_25) == ["titre non analysé"]
        assert not fields_built(film, FPS_25)

    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.ON])
    @pytest.mark.parametrize(("disc", "source"), sorted(AVAILABLE, key=str))
    def test_only_the_choice_of_the_title_turns_them_on(
        self, sample_project: Project, mode: Deinterlace, disc: FrameRate, source: FrameRate
    ) -> None:
        film = progressive(sample_project, source, mode)
        assert field_coding_problems(film, disc) == []  # the video could have them
        assert field_coding_for(film, disc) is None
        assert not fields_built(film, disc)  # and it does not: it did not ask

    def test_it_is_never_chosen_by_the_automatic_mode_at_the_other_rate(
        self, sample_project: Project
    ) -> None:
        # the title that asks for fields is told ``AUTO`` when it cannot: nothing is built
        film = progressive(sample_project, FPS_59_94)
        assert not fields_built(film, FPS_25) and field_coding_for(film, FPS_25) is None


class TestAnInterlacedVideoKeepsTheRouteItHad:
    """The conditions of the video that is made of fields are the ones of the release before:
    the same reasons, the same wording, the order of the source.
    """

    def interlaced(self, project: Project, rate: FrameRate | None, **video: object) -> Title:
        film = analyze_film(
            project,
            frame_rate=rate,
            scan=ScanType.INTERLACED,
            field_order=video.pop("field_order", FieldOrder.TFF),  # type: ignore[arg-type]
            **video,  # type: ignore[arg-type]
        )
        film.deinterlace = Deinterlace.FIELDS
        return film

    @pytest.mark.parametrize("order", [FieldOrder.TFF, FieldOrder.BFF])
    @pytest.mark.parametrize("disc", [FPS_25, FPS_29_97])
    def test_the_fields_are_kept_in_the_order_of_the_source(
        self, sample_project: Project, disc: FrameRate, order: FieldOrder
    ) -> None:
        film = self.interlaced(sample_project, disc, field_order=order)
        assert field_coding_problems(film, disc) == []
        assert field_coding_for(film, disc) is order
        assert not fields_built(film, disc)  # kept, not built

    @pytest.mark.parametrize(
        ("rate", "disc"), [(FPS_50, FPS_25), (FPS_59_94, FPS_29_97), (FPS_60, FPS_29_97)]
    )
    def test_an_interlaced_video_at_twice_the_rate_does_not_have_fields_built(
        self, sample_project: Project, rate: FrameRate, disc: FrameRate
    ) -> None:
        # the rate of an interlaced stream can be that of its fields: it is not a progressive
        # source at twice the rate, and the route that builds the fields is not for it
        film = self.interlaced(sample_project, rate)
        (reason,) = field_coding_problems(film, disc)
        assert reason == f"source à {rate.label} i/s, le disque est à {disc.label} i/s"
        assert field_coding_for(film, disc) is None and not fields_built(film, disc)

    def test_the_reasons_are_the_ones_of_the_interlaced_route(
        self, sample_project: Project
    ) -> None:
        film = self.interlaced(
            sample_project, FPS_50, width=1280, height=720, pixel_format="yuv422p", field_order=None
        )
        assert field_coding_problems(film, FPS_23_976) == [
            NOT_A_DISC,
            "ordre des trames inconnu (analysez de nouveau le fichier)",
            "image de 1280×720, il faut 1920×1080",
            "source à 50 i/s, le disque est à 23.976 i/s",
            "couleurs en yuv422p, il faut du 4:2:0",
        ]

    def test_the_disc_that_is_left_out_is_not_judged_for_an_interlaced_video(
        self, sample_project: Project
    ) -> None:
        film = self.interlaced(sample_project, FPS_29_97)
        assert field_coding_problems(film, None) == []
        assert field_coding_for(film, None) is FieldOrder.TFF
        assert not fields_built(film, None)

    def test_a_video_that_is_not_announced_interlaced_is_progressive_for_the_route(
        self, sample_project: Project
    ) -> None:
        # a file that says nothing about fields is judged by its rate, whatever its field order
        film = analyze_film(
            sample_project,
            frame_rate=FPS_29_97,
            scan=ScanType.PROGRESSIVE,
            field_order=FieldOrder.TFF,
        )
        film.deinterlace = Deinterlace.FIELDS
        assert field_coding_problems(film, FPS_29_97) == [
            WRONG_RATE.format(source="29.97", disc="29.97", double="59.94")
        ]
