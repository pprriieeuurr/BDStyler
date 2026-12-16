"""The plan of a 720 disc (EXPERIMENTAL): it carries the video format, says that it is untried, and
refuses what the format cannot do (native 1080i, a PGS made for another picture size, the copy of a
video that is not 1280×720 progressive at the rate of the disc) with the reason said; the plan of a
1080 disc is the one that it has always been.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bdstyler.bdmv.disc_format import VIDEO_FORMAT_EXPERIMENTAL
from bdstyler.bdmv.plan import (
    DiscPlan,
    SubtitleSource,
    compile_project,
    copy_refusals,
    plan_from_json,
    plan_to_json,
    subtitle_source_for,
)
from bdstyler.bdmv.rate_conversion import frame_pick
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    MenuResolution,
    Project,
    ScanType,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoFormat,
)

from .film_support import analyze_film, film_warnings, to_720

FPS_100 = FrameRate(100)
COPY_REASON_720 = (
    "copie limitée pour l'instant au H.264 en 1280×720 progressif à 23.976, 50 ou 59.94 i/s"
)


def notes(plan: DiscPlan, code: str) -> list[str]:
    return [warning.message for warning in plan.warnings if warning.code == code]


def codes(plan: DiscPlan) -> set[str]:
    return {warning.code for warning in plan.warnings}


def film_720(
    project: Project,
    source: FrameRate | None = FPS_23_976,
    disc: FrameRate | None = None,
    **video: object,
) -> Title:
    """The film of ``project`` as a video at ``source`` (a 1920x1080 one unless ``video`` says
    another), the project a 720 disc at ``disc`` (the one that the change picks if ``None``).
    """
    to_720(project, disc)
    return analyze_film(project, frame_rate=source, **video)  # type: ignore[arg-type]


class TestTheFormatInThePlan:
    def test_a_1080_project_has_a_1080_plan_and_no_note_about_the_format(
        self, sample_project: Project
    ) -> None:
        plan = compile_project(sample_project)
        assert plan.video_format is VideoFormat.HD_1080
        assert plan.frame_size == (1920, 1080)
        assert VIDEO_FORMAT_EXPERIMENTAL not in codes(plan)

    def test_a_720_project_has_a_720_plan(self, sample_project: Project) -> None:
        to_720(sample_project)
        plan = compile_project(sample_project)
        assert plan.video_format is VideoFormat.HD_720
        assert plan.frame_size == (1280, 720)
        assert plan.frame_rate == FPS_23_976

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94], ids=str)
    def test_the_plan_follows_the_rate_of_the_disc(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        to_720(sample_project, rate)
        assert compile_project(sample_project).frame_rate == rate

    def test_every_720_plan_says_it_is_experimental_and_untried(
        self, sample_project: Project
    ) -> None:
        to_720(sample_project)
        plan = compile_project(sample_project)
        (text,) = notes(plan, VIDEO_FORMAT_EXPERIMENTAL)
        assert VIDEO_FORMAT_EXPERIMENTAL == "disc.video_format_experimental"
        assert "720p" in text and "expérimental" in text
        assert "essayé en partie sur une seule platine, à 50 i/s" in text and "1280×720" in text
        warning = next(w for w in plan.warnings if w.code == VIDEO_FORMAT_EXPERIMENTAL)
        assert warning.severity.value == "warning"
        assert warning.title_id is None and warning.element_id is None

    def test_the_note_says_that_an_interlaced_source_does_not_become_50p(
        self, sample_project: Project
    ) -> None:
        to_720(sample_project, FPS_50)
        (text,) = notes(compile_project(sample_project), VIDEO_FORMAT_EXPERIMENTAL)
        assert "image par image" in text and "ne devient pas du 50p" in text

    def test_the_menus_of_a_720_project_are_at_the_size_of_the_disc(
        self, sample_project: Project
    ) -> None:
        to_720(sample_project)
        assert {menu.resolution for menu in sample_project.menus} == {MenuResolution.HD_720}
        plan = compile_project(sample_project)
        assert plan.menus and not codes(plan) & {"menu.resolution_mismatch"}

    def test_the_plan_travels_as_json_with_its_format(self, sample_project: Project) -> None:
        to_720(sample_project, FPS_50)
        analyze_film(sample_project, frame_rate=FPS_50)
        plan = compile_project(sample_project)
        text = plan_to_json(plan)
        assert json.loads(text)["video_format"] == "720"
        back = plan_from_json(text)
        assert back == plan and back.video_format is VideoFormat.HD_720
        assert back.frame_size == (1280, 720)

    def test_a_plan_that_predates_the_format_is_a_1080_plan(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        raw = json.loads(plan_to_json(plan))
        assert raw.pop("video_format") == "1080"
        back = plan_from_json(json.dumps(raw))
        assert back == plan and back.video_format is VideoFormat.HD_1080
        assert back.frame_size == (1920, 1080)

    def test_the_format_changes_nothing_else_of_a_1080_plan(self, sample_project: Project) -> None:
        # the same project as it was before there was a format: nothing is added to the plan
        analyze_film(sample_project, frame_rate=FPS_25, scan=ScanType.INTERLACED)
        sample_project.disc.frame_rate = FPS_25
        plan = compile_project(sample_project)
        assert VIDEO_FORMAT_EXPERIMENTAL not in codes(plan)
        assert plan.video_format is VideoFormat.HD_1080
        # 1080 at 25: the disc is declared 1080i, as it has been
        assert "disc.frame_rate_interlaced" in codes(plan)


class TestTheRateOfAPictureOnA720Disc:
    """Every rate that the disc does not have is converted by the rules that were made for the
    disc rates of 1080: what 720 adds is the repeat of a 25 or a 29.97 at twice its rate.
    """

    @pytest.mark.parametrize(
        ("source", "disc"), [(FPS_25, FPS_50), (FPS_29_97, FPS_59_94)], ids=["25-50", "29.97-59.94"]
    )
    @pytest.mark.parametrize("scan", list(ScanType), ids=lambda scan: scan.value)
    def test_a_video_at_half_the_rate_has_each_picture_shown_twice(
        self, sample_project: Project, source: FrameRate, disc: FrameRate, scan: ScanType
    ) -> None:
        film = film_720(sample_project, source, disc, scan=scan, field_order=None)
        (text,) = notes(compile_project(sample_project), "title.frame_rate_resampled")
        assert text == (
            f"« Film » : {source.label} i/s convertis en {disc.label} i/s pour le disque : "
            "chaque image de la source est affichée 2 fois."
        )
        assert "title.frame_rate_resampled" in film_warnings(compile_project(sample_project), film)

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94], ids=str)
    def test_a_video_at_the_rate_of_the_disc_is_not_converted(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film_720(sample_project, rate, rate)
        assert not notes(compile_project(sample_project), "title.frame_rate_resampled")

    def test_a_video_at_twice_the_rate_of_the_disc_loses_every_other_picture(
        self, sample_project: Project
    ) -> None:
        film_720(sample_project, FPS_100, FPS_50)
        (text,) = notes(compile_project(sample_project), "title.frame_rate_resampled")
        assert "100.000 i/s convertis en 50 i/s" in text
        assert "une image sur deux supprimée" in text

    def test_a_video_of_another_cadence_is_converted_with_its_own_note(
        self, sample_project: Project
    ) -> None:
        film_720(sample_project, FPS_23_976, FPS_50)
        (text,) = notes(compile_project(sample_project), "title.frame_rate_resampled")
        assert "23.976 i/s convertis en 50 i/s" in text
        assert "chaque image de la source est affichée 2 fois" not in text

    def test_an_interlaced_source_is_deinterlaced_and_keeps_its_own_cadence(
        self, sample_project: Project
    ) -> None:
        film = film_720(
            sample_project, FPS_25, FPS_50, scan=ScanType.INTERLACED, field_order=FieldOrder.TFF
        )
        plan = compile_project(sample_project)
        found = film_warnings(plan, film)
        assert {"title.deinterlaced", "title.frame_rate_resampled"} <= found
        assert plan.titles[0].deinterlace and plan.titles[0].field_coding is None
        # the pictures are the ones of the source (25 of them a second), each shown twice
        (text,) = notes(plan, "title.frame_rate_resampled")
        assert "25 i/s convertis en 50 i/s" in text and "affichée 2 fois" in text


class TestNoFieldsOnA720Disc:
    @pytest.mark.parametrize("scan", list(ScanType), ids=lambda scan: scan.value)
    @pytest.mark.parametrize(
        ("source", "disc"),
        [
            (FPS_25, FPS_50),
            (FPS_50, FPS_50),
            (FPS_29_97, FPS_59_94),
            (FPS_23_976, FPS_23_976),
            # a project file can say a rate that the application never offers for 720: the fields
            # of 1080i25 and 1080i29.97 are still refused
            (FPS_25, FPS_25),
            (FPS_29_97, FPS_29_97),
            (FPS_50, FPS_25),
            (FPS_59_94, FPS_29_97),
        ],
        ids=[
            "25-50",
            "50-50",
            "29.97-59.94",
            "23.976-23.976",
            "25-25",
            "29.97-29.97",
            "50-25",
            "59.94-29.97",
        ],
    )
    def test_the_choice_of_fields_is_refused_with_the_reason(
        self, sample_project: Project, source: FrameRate, disc: FrameRate, scan: ScanType
    ) -> None:
        film = film_720(sample_project, source, disc, scan=scan, field_order=FieldOrder.TFF)
        film.deinterlace = Deinterlace.FIELDS
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.field_coding is None and not title.copy_video
        (text,) = notes(plan, "title.fields_unavailable")
        assert (
            "disque 720p : le 1080i natif n'existe qu'à 25 ou 29.97 i/s sur un disque 1080" in text
        )
        assert "traitée comme en mode automatique" in text
        found = codes(plan)
        assert "title.fields_native" not in found and "disc.frame_rate_interlaced" not in found
        # no sentence of the plan offers the fields that this disc cannot have, or says it builds
        resampled = notes(plan, "title.frame_rate_resampled")
        assert bool(resampled) is (source != disc)
        for text in resampled:
            assert "1080i" not in text and "trames" not in text
        assert not title.fields_built and "disc.frame_rate_interlaced" not in codes(plan)
        # the pictures are picked as for any video, not as for fields made of them
        assert title.frame_pick == frame_pick(film.media.video, disc)  # type: ignore[union-attr]

    def test_the_refused_choice_is_treated_as_the_automatic_mode(
        self, sample_project: Project
    ) -> None:
        film = film_720(
            sample_project, FPS_25, FPS_50, scan=ScanType.INTERLACED, field_order=FieldOrder.TFF
        )
        film.deinterlace = Deinterlace.FIELDS
        with_fields = compile_project(sample_project).titles[0]
        film.deinterlace = Deinterlace.AUTO
        automatic = compile_project(sample_project).titles[0]
        assert with_fields == automatic and with_fields.deinterlace

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94], ids=str)
    def test_a_progressive_source_has_no_fields_built_either(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film = film_720(sample_project, rate, rate)
        film.deinterlace = Deinterlace.FIELDS
        plan = compile_project(sample_project)
        assert plan.titles[0].field_coding is None
        assert "title.fields_unavailable" in codes(plan)
        assert "title.fields_native" not in codes(plan)

    def test_the_same_choice_on_a_1080_disc_is_kept(self, sample_project: Project) -> None:
        sample_project.disc.frame_rate = FPS_25
        film = analyze_film(
            sample_project, frame_rate=FPS_25, scan=ScanType.INTERLACED, field_order=FieldOrder.TFF
        )
        film.deinterlace = Deinterlace.FIELDS
        plan = compile_project(sample_project)
        assert plan.titles[0].field_coding is FieldOrder.TFF
        assert "title.fields_unavailable" not in codes(plan)

    def test_the_automatic_mode_still_deinterlaces_on_720(self, sample_project: Project) -> None:
        film_720(
            sample_project,
            FPS_59_94,
            FPS_59_94,
            scan=ScanType.INTERLACED,
            field_order=FieldOrder.TFF,
        )
        plan = compile_project(sample_project)
        assert plan.titles[0].deinterlace and "title.deinterlaced" in codes(plan)
        assert "title.fields_unavailable" not in codes(plan)

    def test_deinterlacing_that_is_off_leaves_the_video_alone_on_720(
        self, sample_project: Project
    ) -> None:
        film = film_720(
            sample_project, FPS_50, FPS_50, scan=ScanType.INTERLACED, field_order=FieldOrder.TFF
        )
        film.deinterlace = Deinterlace.OFF
        plan = compile_project(sample_project)
        assert not plan.titles[0].deinterlace
        assert "title.interlaced_source" in codes(plan)


class TestTheCopyOnA720Disc:
    def test_a_copy_that_a_1080_disc_accepts_is_refused_on_720_with_the_formats_of_720(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)  # compliant 1080p at 23.976
        film.encoding = EncodingMode.REMUX
        assert compile_project(sample_project).titles[0].copy_video  # 1080: copied
        to_720(sample_project)
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        (text,) = notes(plan, "title.copy_refused")
        assert COPY_REASON_720 in text and "elle sera ré-encodée" in text
        assert "title.video_copied" not in codes(plan)

    @pytest.mark.parametrize(
        ("rate", "said"), [(FPS_23_976, "23.976"), (FPS_50, "50"), (FPS_59_94, "59.94")]
    )
    def test_a_video_made_for_the_720_disc_is_copied(
        self, sample_project: Project, rate: FrameRate, said: str
    ) -> None:
        film = film_720(sample_project, rate, rate, width=1280, height=720)
        film.encoding = EncodingMode.REMUX
        assert copy_refusals(film, rate, VideoFormat.HD_720) == []
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video and plan.titles[0].frame_pick == 1
        assert "title.copy_refused" not in codes(plan)
        (text,) = notes(plan, "title.video_copied")
        assert f"(1280×720 progressif à {said} i/s) — expérimental" in text

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94], ids=str)
    def test_a_video_of_the_720_disc_is_not_copied_in_the_automatic_mode(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film = film_720(sample_project, rate, rate, width=1280, height=720)
        plan = compile_project(sample_project)
        assert film.encoding is EncodingMode.AUTO and not plan.titles[0].copy_video
        assert "title.video_copied" not in codes(plan)

    def test_a_720_video_at_another_rate_than_the_disc_is_encoded_with_the_rate_said(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_50, FPS_59_94, width=1280, height=720)
        film.encoding = EncodingMode.REMUX
        assert copy_refusals(film, FPS_59_94, VideoFormat.HD_720) == [
            "cadence de 50 i/s, celle du disque est de 59.94 i/s",
            "il faut un disque 720p à 50 i/s, à régler dans la fenêtre de compilation",
        ]
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video
        assert "cadence de 50 i/s" in notes(plan, "title.copy_refused")[0]
        assert "il faut un disque 720p à 50 i/s" in notes(plan, "title.copy_refused")[0]

    def test_the_formats_are_the_first_reason_and_the_others_of_the_title_follow(
        self, sample_project: Project
    ) -> None:
        film = film_720(
            sample_project, FPS_25, FPS_50, scan=ScanType.INTERLACED, field_order=FieldOrder.TFF
        )
        film.deinterlace = Deinterlace.ON
        rate_reason = "cadence de 25 i/s, celle du disque est de 50 i/s"
        # the video is the one of a 1080i disc at 25: the last thing said is the disc to choose
        other_disc = "il faut un disque 1080i à 25 i/s, à régler dans la fenêtre de compilation"
        reasons = copy_refusals(film, FPS_50, VideoFormat.HD_720)
        assert reasons == [COPY_REASON_720, rate_reason, "désentrelacement demandé", other_disc]
        # the fields of an interlaced source are not an objection to a copy: the 720 disc
        # cannot keep them, and what replaces the copy deinterlaces
        film.deinterlace = Deinterlace.FIELDS
        assert copy_refusals(film, FPS_50, VideoFormat.HD_720) == [
            COPY_REASON_720,
            rate_reason,
            other_disc,
        ]

    def test_the_fields_asked_for_of_a_progressive_video_still_refuse_the_copy_on_720(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_50, FPS_50, width=1280, height=720)
        film.deinterlace = Deinterlace.FIELDS
        assert copy_refusals(film, FPS_50, VideoFormat.HD_720) == ["1080i natif demandé"]

    def test_each_disc_names_its_own_formats(self, sample_project: Project) -> None:
        # a 1280x720 video is a copy for a 720 disc and no copy for a 1080 disc
        film = film_720(sample_project, FPS_50, FPS_50, width=1280, height=720)
        assert copy_refusals(film, FPS_50, VideoFormat.HD_720) == []
        reason, other_disc = copy_refusals(film, FPS_50, VideoFormat.HD_1080)
        assert reason.startswith("copie limitée pour l'instant au H.264 en 1920×1080 ")
        assert COPY_REASON_720 not in reason
        # and the 1080 disc says which disc takes it
        assert other_disc == (
            "il faut un disque 720p à 50 i/s, à régler dans la fenêtre de compilation"
        )

    def test_a_title_that_is_not_analyzed_says_so_whatever_the_format(
        self, sample_project: Project
    ) -> None:
        bonus = sample_project.titles[1]
        assert copy_refusals(bonus, FPS_50, VideoFormat.HD_720) == ["titre non analysé"]
        assert copy_refusals(bonus, FPS_25) == ["titre non analysé"]

    def test_a_1080_disc_refuses_nothing_that_it_did_not(self, sample_project: Project) -> None:
        film = analyze_film(sample_project)
        assert copy_refusals(film, FPS_23_976) == []
        assert copy_refusals(film, FPS_23_976, VideoFormat.HD_1080) == []

    def test_the_hint_to_ask_for_a_copy_is_given_on_720_only_when_a_copy_could_be_asked(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)  # a compliant 1080 video, the mode is the automatic one
        assert "title.video_reencoded" in film_warnings(compile_project(sample_project), film)
        to_720(sample_project)
        # on 720 this video would be encoded in any case: nothing to ask for
        assert "title.video_reencoded" not in film_warnings(compile_project(sample_project), film)
        film = analyze_film(sample_project, width=1280, height=720)
        assert "title.video_reencoded" in film_warnings(compile_project(sample_project), film)


def pgs(index: int = 3) -> SubtitleStreamInfo:
    return SubtitleStreamInfo(index=index, codec="hdmv_pgs_subtitle", language="fre")


def with_subtitles(project: Project, *streams: SubtitleStreamInfo, size: tuple[int, int]) -> Title:
    """The film at ``size`` with ``streams``, every one of them checked."""
    width, height = size
    film = analyze_film(project, width=width, height=height, subtitles=list(streams))
    film.subtitle_tracks = [SubtitleTrack(stream_index=stream.index) for stream in streams]
    return film


class TestSubtitlesOnA720Disc:
    def test_a_pgs_made_for_1280x720_is_copied_on_a_720_disc(self, sample_project: Project) -> None:
        to_720(sample_project)
        with_subtitles(sample_project, pgs(), size=(1280, 720))
        plan = compile_project(sample_project)
        (track,) = plan.titles[0].subtitles
        assert track.source is SubtitleSource.PGS and not track.rendered
        assert "title.subtitle_pgs_resized" not in codes(plan)

    def test_a_pgs_made_for_1920x1080_is_refused_on_a_720_disc_and_both_sizes_are_said(
        self, sample_project: Project
    ) -> None:
        to_720(sample_project)
        with_subtitles(sample_project, pgs(), size=(1920, 1080))
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        (text,) = notes(plan, "title.subtitle_pgs_resized")
        assert "sous-titres PGS #3 faits pour une image de 1920×1080" in text
        assert "le disque est en 1280×720" in text and "non gravés" in text

    def test_a_pgs_of_a_third_size_names_the_size_of_the_disc_too(
        self, sample_project: Project
    ) -> None:
        to_720(sample_project)
        with_subtitles(sample_project, pgs(), size=(1440, 1080))
        (text,) = notes(compile_project(sample_project), "title.subtitle_pgs_resized")
        assert "1440×1080" in text and "le disque est en 1280×720" in text

    def test_a_1280x720_pgs_is_still_refused_on_a_1080_disc_with_the_old_sentence(
        self, sample_project: Project
    ) -> None:
        with_subtitles(sample_project, pgs(), size=(1280, 720))
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        (text,) = notes(plan, "title.subtitle_pgs_resized")
        assert text == (
            "« Film » : sous-titres PGS #3 faits pour une image de 1280×720 : non gravés (leur "
            "mise à l'échelle n'existe pas encore)."
        )

    def test_a_1080_pgs_is_copied_on_a_1080_disc(self, sample_project: Project) -> None:
        with_subtitles(sample_project, pgs(), size=(1920, 1080))
        (track,) = compile_project(sample_project).titles[0].subtitles
        assert track.source is SubtitleSource.PGS

    @pytest.mark.parametrize("codec", ["subrip", "ass"])
    def test_a_text_stream_is_rendered_on_a_720_disc(
        self, sample_project: Project, codec: str
    ) -> None:
        to_720(sample_project)
        with_subtitles(sample_project, SubtitleStreamInfo(index=3, codec=codec), size=(1920, 1080))
        (track,) = compile_project(sample_project).titles[0].subtitles
        assert track.source is SubtitleSource.TEXT and track.rendered

    def test_an_srt_file_is_rendered_on_a_720_disc(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        srt = tmp_path / "film.fr.srt"
        srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
        to_720(sample_project)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        (track,) = compile_project(sample_project).titles[0].subtitles
        assert track.source is SubtitleSource.FILE and track.rendered

    @pytest.mark.parametrize("video_format", list(VideoFormat), ids=lambda each: each.value)
    @pytest.mark.parametrize("size", [(1920, 1080), (1280, 720)], ids=["1080", "720"])
    def test_the_rule_of_the_panel_follows_the_plan(
        self, sample_project: Project, video_format: VideoFormat, size: tuple[int, int]
    ) -> None:
        if video_format is VideoFormat.HD_720:
            to_720(sample_project)
        film = with_subtitles(
            sample_project,
            pgs(),
            SubtitleStreamInfo(index=4, codec="subrip"),
            SubtitleStreamInfo(index=5, codec="dvd_subtitle"),
            size=size,
        )
        expected = [
            subtitle_source_for(track, film.media, video_format.size)
            for track in film.subtitle_tracks
        ]
        planned = compile_project(sample_project).titles[0].subtitles
        assert [track.source for track in planned] == [s for s in expected if s]
        # the stream made for the picture of the disc is the one that is copied, and only that one
        copied = [track.source is SubtitleSource.PGS for track in planned]
        assert any(copied) is (size == video_format.size)

    @pytest.mark.parametrize(
        ("frame", "size", "source"),
        [
            ((1280, 720), (1280, 720), SubtitleSource.PGS),
            ((1280, 720), (1920, 1080), None),
            ((1920, 1080), (1280, 720), None),
            ((1920, 1080), (1920, 1080), SubtitleSource.PGS),
        ],
    )
    def test_a_pgs_is_copied_when_it_is_made_for_the_picture_of_the_disc(
        self,
        sample_project: Project,
        frame: tuple[int, int],
        size: tuple[int, int],
        source: SubtitleSource | None,
    ) -> None:
        film = with_subtitles(sample_project, pgs(), size=size)
        assert subtitle_source_for(film.subtitle_tracks[0], film.media, frame) is source

    def test_without_a_frame_a_pgs_is_judged_against_1080_as_it_always_was(
        self, sample_project: Project
    ) -> None:
        film = with_subtitles(sample_project, pgs(), size=(1920, 1080))
        assert subtitle_source_for(film.subtitle_tracks[0], film.media) is SubtitleSource.PGS
        film = with_subtitles(sample_project, pgs(), size=(1280, 720))
        assert subtitle_source_for(film.subtitle_tracks[0], film.media) is None
