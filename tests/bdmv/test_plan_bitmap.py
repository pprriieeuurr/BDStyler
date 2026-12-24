"""What the plan makes of the picture subtitles of a DVD or a DVB recording (release 1.5.0,
EXPERIMENTAL): a track that is converted to PGS when the disc is compiled
(``SubtitleSource.BITMAP``), which has a stream of its own to produce but no text to render, no
look of its own, and a sentence that says that it was never tried on a player.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.bdmv.plan import (
    DiscPlan,
    Severity,
    SubtitlePlan,
    SubtitleSource,
    compile_project,
    plan_from_json,
    plan_to_json,
    subtitle_source_for,
)
from bdstyler.bdmv.subtitle_bitmap import SUBTITLE_CONVERTED, converted_note
from bdstyler.models import (
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
)

from .film_support import analyze_film, to_720

CONVERTED = "title.subtitle_converted_experimental"
IGNORED = "title.subtitle_look_ignored"
BOX = "disc.subtitle_box_experimental"
YELLOW_LARGE = {"color": SubtitleColor.YELLOW, "size": SubtitleSize.LARGE}


def dvd(index: int = 3, language: str = "fre") -> SubtitleStreamInfo:
    return SubtitleStreamInfo(index=index, codec="dvd_subtitle", language=language)


def dvb(index: int = 4, language: str = "eng") -> SubtitleStreamInfo:
    return SubtitleStreamInfo(index=index, codec="dvb_subtitle", language=language)


def film_with(
    project: Project, *streams: SubtitleStreamInfo, size: tuple[int, int] = (1920, 1080)
) -> Title:
    """The film at ``size`` with ``streams``, every one of them checked."""
    film = analyze_film(project, width=size[0], height=size[1], subtitles=list(streams))
    film.subtitle_tracks = [
        SubtitleTrack(stream_index=stream.index, language=stream.language) for stream in streams
    ]
    return film


def warnings_of(plan: DiscPlan, code: str) -> list[str]:
    return [issue.message for issue in plan.warnings if issue.code == code]


def subtitles_of(plan: DiscPlan, title: int = 0) -> tuple[SubtitlePlan, ...]:
    return plan.titles[title].subtitles


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


class TestTheSource:
    @pytest.mark.parametrize("codec", ["dvd_subtitle", "dvb_subtitle"])
    def test_a_picture_track_is_planned_as_a_converted_one(
        self, sample_project: Project, codec: str
    ) -> None:
        film_with(sample_project, SubtitleStreamInfo(index=3, codec=codec, language="fre"))
        plan = compile_project(sample_project)
        (only,) = subtitles_of(plan)
        assert only == SubtitlePlan(
            source=SubtitleSource.BITMAP,
            language="fre",
            stream_index=3,
            asset="subtitles/t01_s01.sup",
        )
        assert (only.color, only.size) == (None, None)
        assert only.produced and not only.rendered
        assert "title.subtitle_unsupported" not in {issue.code for issue in plan.warnings}

    def test_the_tracks_are_numbered_in_order_with_the_text_and_the_copied_ones(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = film_with(
            sample_project,
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            dvd(4),
            SubtitleStreamInfo(index=5, codec="subrip", language="eng"),
            dvb(6),
        )
        film.subtitle_tracks.append(SubtitleTrack(path=srt, language="spa"))
        tracks = subtitles_of(compile_project(sample_project))
        assert [(t.source, t.stream_index, t.asset) for t in tracks] == [
            (SubtitleSource.PGS, 3, None),
            (SubtitleSource.BITMAP, 4, "subtitles/t01_s02.sup"),
            (SubtitleSource.TEXT, 5, "subtitles/t01_s03.sup"),
            (SubtitleSource.BITMAP, 6, "subtitles/t01_s04.sup"),
            (SubtitleSource.FILE, None, "subtitles/t01_s05.sup"),
        ]

    @pytest.mark.parametrize("codec", ["xsub", "eia_608", "dvb_teletext"])
    def test_the_other_picture_and_data_formats_are_still_refused(
        self, sample_project: Project, codec: str
    ) -> None:
        film_with(sample_project, SubtitleStreamInfo(index=3, codec=codec))
        plan = compile_project(sample_project)
        assert subtitles_of(plan) == ()
        assert len(warnings_of(plan, "title.subtitle_unsupported")) == 1
        assert not warnings_of(plan, CONVERTED)

    def test_an_unanalyzed_title_still_says_the_stream_is_unknown(
        self, sample_project: Project
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(stream_index=3)]
        plan = compile_project(sample_project)
        assert subtitles_of(plan) == ()
        assert warnings_of(plan, "title.subtitle_unknown") and not warnings_of(plan, CONVERTED)

    @pytest.mark.parametrize("size", [(1920, 1080), (1280, 720), (720, 480), (720, 576)])
    def test_the_size_of_the_video_does_not_matter_on_either_disc(
        self, sample_project: Project, size: tuple[int, int]
    ) -> None:
        """The converter puts the canvas where the video picture lands, whatever its size is; a
        PGS made for another size is not copied, a picture track is never refused for it."""
        film_with(sample_project, dvd(), size=size)
        assert subtitles_of(compile_project(sample_project))[0].source is SubtitleSource.BITMAP
        to_720(sample_project)
        film_with(sample_project, dvd(), size=size)
        assert subtitles_of(compile_project(sample_project))[0].source is SubtitleSource.BITMAP

    def test_the_limit_of_tracks_counts_them(self, sample_project: Project) -> None:
        streams = [dvd(index) for index in range(3, 3 + 34)]
        film_with(sample_project, *streams)
        plan = compile_project(sample_project)
        assert len(subtitles_of(plan)) == 32
        assert warnings_of(plan, "title.subtitle_too_many")

    def test_a_picture_track_may_be_the_one_shown_at_start(self, sample_project: Project) -> None:
        film = film_with(sample_project, dvd(), dvb())
        film.subtitle_tracks[1].default = True
        assert compile_project(sample_project).titles[0].default_subtitle == 2

    def test_what_the_panel_asks_is_what_the_plan_does(self, sample_project: Project) -> None:
        film = film_with(sample_project, dvd(), dvb(), SubtitleStreamInfo(index=5, codec="xsub"))
        assert [subtitle_source_for(track, film.media) for track in film.subtitle_tracks] == [
            SubtitleSource.BITMAP,
            SubtitleSource.BITMAP,
            None,
        ]
        # a PGS made for another picture size is not copied, a picture track is converted
        assert subtitle_source_for(film.subtitle_tracks[0], film.media, (1280, 720)) is (
            SubtitleSource.BITMAP
        )


class TestProducedAndRendered:
    """``produced``: a stream is made before the disc is written; ``rendered``: the renderer of
    the text is needed and the look of the disc applies to it."""

    @pytest.mark.parametrize(
        ("source", "produced", "rendered"),
        [
            (SubtitleSource.FILE, True, True),
            (SubtitleSource.TEXT, True, True),
            (SubtitleSource.BITMAP, True, False),
            (SubtitleSource.PGS, False, False),
        ],
    )
    def test_truth_table(self, source: SubtitleSource, produced: bool, rendered: bool) -> None:
        track = SubtitlePlan(source=source)
        assert (track.produced, track.rendered) == (produced, rendered)


class TestTheLookOfAConvertedTrack:
    """It has its own pictures, as a copied PGS track has: a color or a size asked for it does
    nothing, and the plan says so with the sentence of a converted track."""

    def converted(self, project: Project, **look: object) -> Title:
        film = film_with(project, dvd())
        film.subtitle_tracks[0].color = look.get("color")  # type: ignore[assignment]
        film.subtitle_tracks[0].size = look.get("size")  # type: ignore[assignment]
        return film

    def test_the_plan_drops_what_the_track_asked_for_and_says_so(
        self, sample_project: Project
    ) -> None:
        film = self.converted(sample_project, **YELLOW_LARGE)
        plan = compile_project(sample_project)
        (sub,) = subtitles_of(plan)
        assert (sub.color, sub.size) == (None, None) and sub.asset is not None
        (issue,) = [each for each in plan.warnings if each.code == IGNORED]
        assert issue.severity is Severity.WARNING and issue.title_id == film.id
        assert issue.message.startswith(f"« {film.name} » : ")
        assert "piste de sous-titres 1" in issue.message
        assert "convertie en PGS avec ses propres couleurs" in issue.message
        assert "reprise telle quelle" not in issue.message  # not the sentence of a copied track

    def test_a_size_alone_is_dropped_and_said_as_well(self, sample_project: Project) -> None:
        self.converted(sample_project, size=SubtitleSize.SMALL)
        plan = compile_project(sample_project)
        assert subtitles_of(plan)[0].size is None
        assert len(warnings_of(plan, IGNORED)) == 1

    def test_a_track_that_asks_for_nothing_says_nothing(self, sample_project: Project) -> None:
        self.converted(sample_project)
        assert not warnings_of(compile_project(sample_project), IGNORED)

    def test_the_note_names_the_number_of_the_track_on_the_disc(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = film_with(sample_project, dvd(3), dvb(4))
        film.subtitle_tracks[0].enabled = False  # no number on the disc
        film.subtitle_tracks[1].color = SubtitleColor.WHITE
        film.subtitle_tracks.insert(0, SubtitleTrack(path=srt, language="ger"))  # track 1
        (message,) = warnings_of(compile_project(sample_project), IGNORED)
        assert "piste de sous-titres 2" in message

    def test_a_copied_track_keeps_the_sentence_it_always_had(self, sample_project: Project) -> None:
        film = film_with(
            sample_project, SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre")
        )
        film.subtitle_tracks[0].color = SubtitleColor.YELLOW
        (message,) = warnings_of(compile_project(sample_project), IGNORED)
        assert "reprise telle quelle" in message and "convertie" not in message

    def test_a_drawn_track_beside_a_converted_one_keeps_its_look(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = self.converted(sample_project, **YELLOW_LARGE)
        film.subtitle_tracks.append(SubtitleTrack(path=srt, language="eng", **YELLOW_LARGE))
        plan = compile_project(sample_project)
        assert [(s.source, s.color, s.size) for s in subtitles_of(plan)] == [
            (SubtitleSource.BITMAP, None, None),
            (SubtitleSource.FILE, SubtitleColor.YELLOW, SubtitleSize.LARGE),
        ]


class TestTheBoxIsForTheTextOnly:
    def test_a_disc_with_the_box_and_only_picture_tracks_has_no_warning_about_it(
        self, sample_project: Project
    ) -> None:
        film_with(sample_project, dvd(), dvb())
        sample_project.disc.subtitle_box = True
        assert not warnings_of(compile_project(sample_project), BOX)

    def test_one_text_track_is_enough_for_the_warning_and_it_comes_once(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = film_with(sample_project, dvd(), dvb())
        film.subtitle_tracks.append(SubtitleTrack(path=srt, language="spa"))
        sample_project.disc.subtitle_box = True
        assert len(warnings_of(compile_project(sample_project), BOX)) == 1


class TestTheConvertedWarning:
    def test_it_comes_once_for_the_title_and_names_the_tracks(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = film_with(sample_project, dvd(3), dvb(4), dvd(5))
        film.subtitle_tracks.insert(0, SubtitleTrack(path=srt, language="ger"))
        film.subtitle_tracks[2].enabled = False  # the DVB track: no number
        plan = compile_project(sample_project)
        (issue,) = [each for each in plan.warnings if each.code == CONVERTED]
        assert issue.severity is Severity.WARNING
        assert issue.title_id == film.id and issue.element_id is None
        assert issue.message.startswith(f"« {film.name} » : ")
        assert "les pistes de sous-titres image 2, 3 " in issue.message
        assert "expérimental" in issue.message and "jamais essayé sur une platine" in issue.message

    def test_a_single_track_is_said_in_the_singular(self, sample_project: Project) -> None:
        film_with(sample_project, dvd())
        (message,) = warnings_of(compile_project(sample_project), CONVERTED)
        assert "la piste de sous-titres image 1 (DVD ou DVB) est convertie" in message

    def test_each_title_with_such_a_track_has_its_own(self, sample_project: Project) -> None:
        film = film_with(sample_project, dvd())
        bonus = sample_project.titles[1]
        bonus.media = film.media
        bonus.subtitle_tracks = [SubtitleTrack(stream_index=3, language="fre")]
        plan = compile_project(sample_project)
        issues = [each for each in plan.warnings if each.code == CONVERTED]
        assert [each.title_id for each in issues] == [film.id, bonus.id]

    def test_a_disc_without_a_picture_track_never_has_it(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = film_with(
            sample_project,
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=5, codec="xsub", language="ita"),
        )
        film.subtitle_tracks.append(SubtitleTrack(path=srt, language="spa"))
        assert not warnings_of(compile_project(sample_project), CONVERTED)

    def test_an_unchecked_picture_track_says_nothing(self, sample_project: Project) -> None:
        film = film_with(sample_project, dvd())
        film.subtitle_tracks[0].enabled = False
        assert not warnings_of(compile_project(sample_project), CONVERTED)

    def test_the_code_is_the_one_the_report_and_the_tests_name(self) -> None:
        assert SUBTITLE_CONVERTED == CONVERTED
        assert converted_note([1])[0] == CONVERTED

    @pytest.mark.parametrize(
        ("name", "said", "tried"),
        [
            ("fr", "expérimental", "jamais essayé sur une platine"),
            ("en", "experimental", "never tried on a player"),
            ("de", "experimentell", "noch nie auf einem Player ausprobiert"),
            ("es", "experimental", "nunca probado en un reproductor"),
            ("it", "sperimentale", "mai provato su un lettore"),
            ("pl", "eksperymentaln", "nigdy niewypróbowana na odtwarzaczu"),
        ],
    )
    @pytest.mark.parametrize("numbers", [[2], [1, 2]])
    def test_the_sentence_says_experimental_and_that_no_player_was_tried(
        self, language: None, name: str, said: str, tried: str, numbers: list[int]
    ) -> None:
        i18n.install(name)
        text = converted_note(numbers)[1]
        assert said in text.lower() and tried in text
        assert ", ".join(map(str, numbers)) in text


class TestThePlanJson:
    def test_a_plan_with_a_converted_track_round_trips_and_keeps_its_source(
        self, sample_project: Project
    ) -> None:
        film_with(sample_project, dvd(), dvb())
        plan = compile_project(sample_project)
        text = plan_to_json(plan)
        again = plan_from_json(text)
        assert again == plan
        assert [t.source for t in subtitles_of(again)] == [SubtitleSource.BITMAP] * 2
        assert json.loads(text)["titles"][0]["subtitles"][0]["source"] == "bitmap"

    def test_a_plan_without_a_picture_track_has_nothing_new_in_it(
        self, sample_project: Project, srt: Path
    ) -> None:
        """Nothing of the picture tracks is added to the plan: the converter reads what it needs
        from the source when it runs, so the plan of every disc without a picture track is what it
        was, but for the time offset, the forced flag and the choice to keep the styles
        that every track of the plan carries since 1.5.0."""
        film = film_with(sample_project, SubtitleStreamInfo(index=3, codec="subrip"))
        film.subtitle_tracks.append(SubtitleTrack(path=srt, language="fre"))
        data = json.loads(plan_to_json(compile_project(sample_project)))
        assert "bitmap" not in json.dumps(data)
        for sub in data["titles"][0]["subtitles"]:
            assert set(sub) == {
                "source",
                "language",
                "path",
                "stream_index",
                "asset",
                "color",
                "size",
                "offset_ms",
                "forced",
                "keep_styles",
            }
