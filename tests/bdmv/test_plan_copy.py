"""The copy of the video in the plan (EXPERIMENTAL): which formats a title can be copied in
(the table of ``bdstyler.bdmv.copy_rules``), what the plan says of them, how the choices of
deinterlacing and of 1080i go with a copy, and what encodes a title if its copy is refused when
the clip is examined.
"""

from __future__ import annotations

import dataclasses
import itertools
from collections.abc import Iterator
from typing import Any

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.copy_rules import COPY_RULES
from bdstyler.bdmv.plan import (
    DiscPlan,
    PlanError,
    TitlePlan,
    compile_project,
    copy_refusals,
    deinterlace_for,
    forced_copy_hint,
    plan_from_json,
    plan_to_json,
    without_forced_copy_box,
)
from bdstyler.core.video_format import apply_video_format
from bdstyler.i18n import join_list
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    DiscType,
    EncodingMode,
    FieldOrder,
    FrameRate,
    Project,
    ScanType,
    Severity,
    Title,
    VideoFormat,
)

from .clip_support import command_for, graph_of, x264_params
from .film_support import analyze_film, film_warnings

HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
INTERLACED = ScanType.INTERLACED
TFF, BFF = FieldOrder.TFF, FieldOrder.BFF
VIDEO_1080 = "1920×1080 progressif à 23.976 i/s, 1440×1080 progressif (pixels 4:3) à 23.976 i/s, "
FORMATS_1080 = VIDEO_1080 + "1920×1080 entrelacé à 25 ou 29.97 i/s"
FORMATS_720 = "1280×720 progressif à 23.976, 50 ou 59.94 i/s"
#: What a title of each format of the table is: the rate of its disc, the format of the disc, what
#: the analysis says of its video, and the format as the plan names it.
FORMATS: dict[str, tuple[FrameRate, VideoFormat, dict[str, Any], str]] = {
    "1080p23.976": (FPS_23_976, HD_1080, {}, "1920×1080 progressif à 23.976 i/s"),
    "1440x1080p23.976": (
        FPS_23_976,
        HD_1080,
        {"width": 1440, "display_aspect_ratio": "16:9"},
        "1440×1080 progressif (pixels 4:3) à 23.976 i/s",
    ),
    "1080i25": (
        FPS_25,
        HD_1080,
        {"scan": INTERLACED, "field_order": TFF},
        "1920×1080 entrelacé à 25 i/s",
    ),
    "1080i29.97": (
        FPS_29_97,
        HD_1080,
        {"scan": INTERLACED, "field_order": BFF},
        "1920×1080 entrelacé à 29.97 i/s",
    ),
    "720p23.976": (
        FPS_23_976,
        HD_720,
        {"width": 1280, "height": 720},
        "1280×720 progressif à 23.976 i/s",
    ),
    "720p50": (FPS_50, HD_720, {"width": 1280, "height": 720}, "1280×720 progressif à 50 i/s"),
    "720p59.94": (
        FPS_59_94,
        HD_720,
        {"width": 1280, "height": 720},
        "1280×720 progressif à 59.94 i/s",
    ),
}
#: What the plan says of the sound of the film, which a copy of the video does not change.
AUDIO = {"title.audio_lossy"}
#: What the plan says of a title that is copied or encoded, none of which a copy has to say.
ENCODING_NOTES = {
    "title.fields_native",
    "title.fields_unavailable",
    "title.deinterlaced",
    "title.interlaced_source",
    "title.video_reencoded",
    "title.frame_rate_resampled",
}


def disc_of(project: Project, rate: FrameRate, video_format: VideoFormat) -> None:
    """Makes ``project`` a disc of ``video_format`` at ``rate``, its menus following."""
    apply_video_format(project, video_format)
    project.disc.frame_rate = rate


def film_of(
    project: Project,
    key: str,
    *,
    encoding: EncodingMode = EncodingMode.REMUX,
    mode: Deinterlace = Deinterlace.AUTO,
    **video: Any,
) -> Title:
    """The film of ``project`` as the format ``key`` of the table, on a disc of that format and
    rate, asked for as ``encoding``, with the choice ``mode``; ``video`` changes the analysis.
    """
    rate, video_format, analysis, _ = FORMATS[key]
    disc_of(project, rate, video_format)
    film = analyze_film(project, **{"frame_rate": rate, **analysis, **video})
    assert film.media is not None and film.media.video is not None
    film.media.video.bit_rate = 25_000_000
    film.encoding, film.deinterlace = encoding, mode
    return film


def warning(plan: DiscPlan, code: str) -> str:
    (found,) = [w.message for w in plan.warnings if w.code == code]
    return found


def encoding_of(title: TitlePlan) -> tuple[bool, FieldOrder | None, bool, int]:
    """What encodes a movie: the deinterlacer, the fields, the fields built, the pictures kept."""
    return title.deinterlace, title.field_coding, title.fields_built, title.frame_pick


class TestEveryFormatOfTheTableIsCopied:
    def test_the_formats_here_are_the_rows_of_the_table(self) -> None:
        rows = {
            (rule.video_format, rule.rate, rule.size, rule.scan, rule.sar) for rule in COPY_RULES
        }
        said = set()
        for rate, video_format, analysis, _ in FORMATS.values():
            size = (analysis.get("width", 1920), analysis.get("height", 1080))
            sar = (4, 3) if size == (1440, 1080) else (1, 1)
            scan = analysis.get("scan", ScanType.PROGRESSIVE)
            said.add((video_format, rate, size, scan, sar))
        assert said == rows

    @pytest.mark.parametrize("key", FORMATS)
    def test_a_title_that_asks_for_the_copy_gets_it_and_is_told_the_format(
        self, sample_project: Project, key: str
    ) -> None:
        film = film_of(sample_project, key)
        assert copy_refusals(film, sample_project.disc.frame_rate, FORMATS[key][1]) == []
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.copy_video and title.copy_bps == 25_000_000 and title.frame_pick == 1
        text = warning(plan, "title.video_copied")
        assert text.startswith(f"« Film » : vidéo copiée sans ré-encodage ({FORMATS[key][3]}) — ")
        assert "expérimental, à vérifier sur une platine" in text
        assert "title.copy_refused" not in film_warnings(plan, film)
        assert film_warnings(plan, film).isdisjoint(ENCODING_NOTES)
        # the other title of the disc is encoded as it was
        assert not plan.titles[1].copy_video
        assert plan_from_json(plan_to_json(plan)) == plan

    @pytest.mark.parametrize("key", FORMATS)
    def test_the_same_video_in_the_automatic_mode_is_encoded_with_a_hint_to_ask_for_the_copy(
        self, sample_project: Project, key: str
    ) -> None:
        film = film_of(sample_project, key, encoding=EncodingMode.AUTO)
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        assert "title.video_reencoded" in film_warnings(plan, film)
        assert "title.video_copied" not in film_warnings(plan, film)

    @pytest.mark.parametrize("key", FORMATS)
    def test_a_copy_is_only_for_the_title_that_asks_for_it(
        self, sample_project: Project, key: str
    ) -> None:
        film_of(sample_project, key)
        bonus = sample_project.titles[1]
        bonus.media = dataclasses.replace(sample_project.titles[0].media)  # type: ignore[type-var]
        bonus.encoding = EncodingMode.AUTO
        plan = compile_project(sample_project)
        assert [title.copy_video for title in plan.titles] == [True, False]
        assert film_warnings(plan, bonus) >= {"title.video_reencoded"}


class TestEveryOtherSourceIsEncodedAndSaysWhyWithTheFormatsOfTheDisc:
    @pytest.mark.parametrize(
        ("key", "disc", "video_format", "listed", "also"),
        [
            # a 1920×1080 video onto a 720 disc: the size of the disc is not the video's
            ("1080p23.976", FPS_50, HD_720, FORMATS_720, ["cadence de 23.976 i/s, celle"]),
            ("1080p23.976", FPS_23_976, HD_720, FORMATS_720, []),
            # a 720 video onto a 1080 disc
            ("720p50", FPS_25, HD_1080, FORMATS_1080, ["cadence de 50 i/s, celle du disque"]),
            ("720p23.976", FPS_23_976, HD_1080, FORMATS_1080, []),
            # the anamorphic format at a rate that has none, the interlaced one at 1440
            ("1440x1080p23.976", FPS_25, HD_1080, "", ["cadence de 23.976 i/s, celle"]),
        ],
    )
    def test_another_format_of_the_disc(
        self,
        sample_project: Project,
        key: str,
        disc: FrameRate,
        video_format: VideoFormat,
        listed: str,
        also: list[str],
    ) -> None:
        film = film_of(sample_project, key)
        disc_of(sample_project, disc, video_format)
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        text = warning(plan, "title.copy_refused")
        assert text.startswith("« Film » : copie de la vidéo impossible (")
        assert text.endswith("), elle sera ré-encodée.")
        if listed:
            assert f"copie limitée pour l'instant au H.264 en {listed}" in text
        for fragment in also:
            assert fragment in text
        assert "title.video_copied" not in film_warnings(plan, film)

    def test_the_list_is_the_one_of_the_format_of_the_disc(self, sample_project: Project) -> None:
        film_of(sample_project, "1080p23.976")
        disc_of(sample_project, FPS_50, HD_720)
        text = warning(compile_project(sample_project), "title.copy_refused")
        assert FORMATS_720 in text and "1440×1080" not in text

    def test_1080p24_says_that_no_disc_declares_it(self, sample_project: Project) -> None:
        film = film_of(sample_project, "1080p23.976", frame_rate=FPS_24)
        reasons = copy_refusals(film, FPS_23_976)
        assert reasons[0] == "24 images par seconde : le disque ne les déclare pas"
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        assert "24 images par seconde : le disque ne les déclare pas" in warning(
            plan, "title.copy_refused"
        )

    @pytest.mark.parametrize("video_format", [HD_1080, HD_720])
    def test_a_title_that_is_not_analysed_is_encoded(
        self, sample_project: Project, video_format: VideoFormat
    ) -> None:
        disc_of(sample_project, FPS_50 if video_format is HD_720 else FPS_25, video_format)
        film = sample_project.titles[0]
        film.encoding = EncodingMode.REMUX
        assert copy_refusals(film, sample_project.disc.frame_rate, video_format) == [
            "titre non analysé"
        ]
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        assert "(titre non analysé)" in warning(plan, "title.copy_refused")

    def test_a_1440x1080_video_whose_pixels_are_square_is_encoded(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1440x1080p23.976", display_aspect_ratio="4:3")
        assert copy_refusals(film, FPS_23_976) == ["image au format 4:3 (16:9 attendu)"]
        assert not compile_project(sample_project).titles[0].copy_video


class TestAnInterlacedTitle:
    """1080i at 25 and at 29.97: the copy keeps the fields as the source has them."""

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF], ids=lambda m: m.value)
    def test_the_automatic_mode_and_off_copy_it(
        self, sample_project: Project, key: str, mode: Deinterlace
    ) -> None:
        film = film_of(sample_project, key, mode=mode)
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.copy_video and title.field_coding is None and not title.fields_built
        # said once, as a copy: nothing about a comb, a deinterlacer or an encoding
        assert film_warnings(plan, film) - AUDIO == {"title.video_copied"}
        assert "les trames de la source sont gardées" in warning(
            plan, "title.video_copied"
        ).replace("Les trames", "les trames")

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_the_note_of_the_copy_says_that_the_encoding_that_replaces_it_follows_the_choice(
        self, sample_project: Project, key: str
    ) -> None:
        film_of(sample_project, key)
        text = warning(compile_project(sample_project), "title.video_copied")
        assert "ses chapitres iront sur les images clés les plus proches" in text
        assert text.endswith(
            "si l'examen de la copie la refuse, elle sera ré-encodée comme le désentrelacement "
            "du titre le demande."
        )

    @pytest.mark.parametrize(
        "key", [key for key, row in FORMATS.items() if row[2].get("scan") is not INTERLACED]
    )
    def test_a_progressive_copy_does_not_speak_of_fields_nor_of_a_choice_of_deinterlacing(
        self, sample_project: Project, key: str
    ) -> None:
        film_of(sample_project, key)
        text = warning(compile_project(sample_project), "title.video_copied")
        assert "trames" not in text and "désentrelacement" not in text

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_deinterlacing_that_is_asked_for_refuses_the_copy_and_says_so(
        self, sample_project: Project, key: str
    ) -> None:
        film = film_of(sample_project, key, mode=Deinterlace.ON)
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].deinterlace
        assert warning(plan, "title.copy_refused") == (
            "« Film » : copie de la vidéo impossible (désentrelacement demandé), elle sera "
            "ré-encodée."
        )
        assert {"title.deinterlaced", "title.copy_refused"} <= film_warnings(plan, film)
        assert "title.video_copied" not in film_warnings(plan, film)

    @pytest.mark.parametrize(("key", "order"), [("1080i25", TFF), ("1080i29.97", BFF)])
    def test_the_fields_asked_for_are_what_a_copy_keeps(
        self, sample_project: Project, key: str, order: FieldOrder
    ) -> None:
        film = film_of(sample_project, key, mode=Deinterlace.FIELDS)
        assert film.media is not None and film.media.video is not None
        assert film.media.video.field_order is order
        rate = sample_project.disc.frame_rate
        assert copy_refusals(film, rate) == []  # "1080i natif demandé" is lifted
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.copy_video and not title.fields_built and not title.deinterlace
        # the order of the fields is the one that the encoding that replaces the copy would code
        assert title.field_coding is order
        assert film_warnings(plan, film) - AUDIO == {"title.video_copied"}

    def test_the_fields_asked_for_of_a_source_whose_order_is_unknown_are_still_copied(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080i25", mode=Deinterlace.FIELDS, field_order=None)
        assert copy_refusals(film, FPS_25) == []
        plan = compile_project(sample_project)
        # a copy keeps whatever order the stream has; a re-encode would deinterlace (no order)
        assert plan.titles[0].copy_video and plan.titles[0].field_coding is None
        assert plan.titles[0].deinterlace
        assert film_warnings(plan, film) - AUDIO == {"title.video_copied"}

    def test_the_fields_asked_for_of_a_progressive_video_still_refuse_the_copy(
        self, sample_project: Project
    ) -> None:
        # 50p onto a 25 disc: only an encoding can weave its pictures into fields
        film = film_of(
            sample_project,
            "1080i25",
            frame_rate=FPS_50,
            scan=ScanType.PROGRESSIVE,
            field_order=None,
            mode=Deinterlace.FIELDS,
        )
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert not title.copy_video and title.fields_built
        text = warning(plan, "title.copy_refused")
        assert "cadence 50 progressive non admise en 1920×1080" in text
        assert "1080i natif demandé" in text
        assert "title.video_copied" not in film_warnings(plan, film)

    def test_the_fields_asked_for_of_a_title_that_is_not_analysed_are_no_copy(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.frame_rate = FPS_25
        film = sample_project.titles[0]
        film.encoding, film.deinterlace = EncodingMode.REMUX, Deinterlace.FIELDS
        assert copy_refusals(film, FPS_25) == ["titre non analysé", "1080i natif demandé"]

    def test_the_fields_asked_for_of_an_interlaced_video_at_another_rate_say_the_rate(
        self, sample_project: Project
    ) -> None:
        # 25 fields a second onto a 23.976 disc: the rate is the one thing against it
        film = film_of(sample_project, "1080i25", mode=Deinterlace.FIELDS)
        sample_project.disc.frame_rate = FPS_23_976
        assert copy_refusals(film, FPS_23_976) == [
            "cadence de 25 i/s, celle du disque est de 23.976 i/s",
            "il faut un disque 1080i à 25 i/s, à régler dans la fenêtre de compilation",
        ]
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        assert warning(plan, "title.copy_refused") == (
            "« Film » : copie de la vidéo impossible (cadence de 25 i/s, celle du disque est de "
            "23.976 i/s ; il faut un disque 1080i à 25 i/s, à régler dans la fenêtre de "
            "compilation), elle sera ré-encodée."
        )

    def test_an_interlaced_video_of_the_other_rate_of_the_format_is_encoded(
        self, sample_project: Project
    ) -> None:
        film_of(sample_project, "1080i25")
        sample_project.disc.frame_rate = FPS_29_97
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].deinterlace
        assert "cadence de 25 i/s, celle du disque est de 29.97 i/s" in warning(
            plan, "title.copy_refused"
        )

    def test_a_copied_interlaced_title_travels_as_json(self, sample_project: Project) -> None:
        film_of(sample_project, "1080i25", mode=Deinterlace.FIELDS)
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan
        assert plan_from_json(plan_to_json(plan)).titles[0].field_coding is TFF


class TestWhatEncodesATitleIfItsCopyIsRefused:
    """The writer encodes a title whose copy the examination of the clip refuses; it is the
    encoding that the title would have had without the copy: the plan says it, with the flags of
    the title.
    """

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.FIELDS])
    def test_a_title_is_planned_to_be_encoded_as_it_would_be_without_the_copy(
        self, sample_project: Project, key: str, mode: Deinterlace
    ) -> None:
        film = film_of(sample_project, key, mode=mode)
        copied = compile_project(sample_project).titles[0]
        film.encoding = EncodingMode.TRANSCODE
        encoded = compile_project(sample_project).titles[0]
        assert copied.copy_video and not encoded.copy_video
        assert encoding_of(copied) == encoding_of(encoded)

    @pytest.mark.parametrize(
        ("key", "mode", "present", "absent"),
        [
            ("1080i25", Deinterlace.AUTO, ["bwdif"], ["tff=1", "bff=1"]),
            ("1080i25", Deinterlace.OFF, [], ["bwdif", "tff=1", "bff=1"]),
            ("1080i25", Deinterlace.FIELDS, ["tff=1:pic-struct=1"], ["bwdif", "bff=1"]),
            ("1080i29.97", Deinterlace.AUTO, ["bwdif"], ["tff=1", "bff=1"]),
            ("1080i29.97", Deinterlace.OFF, [], ["bwdif", "tff=1", "bff=1"]),
            ("1080i29.97", Deinterlace.FIELDS, ["bff=1:pic-struct=1"], ["bwdif", "tff=1"]),
        ],
    )
    def test_the_clip_made_instead_has_the_deinterlacer_or_the_fields_the_title_asks_for(
        self,
        sample_project: Project,
        key: str,
        mode: Deinterlace,
        present: list[str],
        absent: list[str],
    ) -> None:
        film_of(sample_project, key, mode=mode)
        rate = sample_project.disc.frame_rate
        fps = (rate.numerator, rate.denominator)
        title = compile_project(sample_project).titles[0]
        assert title.copy_video
        # while it is copied, nothing of it reaches the command
        copied = command_for(title=title, fps=fps, copy=True)
        assert copied[copied.index("-c:v") + 1] == "copy"
        assert "bwdif" not in " ".join(copied) and "-x264-params" not in copied
        # the writer encodes the title with the same plan, the copy taken off
        encoded = command_for(title=title, fps=fps, copy=False)
        text = graph_of(encoded) + " " + x264_params(encoded)
        for fragment in present:
            assert fragment in text
        for fragment in absent:
            assert fragment not in text
        assert "fake-interlaced=1:pic-struct=1" in text or mode is Deinterlace.FIELDS

    def test_the_title_that_is_copied_is_deinterlaced_by_the_encoding_that_replaces_it(
        self, sample_project: Project
    ) -> None:
        film_of(sample_project, "1080i25")
        title = compile_project(sample_project).titles[0]
        assert title.copy_video and title.deinterlace and title.field_coding is None

    def test_the_automatic_mode_follows_the_analysis_as_deinterlace_for_says(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080i25")
        assert deinterlace_for(film)
        film = film_of(sample_project, "1080p23.976")
        assert not deinterlace_for(film)
        assert not compile_project(sample_project).titles[0].deinterlace


class TestAnyChoiceAnyAnalysis:
    """Over every choice, way of encoding, analysis and disc, the plan of a copy holds."""

    SOURCES: tuple[tuple[FrameRate, ScanType, tuple[int, int]], ...] = tuple(
        itertools.product(
            (FPS_23_976, FPS_25, FPS_29_97, FPS_50, FPS_59_94),
            ScanType,
            ((1920, 1080), (1280, 720)),
        )
    )
    DISCS = (
        (FPS_23_976, HD_1080),
        (FPS_25, HD_1080),
        (FPS_29_97, HD_1080),
        (FPS_23_976, HD_720),
        (FPS_50, HD_720),
        (FPS_59_94, HD_720),
    )

    def cases(self, project: Project) -> Iterator[tuple[Any, TitlePlan, TitlePlan, DiscPlan]]:
        for (rate, video_format), (source, scan, size), mode in itertools.product(
            self.DISCS, self.SOURCES, Deinterlace
        ):
            disc_of(project, rate, video_format)
            film = analyze_film(
                project,
                frame_rate=source,
                scan=scan,
                field_order=TFF if scan is INTERLACED else None,
                width=size[0],
                height=size[1],
            )
            film.deinterlace, film.encoding = mode, EncodingMode.REMUX
            plan = compile_project(project)
            film.encoding = EncodingMode.TRANSCODE
            context = (rate.label, video_format.value, source.label, scan.value, size, mode.value)
            yield context, plan.titles[0], compile_project(project).titles[0], plan

    def test_what_is_copied_is_never_converted_nor_woven_nor_asked_to_be_deinterlaced(
        self, sample_project: Project
    ) -> None:
        copied: set[tuple[str, str, str]] = set()
        for context, title, encoded, plan in self.cases(sample_project):
            mode = Deinterlace(context[-1])
            codes = {w.code for w in plan.warnings if w.title_id == title.source_id}
            if not title.copy_video:
                assert "title.copy_refused" in codes, context
                assert "title.video_copied" not in codes, context
                continue
            copied.add((context[1], context[3], mode.value))
            assert not title.fields_built and title.frame_pick == 1, context
            assert mode is not Deinterlace.ON, context
            assert title.field_coding is None or mode is Deinterlace.FIELDS, context
            # what encodes the title if the copy is refused: the encoding of the same title
            assert encoding_of(title) == encoding_of(encoded), context
            assert not (title.field_coding and title.deinterlace), context
            assert "title.video_copied" in codes and "title.copy_refused" not in codes, context
            assert codes.isdisjoint(ENCODING_NOTES), context
            if title.field_coding is not None or title.deinterlace:
                assert context[3] == "interlaced", context  # only an interlaced video has either
        # the property is not an empty one: every kind of copy was met, with every choice
        assert {("1080", "progressive"), ("1080", "interlaced"), ("720", "progressive")} == {
            (fmt, scan) for fmt, scan, _ in copied
        }
        assert {mode for _, scan, mode in copied if scan == "interlaced"} == {
            "auto",
            "off",
            "fields",
        }

    def test_the_title_that_is_not_copied_has_the_plan_that_it_had(
        self, sample_project: Project
    ) -> None:
        for context, title, encoded, _ in self.cases(sample_project):
            if not title.copy_video:
                assert encoding_of(title) == encoding_of(encoded), context
                assert title.copy_bps is None, context


class TestProgressivePicturesCodedAsInterlaced:
    """PsF (``VideoStreamInfo.interlaced_coding``), as cameras record 25p and as BDStyler's own 25
    and 29.97 discs are made: a 1080i disc carries it, so it is copied onto one as it is.
    """

    PSF: dict[str, Any] = {
        "scan": ScanType.PROGRESSIVE,
        "field_order": None,
        "interlaced_coding": True,
    }

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_it_is_copied_onto_a_1080i_disc_without_forcing_anything(
        self, sample_project: Project, key: str
    ) -> None:
        film = film_of(sample_project, key, **self.PSF)
        assert copy_refusals(film, sample_project.disc.frame_rate, HD_1080) == []
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.copy_video and not title.copy_unchecked and not title.deinterlace
        text = warning(plan, "title.video_copied")
        said = f"{FORMATS[key][3]}, images progressives (PsF)"
        assert f"vidéo copiée sans ré-encodage ({said}) — " in text
        assert "trames de la source" not in text  # its pictures are progressive
        assert film_warnings(plan, film).isdisjoint(ENCODING_NOTES)

    def test_it_is_copied_when_native_1080i_is_asked_for(self, sample_project: Project) -> None:
        """A copy keeps the coding of the source, which is what « 1080i natif » asks for."""
        film_of(sample_project, "1080i25", mode=Deinterlace.FIELDS, **self.PSF)
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video

    def test_the_automatic_mode_neither_deinterlaces_it_nor_forgets_the_copy(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080i25", encoding=EncodingMode.AUTO, **self.PSF)
        plan = compile_project(sample_project)
        assert not plan.titles[0].deinterlace and not plan.titles[0].copy_video
        assert "title.video_reencoded" in film_warnings(plan, film)

    def test_a_disc_of_another_rate_is_told_which_one_takes_it(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080p23.976", frame_rate=FPS_25, **self.PSF)
        reasons = copy_refusals(film, FPS_23_976, HD_1080)
        hint = "il faut un disque 1080i à 25 i/s, à régler dans la fenêtre de compilation"
        assert reasons[-1] == hint


class TestAForcedCopyOfProgressivePicturesAt25Or2997:
    """1920×1080 coded in progressive pictures at 25 or 29.97, which Blu-ray has interlaced only: a
    forced copy takes it onto a 1080 disc of its rate, its title declared 1080p.
    """

    FRAMES: dict[str, Any] = {"scan": ScanType.PROGRESSIVE, "field_order": None}

    def forced(self, project: Project, key: str, **video: Any) -> Title:
        film = film_of(project, key, **{**self.FRAMES, **video})
        film.copy_unchecked = True
        return film

    @pytest.mark.parametrize("coding", [False, None], ids=["read", "not read"])
    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_it_is_copied_onto_a_disc_of_its_rate_and_the_plan_says_so(
        self, sample_project: Project, key: str, coding: bool | None
    ) -> None:
        film = self.forced(sample_project, key, interlaced_coding=coding)
        rate = FORMATS[key][0]
        assert copy_refusals(film, rate, HD_1080, forced=True) == []
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.copy_video and title.copy_unchecked and title.video_rate is None
        assert title.declared_progressive and not title.deinterlace
        forced = warning(plan, "title.video_copied")
        # what the pictures are is not said for a header that was not read: it may be a PsF
        if coding is None:
            said = f"1920×1080 à {rate.label} i/s, progressif ou PsF"
        else:
            said = f"1920×1080 progressif à {rate.label} i/s, hors norme"
        start = f"« Film » : copie forcée de la vidéo, sans ré-encodage ({said}) — "
        assert forced.startswith(start)
        assert "Contrôles de l'analyse ignorés : " in forced
        assert "progressive non admise en 1920×1080" in forced
        if coding is None:  # the files declare 1080p only if the pictures are progressive
            assert "title.video_off_standard" not in film_warnings(plan, film)
            both = warning(plan, "title.video_reanalyze")
            assert f"(PsF), la vidéo est au format du disque (1080i à {rate.label} i/s)" in both
            assert f"sort de la norme Blu-ray, qui n'a pas de 1080p à {rate.label} i/s" in both
        else:
            assert "title.video_reanalyze" not in film_warnings(plan, film)
            assert warning(plan, "title.video_off_standard") == (
                f"« Film » : hors de la norme Blu-ray, qui n'a pas de 1080p à {rate.label} i/s. "
                "Les fichiers de ce titre le déclarent quand même ; les menus et les autres titres "
                "gardent le format et la cadence du disque. Des platines peuvent refuser de le "
                "lire : expérimental, jamais essayé sur une platine."
            )
        assert "title.video_reencoded" not in film_warnings(plan, film)
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_a_copy_box_left_ticked_on_a_title_no_longer_copied_declares_nothing(
        self, sample_project: Project
    ) -> None:
        """The box stays ticked when the treatment is set back to automatic: the video is encoded
        as any other, whose files declare the disc's format."""
        film = film_of(sample_project, "1080i25", encoding=EncodingMode.AUTO, **self.FRAMES)
        film.copy_unchecked = True
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and not plan.titles[0].declared_progressive
        assert BdmvkitWriter().unsupported(plan) == []

    def test_the_box_is_not_told_of_when_a_filter_stands_in_the_way(
        self, sample_project: Project
    ) -> None:
        """Forcing would not keep the copy of a title that is asked for a deinterlacing."""
        film = film_of(sample_project, "1080i25", mode=Deinterlace.ON, **self.FRAMES)
        plan = compile_project(sample_project)
        assert "title.copy_refused" in film_warnings(plan, film)
        assert "title.copy_forceable" not in film_warnings(plan, film)

    def test_the_shape_of_the_picture_is_named_with_the_checks_that_it_goes_without(
        self, sample_project: Project
    ) -> None:
        self.forced(sample_project, "1080i25", display_aspect_ratio="4:3")
        text = warning(compile_project(sample_project), "title.video_copied")
        assert "image au format 4:3 (16:9 attendu)" in text

    def test_without_the_box_it_is_encoded_and_told_of_the_box(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080i25", **self.FRAMES)
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and not plan.titles[0].declared_progressive
        assert {"title.copy_refused", "title.copy_forceable"} <= film_warnings(plan, film)
        assert "title.video_off_standard" not in film_warnings(plan, film)

    def test_without_the_box_on_another_disc_it_is_told_of_the_disc_and_of_the_box(
        self, sample_project: Project
    ) -> None:
        """A new project has its disc at 23.976: the user must change it and tick the box."""
        film = film_of(sample_project, "1080i25", **self.FRAMES)
        disc_of(sample_project, FPS_23_976, HD_1080)
        plan = compile_project(sample_project)
        hint = "il faut un disque 1080i à 25 i/s, à régler dans la fenêtre de compilation"
        assert hint in warning(plan, "title.copy_refused")
        assert "title.copy_forceable" in film_warnings(plan, film)

    def test_a_file_analysed_before_the_header_was_read_is_to_analyse_again(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080i25", interlaced_coding=None, **self.FRAMES)
        said = warning(compile_project(sample_project), "title.video_reanalyze")
        assert "analysez de nouveau le fichier" in said
        assert "si les autres contrôles d'une copie l'admettent" in said
        assert film_warnings(compile_project(sample_project), film) >= {
            "title.copy_refused",
            "title.video_reanalyze",
        }
        film = film_of(sample_project, "1080i25", interlaced_coding=False, **self.FRAMES)
        assert "title.video_reanalyze" not in film_warnings(compile_project(sample_project), film)

    @pytest.mark.parametrize(
        ("disc_rate", "video_format"),
        [(FPS_23_976, HD_1080), (FPS_29_97, HD_1080), (FPS_50, HD_720)],
        ids=["23.976", "29.97", "720p50"],
    )
    def test_another_disc_stops_the_compilation_and_is_told_which_one_takes_it(
        self, sample_project: Project, disc_rate: FrameRate, video_format: VideoFormat
    ) -> None:
        self.forced(sample_project, "1080i25")
        disc_of(sample_project, disc_rate, video_format)
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        (issue,) = stopped.value.issues
        assert issue.code == "title.copy_forced_refused"
        hint = "il faut un disque 1080i à 25 i/s, à régler dans la fenêtre de compilation"
        assert hint in issue.message

    def test_a_dvd_takes_it_too(self, sample_project: Project) -> None:
        film = self.forced(sample_project, "1080i25")
        assert film.media is not None and film.media.video is not None
        film.media.video.bit_rate = 10_000_000
        sample_project.disc.disc_type = DiscType.DVD5
        film.media.video.interlaced_coding = False
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video and plan.titles[0].declared_progressive
        assert "title.video_off_standard" in film_warnings(plan, film)
        assert BdmvkitWriter().unsupported(plan) == []

    @pytest.mark.parametrize(
        "changes",
        [{"width": 1440, "display_aspect_ratio": "16:9"}, {"codec": "hevc"}],
        ids=["1440x1080", "hevc"],
    )
    def test_another_size_or_codec_is_still_refused(
        self, sample_project: Project, changes: dict[str, Any]
    ) -> None:
        self.forced(sample_project, "1080i25", **changes)
        with pytest.raises(PlanError):
            compile_project(sample_project)


class TestTheHintToAskForTheCopy:
    def test_it_is_given_on_a_1080_disc_for_any_video_that_the_disc_keeps(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)
        assert "title.video_reencoded" in film_warnings(compile_project(sample_project), film)
        film = analyze_film(sample_project, frame_rate=FPS_25, scan=INTERLACED, field_order=TFF)
        sample_project.disc.frame_rate = (
            FPS_23_976  # the copy is not possible: the hint is, as ever
        )
        assert "title.video_reencoded" in film_warnings(compile_project(sample_project), film)

    def test_it_is_given_on_a_720_disc_only_when_a_copy_could_be_asked(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "720p50", encoding=EncodingMode.AUTO)
        assert "title.video_reencoded" in film_warnings(compile_project(sample_project), film)
        # a video that a 1080 disc keeps, on a 720 disc that cannot copy it: no hint
        film = film_of(
            sample_project, "720p50", encoding=EncodingMode.AUTO, width=1920, height=1080
        )
        assert "title.video_reencoded" not in film_warnings(compile_project(sample_project), film)
        # ... nor for a 1280×720 video at another rate than the disc's
        film = film_of(sample_project, "720p50", encoding=EncodingMode.AUTO, frame_rate=FPS_23_976)
        assert "title.video_reencoded" not in film_warnings(compile_project(sample_project), film)

    def test_it_is_not_given_on_a_720_disc_when_the_title_asks_for_a_deinterlacing(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "720p50", encoding=EncodingMode.AUTO, mode=Deinterlace.ON)
        assert "title.video_reencoded" not in film_warnings(compile_project(sample_project), film)


class TestAForcedCopy:
    """A copy that the user forces (``Title.copy_unchecked``, issue #30): the plan keeps only what
    the disc declares (H.264, the size, the scan type and the rate of a row of the table), copies
    the video, and says what it goes without: a forced copy never goes unsaid, and never is the
    plan of a title that is encoded.
    """

    @staticmethod
    def forced(project: Project, key: str, **video: Any) -> Title:
        film = film_of(project, key, **video)
        film.copy_unchecked = True
        return film

    @staticmethod
    def video_of(film: Title) -> Any:
        assert film.media is not None and film.media.video is not None
        return film.media.video

    @pytest.mark.parametrize("key", FORMATS)
    def test_a_video_that_passes_is_copied_and_the_plan_says_it_is_forced(
        self, sample_project: Project, key: str
    ) -> None:
        film = self.forced(sample_project, key)
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.copy_video and title.copy_unchecked and title.copy_bps == 25_000_000
        text = warning(plan, "title.video_copied")
        assert text.startswith(
            f"« Film » : copie forcée de la vidéo, sans ré-encodage ({FORMATS[key][3]}) — "
            "expérimental, à vos risques : les contrôles du niveau, des images de référence, "
            "du HRD, des tranches et des images clés sont ignorés, une platine peut la refuser. "
            "Ses chapitres iront sur les images clés les plus proches ; deux chapitres sur la "
            "même image clé arrêteront la compilation."
        )
        assert "Contrôles de l'analyse ignorés" not in text  # the analysis found nothing
        assert "title.copy_refused" not in film_warnings(plan, film)
        assert film_warnings(plan, film).isdisjoint(ENCODING_NOTES)
        assert not plan.titles[1].copy_video and not plan.titles[1].copy_unchecked
        assert plan_from_json(plan_to_json(plan)) == plan  # the flag travels with the plan

    def test_the_plan_says_what_becomes_of_a_video_that_starts_on_an_i_picture(
        self, sample_project: Project
    ) -> None:
        """The analysis reads no picture: whether the video starts on an IDR picture is only known
        once the clip is made, and the plan says what a forced copy then does (issue #33).
        """
        self.forced(sample_project, "1080p23.976")
        forced = warning(compile_project(sample_project), "title.video_copied")
        assert (
            "arrêteront la compilation. Si la vidéo commence par une image I qui n'est pas une "
            "image IDR, cette image devient une image IDR sans ré-encodage (les images qui la "
            "précèdent à l'écran sont retirées) ; si c'est impossible, la compilation s'arrête."
        ) in forced
        film_of(sample_project, "1080p23.976").copy_unchecked = False
        checked = warning(compile_project(sample_project), "title.video_copied")
        assert "image IDR" not in checked  # a copy that is not forced is refused instead

    def test_the_title_that_is_not_forced_has_the_plan_that_it_had(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080p23.976")
        before = compile_project(sample_project)
        film.copy_unchecked = True
        forced = compile_project(sample_project)
        assert not before.titles[0].copy_unchecked and forced.titles[0].copy_unchecked
        assert dataclasses.replace(forced.titles[0], copy_unchecked=False) == before.titles[0]
        assert "forcée" not in warning(before, "title.video_copied")

    @pytest.mark.parametrize(
        ("changes", "said"),
        [
            ({"level": "5.1"}, "niveau 5.1 (4.1 au plus)"),
            ({"level": None}, "niveau inconnu (4.1 au plus)"),
            ({"profile": "High 10"}, "profil High 10 non admis"),
            ({"pixel_format": "yuv420p10le"}, "échantillonnage yuv420p10le"),
            ({"bit_rate": 90_000_000}, "débit 90.0 Mb/s (40 Mb/s au plus)"),
        ],
    )
    def test_what_the_analysis_finds_against_the_video_is_named_and_does_not_stop_it(
        self, sample_project: Project, changes: dict[str, Any], said: str
    ) -> None:
        film = self.forced(sample_project, "1080p23.976")
        for name, value in changes.items():
            setattr(self.video_of(film), name, value)
        assert copy_refusals(film, FPS_23_976, HD_1080) == []
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video and plan.titles[0].copy_unchecked
        text = warning(plan, "title.video_copied")
        assert "Contrôles de l'analyse ignorés : " in text and said in text
        assert text.endswith(".") and "title.copy_refused" not in film_warnings(plan, film)

    def test_the_same_video_whose_copy_is_not_forced_is_refused(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080p23.976")
        self.video_of(film).level = "5.1"
        assert copy_refusals(film, FPS_23_976, HD_1080) == ["niveau 5.1 (4.1 au plus)"]
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and not plan.titles[0].copy_unchecked
        assert "title.copy_refused" in film_warnings(plan, film)

    def test_that_refusal_says_where_to_force_the_copy_when_forcing_it_would_work(
        self, sample_project: Project
    ) -> None:
        """What the analysis finds against a copy is what the box lets be: it is the way out."""
        film = film_of(sample_project, "1080p23.976")
        self.video_of(film).level = "5.1"
        assert not copy_refusals(film, FPS_23_976, HD_1080, forced=True)
        plan = compile_project(sample_project)
        assert warning(plan, "title.copy_forceable") == (
            "« Film » : pour garder la copie malgré tout, cochez « Forcer la copie (à vos "
            "risques) » dans le panneau du titre."
        )

    @pytest.mark.parametrize(
        "changes",
        [
            {"codec": "hevc"},
            {"width": 1280, "height": 720},
            {"scan": INTERLACED, "field_order": TFF},
        ],
    )
    def test_it_says_nothing_of_the_box_when_what_stands_in_the_way_is_the_disc(
        self, sample_project: Project, changes: dict[str, Any]
    ) -> None:
        film = film_of(sample_project, "1080p23.976", **changes)
        assert copy_refusals(film, FPS_23_976, HD_1080) and copy_refusals(
            film, FPS_23_976, HD_1080, forced=True
        )
        plan = compile_project(sample_project)
        assert "title.copy_refused" in film_warnings(plan, film)
        assert "title.copy_forceable" not in film_warnings(plan, film)

    @pytest.mark.parametrize("mode", [Deinterlace.ON, Deinterlace.FIELDS])
    def test_it_says_nothing_of_the_box_when_a_filter_is_asked_for(
        self, sample_project: Project, mode: Deinterlace
    ) -> None:
        film = film_of(sample_project, "1080p23.976", mode=mode)
        self.video_of(film).level = "5.1"  # forcing would not help: no filter goes with a copy
        plan = compile_project(sample_project)
        assert "title.copy_refused" in film_warnings(plan, film)
        assert "title.copy_forceable" not in film_warnings(plan, film)

    def test_an_interlaced_video_says_that_its_fields_are_kept(
        self, sample_project: Project
    ) -> None:
        self.forced(sample_project, "1080i25")
        text = warning(compile_project(sample_project), "title.video_copied")
        assert "copie forcée de la vidéo, sans ré-encodage (1920×1080 entrelacé à 25 i/s)" in text
        assert text.endswith("Les trames de la source sont gardées.")

    @pytest.mark.parametrize(
        "changes",
        [
            {"codec": "hevc"},
            {"codec": "mpeg2video"},
            {"width": 1000, "height": 500},
            {"width": 1280, "height": 720},  # a 720 row on a 1080 disc
            {"frame_rate": FPS_25},  # not the disc's
            {"frame_rate": FPS_24},  # no row at 24 images a second
            {"scan": INTERLACED, "field_order": TFF},  # a 1080i row is at 25 or 29.97
        ],
    )
    def test_what_the_disc_does_not_declare_stops_the_plan_it_is_not_encoded_instead(
        self, sample_project: Project, changes: dict[str, Any]
    ) -> None:
        """The user asked for this copy and for no other thing: a video that the disc cannot take
        as it is (it would be encoded for hours) is told at once, with the way out.
        """
        film = self.forced(sample_project, "1080p23.976", **changes)
        reasons = copy_refusals(film, FPS_23_976, HD_1080)
        assert reasons
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        (issue,) = stopped.value.issues
        assert (issue.code, issue.severity, issue.title_id) == (
            "title.copy_forced_refused",
            Severity.ERROR,
            film.id,
        )
        assert issue.message == (
            f"« Film » : la copie forcée de la vidéo est impossible ({join_list(reasons)}). "
            "Décochez « Forcer la copie (à vos risques) » pour que la vidéo soit ré-encodée, "
            "ou corrigez ce qui l'en empêche."
        )
        assert issue.message in str(stopped.value)

    def test_the_simulation_of_the_disc_is_not_stopped_it_reads_no_video(
        self, sample_project: Project
    ) -> None:
        film = self.forced(sample_project, "1080p23.976", width=1280, height=720)
        plan = compile_project(sample_project, slots=True)
        assert not plan.titles[0].copy_video
        assert "title.copy_refused" in film_warnings(plan, film)
        assert "title.copy_forceable" not in film_warnings(plan, film)  # it is forced already

    def test_the_title_that_is_not_forced_is_encoded_and_the_plan_says_why(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080p23.976", width=1280, height=720)
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        assert "title.copy_refused" in film_warnings(plan, film)

    def test_every_forced_title_that_the_disc_cannot_take_is_told_not_the_first_only(
        self, sample_project: Project
    ) -> None:
        film = self.forced(sample_project, "1080p23.976", codec="hevc")
        other = sample_project.titles[1]
        other.media = film.media  # the same analysis: another title that the disc cannot take
        other.encoding, other.copy_unchecked = EncodingMode.REMUX, True
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        assert [issue.title_id for issue in stopped.value.issues] == [film.id, other.id]

    def test_a_title_that_is_not_analysed_stops_the_plan(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.encoding, film.copy_unchecked = EncodingMode.REMUX, True
        assert copy_refusals(film, FPS_23_976, HD_1080) == ["titre non analysé"]
        with pytest.raises(PlanError, match="titre non analysé"):
            compile_project(sample_project)

    def test_a_title_without_its_video_does_not_stop_a_plan_of_slots(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        film.encoding, film.copy_unchecked, film.source_path = EncodingMode.REMUX, True, None
        assert not compile_project(sample_project, slots=True).titles[0].copy_video

    @pytest.mark.parametrize("encoding", [EncodingMode.AUTO, EncodingMode.TRANSCODE])
    def test_a_title_that_is_encoded_is_encoded_whatever_its_flag_says(
        self, sample_project: Project, encoding: EncodingMode
    ) -> None:
        """The box belongs to the copy: the flag of a title that gave up the copy is a leftover."""
        film = film_of(sample_project, "1080p23.976", encoding=encoding)
        self.video_of(film).level = "5.1"
        before = compile_project(sample_project)
        film.copy_unchecked = True
        assert copy_refusals(film, FPS_23_976, HD_1080) == ["niveau 5.1 (4.1 au plus)"]
        after = compile_project(sample_project)
        assert after == before and not after.titles[0].copy_unchecked

    @pytest.mark.parametrize("mode", [Deinterlace.ON, Deinterlace.FIELDS])
    def test_a_filter_that_is_asked_for_stops_the_plan_of_a_forced_copy(
        self, sample_project: Project, mode: Deinterlace
    ) -> None:
        """A forced copy goes through no filter: it cannot be deinterlaced, nor woven."""
        film = self.forced(sample_project, "1080p23.976", mode=mode)
        reasons = copy_refusals(film, FPS_23_976, HD_1080)
        assert reasons
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        assert reasons[0] in stopped.value.issues[0].message


class TestAForcedCopyThatTheAnalysisMakesNoDifferenceTo:
    """What a forced copy is refused for is what the disc declares, and nothing that the analysis
    finds against the stream: the level, the bit rate, the profile are the user's risk, and a
    message that names them leaves out what the user has to change.
    """

    NAMED = "il faut un disque 720p à 50 i/s, à régler dans la fenêtre de compilation"
    RATE = "cadence de 50 i/s, celle du disque est de 23.976 i/s"

    @staticmethod
    def video_720p50_on_the_1080_disc(project: Project, **changes: Any) -> Title:
        film = film_of(project, "1080p23.976", width=1280, height=720, frame_rate=FPS_50)
        assert film.media is not None and film.media.video is not None
        for name, value in changes.items():
            setattr(film.media.video, name, value)
        return film

    @pytest.mark.parametrize(
        "changes",
        [{}, {"level": "4.2"}, {"level": "5.1"}, {"profile": "High 10"}, {"bit_rate": 45_000_000}],
        ids=["clean", "level 4.2", "level 5.1", "High 10", "45 Mb/s"],
    )
    def test_the_forced_refusal_is_the_disc_whatever_the_stream_says_of_itself(
        self, sample_project: Project, changes: dict[str, Any]
    ) -> None:
        film = self.video_720p50_on_the_1080_disc(sample_project, **changes)
        film.copy_unchecked = True
        reasons = copy_refusals(film, FPS_23_976, HD_1080)
        assert reasons == [
            "copie limitée pour l'instant au H.264 en " + FORMATS_1080,
            self.RATE,
            self.NAMED,
        ]
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        (issue,) = stopped.value.issues
        assert issue.message == (
            f"« Film » : la copie forcée de la vidéo est impossible ({join_list(reasons)}). "
            "Décochez « Forcer la copie (à vos risques) » pour que la vidéo soit ré-encodée, "
            "ou corrigez ce qui l'en empêche."
        )

    def test_the_same_video_not_forced_says_what_the_analysis_finds_and_the_disc_last(
        self, sample_project: Project
    ) -> None:
        film = self.video_720p50_on_the_1080_disc(sample_project, level="5.1")
        assert copy_refusals(film, FPS_23_976, HD_1080) == ["niveau 5.1 (4.1 au plus)", self.NAMED]
        plan = compile_project(sample_project)
        assert self.NAMED in warning(plan, "title.copy_refused")
        # forcing would not be enough (the disc is the other), so it is not offered
        assert "title.copy_forceable" not in film_warnings(plan, film)

    def test_the_simulation_of_a_disc_says_the_disc_too(self, sample_project: Project) -> None:
        film = self.video_720p50_on_the_1080_disc(sample_project)
        film.copy_unchecked = True
        plan = compile_project(sample_project, slots=True)
        assert self.NAMED in warning(plan, "title.copy_refused")
        assert not plan.titles[0].copy_video


class TestTheDiscThatTakesTheVideo:
    """A video that is the format of another disc than the project's says which: the new project's
    1080 disc at 23.976 does not take a 1280×720 video at 50 pictures a second (issue #30), a 720
    disc at 50 does.
    """

    @pytest.mark.parametrize(
        ("key", "disc", "rate", "named"),
        [
            ("1080p23.976", HD_1080, FPS_25, "1080p à 23.976 i/s"),
            ("1080p23.976", HD_720, FPS_23_976, "1080p à 23.976 i/s"),
            ("1080i25", HD_1080, FPS_29_97, "1080i à 25 i/s"),
            ("1080i29.97", HD_1080, FPS_25, "1080i à 29.97 i/s"),
            ("720p50", HD_1080, FPS_23_976, "720p à 50 i/s"),
            ("720p50", HD_720, FPS_59_94, "720p à 50 i/s"),
            ("720p59.94", HD_720, FPS_50, "720p à 59.94 i/s"),
            ("720p23.976", HD_1080, FPS_23_976, "720p à 23.976 i/s"),
        ],
    )
    def test_each_format_of_the_table_names_its_disc_when_the_disc_is_another(
        self, sample_project: Project, key: str, disc: VideoFormat, rate: FrameRate, named: str
    ) -> None:
        film = film_of(sample_project, key)
        film.encoding = EncodingMode.REMUX
        reasons = copy_refusals(film, rate, disc)
        assert reasons[-1] == f"il faut un disque {named}, à régler dans la fenêtre de compilation"

    @pytest.mark.parametrize("key", FORMATS)
    def test_the_disc_that_is_the_right_one_is_not_told_to_be_changed(
        self, sample_project: Project, key: str
    ) -> None:
        film = film_of(sample_project, key, mode=Deinterlace.ON)  # a thing that stops it, at least
        rate, disc, _, _ = FORMATS[key]
        assert copy_refusals(film, rate, disc) == ["désentrelacement demandé"]

    def test_the_right_format_at_another_rate_than_the_discs_is_told_the_rate(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "720p50")
        assert copy_refusals(film, FPS_59_94, HD_720) == [
            "cadence de 50 i/s, celle du disque est de 59.94 i/s",
            "il faut un disque 720p à 50 i/s, à régler dans la fenêtre de compilation",
        ]

    def test_a_disc_whose_rate_is_left_out_is_told_the_format_only_when_it_is_wrong(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "720p50", mode=Deinterlace.ON)
        assert copy_refusals(film, None, HD_720) == ["désentrelacement demandé"]
        assert copy_refusals(film, None, HD_1080)[-1].startswith("il faut un disque 720p à 50")

    @pytest.mark.parametrize(
        "changes",
        [
            {"codec": "hevc"},  # no disc takes it
            {"frame_rate": FPS_24},  # no row at 24 images a second
            {"width": 1920, "height": 800},  # no row of this size
            {"codec": "hevc", "width": 1280, "height": 720, "frame_rate": FPS_50},  # a 720p disc's
        ],
        ids=["hevc", "24 fps", "1920x800", "hevc 720p50"],
    )
    def test_a_video_that_no_disc_takes_has_no_disc_to_name(
        self, sample_project: Project, changes: dict[str, Any]
    ) -> None:
        film = film_of(sample_project, "1080p23.976", **changes)
        reasons = copy_refusals(film, FPS_23_976, HD_1080)
        assert reasons and not any("il faut un disque" in reason for reason in reasons)

    def test_a_title_that_is_not_analysed_has_no_disc_to_name(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        film.encoding = EncodingMode.REMUX
        assert copy_refusals(film, FPS_23_976, HD_1080) == ["titre non analysé"]

    def test_a_file_without_a_video_track_is_not_said_to_be_unanalysed(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)
        assert film.media is not None
        film.media.video = None
        film.encoding = EncodingMode.REMUX
        assert copy_refusals(film, FPS_23_976, HD_1080) == ["aucune piste vidéo"]
        film.copy_unchecked = True
        with pytest.raises(PlanError, match=r"impossible \(aucune piste vidéo\)"):
            compile_project(sample_project)


class TestTheShapeOfTheForcedPicture:
    def test_a_forced_copy_names_the_shape_that_it_goes_without(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080p23.976", display_aspect_ratio="4:3")
        assert copy_refusals(film, FPS_23_976, HD_1080) == ["image au format 4:3 (16:9 attendu)"]
        film.copy_unchecked = True
        assert copy_refusals(film, FPS_23_976, HD_1080) == []
        text = warning(compile_project(sample_project), "title.video_copied")
        assert text.endswith("Contrôles de l'analyse ignorés : image au format 4:3 (16:9 attendu).")

    def test_a_forced_copy_names_the_shape_with_the_checks_of_the_analysis(
        self, sample_project: Project
    ) -> None:
        film = film_of(sample_project, "1080p23.976", display_aspect_ratio="4:3")
        assert film.media is not None and film.media.video is not None
        film.media.video.level = "5.1"
        film.copy_unchecked = True
        text = warning(compile_project(sample_project), "title.video_copied")
        assert text.endswith(
            "Contrôles de l'analyse ignorés : niveau 5.1 (4.1 au plus) ; image au format 4:3 "
            "(16:9 attendu)."
        )

    def test_the_shape_is_named_on_the_disc_of_the_video_too(self, sample_project: Project) -> None:
        """A 720 disc has its own rows: the shape is held to the row of the disc of the project."""
        film = film_of(sample_project, "720p50", display_aspect_ratio="4:3")
        film.copy_unchecked = True
        assert copy_refusals(film, FPS_50, HD_720) == []
        text = warning(compile_project(sample_project), "title.video_copied")
        assert text.endswith("Contrôles de l'analyse ignorés : image au format 4:3 (16:9 attendu).")


class TestOnADvd:
    """A DVD (AVCHD) takes a video above 16 Mbit/s only encoded: the box that forces the copy is
    not suggested for it, and a forced copy says what it goes without."""

    def dvd_film(self, project: Project, bit_rate: int = 38_000_000) -> Title:
        film = film_of(project, "1080p23.976")
        assert film.media is not None and film.media.video is not None
        film.media.video.bit_rate = bit_rate
        project.disc.disc_type = DiscType.DVD5
        return film

    def test_a_video_above_the_rate_of_a_dvd_is_refused_and_the_box_not_suggested(
        self, sample_project: Project
    ) -> None:
        film = self.dvd_film(sample_project)
        plan = compile_project(sample_project)
        assert "16 Mb/s au plus sur un disque AVCHD" in warning(plan, "title.copy_refused")
        assert "title.copy_forceable" not in film_warnings(plan, film)

    @pytest.mark.parametrize("rate", [FPS_50, FPS_59_94], ids=["50", "59.94"])
    def test_a_forced_copy_beyond_the_standard_names_the_blu_ray_that_takes_it(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film = film_of(sample_project, "1080p23.976", frame_rate=rate)
        film.copy_unchecked = True
        sample_project.disc.disc_type = DiscType.DVD5
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        assert "il faut un disque Blu-ray 1080p" in str(stopped.value)
        sample_project.disc.disc_type = DiscType.BD25  # which takes it
        assert compile_project(sample_project).titles[0].copy_video

    @pytest.mark.parametrize(
        ("size", "copied"),
        [(21_000_000_000, False), (17_000_000_000, True)],
        ids=["18.9 Mbit/s", "14.4 Mbit/s"],
    )
    def test_an_unknown_rate_is_estimated_from_the_size_of_the_file(
        self, sample_project: Project, size: int, copied: bool
    ) -> None:
        # beside the AC-3 (448 kbit/s), a TrueHD of unknown rate: not counted as video on a DVD
        film = self.dvd_film(sample_project, bit_rate=0)
        assert film.media is not None
        film.media.size_bytes, film.media.duration_ms = size, 7_200_000
        estimate = round(size * 8 / 7200) - 448_000
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video is copied
        if copied:  # what the fitted video of the disc is budgeted beside
            assert plan.titles[0].copy_bps == estimate - 4_000_000
            sample_project.disc.disc_type = DiscType.BD25  # as before
            assert compile_project(sample_project).titles[0].copy_bps == estimate
        else:
            text = warning(plan, "title.copy_refused")
            assert "débit estimé à" in text and "16 Mb/s au plus sur un disque AVCHD" in text
            assert "title.copy_forceable" not in film_warnings(plan, film)
            sample_project.disc.disc_type = DiscType.BD25  # which holds it, as before
            assert compile_project(sample_project).titles[0].copy_video

    def test_the_box_is_suggested_for_what_a_dvd_takes_forced(
        self, sample_project: Project
    ) -> None:
        film = self.dvd_film(sample_project, bit_rate=12_000_000)
        assert film.media is not None and film.media.video is not None
        film.media.video.level = "5.1"
        assert "title.copy_forceable" in film_warnings(compile_project(sample_project), film)

    def test_a_forced_copy_above_the_rate_of_a_dvd_says_so(self, sample_project: Project) -> None:
        film = self.dvd_film(sample_project)
        film.copy_unchecked = True
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video and plan.titles[0].copy_unchecked
        assert warning(plan, "title.video_copied").endswith(
            "Contrôles de l'analyse ignorés : débit 38.0 Mb/s (16 Mb/s au plus sur un disque "
            "AVCHD)."
        )

    def test_a_video_above_the_rate_of_a_dvd_is_not_said_to_be_copiable(
        self, sample_project: Project
    ) -> None:
        film = self.dvd_film(sample_project)
        film.encoding = EncodingMode.AUTO
        plan = compile_project(sample_project)
        assert "title.video_reencoded" not in film_warnings(plan, film)
        sample_project.disc.disc_type = DiscType.BD25  # on a Blu-ray, it could be copied
        assert "title.video_reencoded" in film_warnings(compile_project(sample_project), film)


class TestWithoutTheBox:
    """The application that has no box to force a copy (the Android one) is not sent to it."""

    def video_refused_for_its_level(self, project: Project) -> Title:
        film = film_of(project, "1080p23.976")
        assert film.media is not None and film.media.video is not None
        film.media.video.level = "5.1"
        return film

    def test_the_hint_is_given_where_the_box_is_and_left_out_where_it_is_not(
        self, sample_project: Project
    ) -> None:
        film = self.video_refused_for_its_level(sample_project)
        assert "title.copy_forceable" in film_warnings(compile_project(sample_project), film)
        with without_forced_copy_box():
            plan = compile_project(sample_project)
        assert "title.copy_refused" in film_warnings(plan, film)
        assert "title.copy_forceable" not in film_warnings(plan, film)
        assert "title.copy_forceable" in film_warnings(compile_project(sample_project), film)

    def test_the_hint_is_a_text_where_the_box_is_and_none_where_it_is_not(self) -> None:
        text = forced_copy_hint("Film")
        assert text is not None and "« Forcer la copie (à vos risques) »" in text
        with without_forced_copy_box():
            assert forced_copy_hint("Film") is None
        assert forced_copy_hint("Film") == text

    def test_the_box_is_back_when_what_runs_without_it_fails(self) -> None:
        with pytest.raises(RuntimeError), without_forced_copy_box():
            raise RuntimeError("stop")
        assert forced_copy_hint("Film") is not None

    def test_what_else_the_plan_says_does_not_change(self, sample_project: Project) -> None:
        film = self.video_refused_for_its_level(sample_project)
        film.copy_unchecked = True
        film.encoding = EncodingMode.AUTO
        before = compile_project(sample_project)
        with without_forced_copy_box():
            assert compile_project(sample_project) == before
