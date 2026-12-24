"""What the plan says of the look of the subtitles (release 1.5): the box behind the text is
EXPERIMENTAL and the plan warns about it, once, when it is on and there is a track to draw it on;
a track may have a color and a size of its own, which the plan carries for the tracks that are
drawn and drops, with a warning, for a track that is copied.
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
)
from bdstyler.bdmv.subtitle_look import (
    SUBTITLE_BOX_EXPERIMENTAL,
    SUBTITLE_LOOK_IGNORED,
    box_note,
    look_ignored_note,
)
from bdstyler.models import (
    MediaInfo,
    Project,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)

CODE = "disc.subtitle_box_experimental"


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


def with_streams(title: Title, *subtitles: SubtitleStreamInfo) -> None:
    title.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080, duration_ms=3_599_000
        ),
        subtitles=list(subtitles),
    )


def warnings_of(plan: DiscPlan) -> list[str]:
    return [issue.code for issue in plan.warnings]


class TestTheWarning:
    def test_the_code_is_the_one_the_tests_and_the_report_name(self) -> None:
        assert SUBTITLE_BOX_EXPERIMENTAL == CODE

    def test_a_box_on_an_srt_file_is_warned_about_once(
        self, sample_project: Project, srt: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        sample_project.titles[1].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        sample_project.disc.subtitle_box = True
        plan = compile_project(sample_project)
        assert warnings_of(plan).count(CODE) == 1  # one sentence for the disc, not one per track
        (issue,) = [each for each in plan.warnings if each.code == CODE]
        assert issue.severity is Severity.WARNING
        assert issue.title_id is None and issue.element_id is None

    def test_a_box_on_a_text_track_of_a_video_is_warned_about(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        with_streams(film, SubtitleStreamInfo(index=3, codec="subrip", language="eng"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=3, language="eng")]
        sample_project.disc.subtitle_box = True
        assert CODE in warnings_of(compile_project(sample_project))

    def test_no_warning_without_the_box(self, sample_project: Project, srt: Path) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        assert sample_project.disc.subtitle_box is False
        assert CODE not in warnings_of(compile_project(sample_project))

    def test_no_warning_when_nothing_is_drawn_from_a_text(self, sample_project: Project) -> None:
        """A PGS track of a video is copied with the pictures it has; a disc with no subtitle at
        all draws nothing: a sentence about a box that is drawn on nothing would be noise.
        """
        sample_project.disc.subtitle_box = True
        assert CODE not in warnings_of(compile_project(sample_project))
        film = sample_project.titles[0]
        with_streams(film, SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=4, language="fre")]
        assert CODE not in warnings_of(compile_project(sample_project))

    def test_a_copied_track_beside_a_drawn_one_does_not_hide_the_warning(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = sample_project.titles[0]
        with_streams(film, SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"))
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=4, language="fre"),
            SubtitleTrack(path=srt, language="eng"),
        ]
        sample_project.disc.subtitle_box = True
        assert CODE in warnings_of(compile_project(sample_project))

    def test_a_track_that_is_unchecked_draws_nothing(
        self, sample_project: Project, srt: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", enabled=False)
        ]
        sample_project.disc.subtitle_box = True
        assert CODE not in warnings_of(compile_project(sample_project))

    def test_a_track_drawn_in_a_later_title_is_enough_for_the_warning(
        self, sample_project: Project, srt: Path
    ) -> None:
        """The first title has no subtitle (or only a copied one): the disc is boxed all the
        same, and the one sentence is not cut to the first title.
        """
        film, second = sample_project.titles[0], sample_project.titles[1]
        second.subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        sample_project.disc.subtitle_box = True
        assert film.subtitle_tracks == []
        assert warnings_of(compile_project(sample_project)).count(CODE) == 1
        with_streams(film, SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=4, language="fre")]
        assert warnings_of(compile_project(sample_project)).count(CODE) == 1

    @pytest.mark.parametrize(
        ("name", "said", "tried"),
        [
            ("fr", "expérimental", "jamais essayé sur une platine"),
            ("en", "experimental", "never tried on a player"),
            ("de", "experimentell", "noch nie auf einem Player ausprobiert"),
            ("es", "experimental", "nunca probado en un reproductor"),
            ("it", "sperimentale", "mai provato su un lettore"),
            ("pl", "eksperymentaln", "nigdy niewypróbowane na odtwarzaczu"),
        ],
    )
    def test_the_sentence_says_experimental_and_that_no_player_was_tried(
        self, sample_project: Project, srt: Path, language: None, name: str, said: str, tried: str
    ) -> None:
        i18n.install(name)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        sample_project.disc.subtitle_box = True
        (issue,) = [each for each in compile_project(sample_project).warnings if each.code == CODE]
        assert said in issue.message.lower()
        assert tried in issue.message

    def test_the_other_settings_of_the_look_are_not_labelled_experimental(
        self, sample_project: Project, srt: Path
    ) -> None:
        """They change pixels inside objects that every disc has (the documents say they were not
        tried on a player, but the plan does not warn).
        """
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        sample_project.disc.subtitle_outline = SubtitleOutline.THICK
        sample_project.disc.subtitle_margin = SubtitleMargin.HIGH
        assert not [
            code for code in warnings_of(compile_project(sample_project)) if "subtitle" in code
        ]


class TestBoxNote:
    """The function on its own: it reads the plans of the titles, not the project."""

    def test_nothing_without_a_box_whatever_the_titles(self, sample_project: Project) -> None:
        assert box_note(False, []) is None
        assert box_note(False, compile_project(sample_project).titles) is None

    def test_nothing_for_a_box_and_no_title(self) -> None:
        assert box_note(True, []) is None


def test_the_plan_with_the_warning_round_trips_through_its_json(
    sample_project: Project, srt: Path
) -> None:
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    sample_project.disc.subtitle_box = True
    plan = compile_project(sample_project)
    assert plan_from_json(plan_to_json(plan)) == plan


def test_the_plan_of_a_disc_without_the_box_is_what_it_was(
    sample_project: Project, srt: Path
) -> None:
    """The box is drawn at the compilation, from the project: the plan of a disc that has none
    has not one more warning, nor one more field.
    """
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    plain = compile_project(sample_project)
    sample_project.disc.subtitle_box = True
    boxed = compile_project(sample_project)
    assert [issue for issue in boxed.warnings if issue.code != CODE] == list(plain.warnings)
    assert boxed.titles == plain.titles and boxed.menus == plain.menus


IGNORED = "title.subtitle_look_ignored"
YELLOW_LARGE = {"color": SubtitleColor.YELLOW, "size": SubtitleSize.LARGE}


def subtitles_of(plan: DiscPlan, title: int = 0) -> tuple[SubtitlePlan, ...]:
    return plan.titles[title].subtitles


class TestTheLookOfATrack:
    """``SubtitleTrack.color`` and ``size`` reach ``SubtitlePlan``, which the compilation reads."""

    def test_a_track_with_nothing_of_its_own_has_nothing_in_the_plan(
        self, sample_project: Project, srt: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        (sub,) = subtitles_of(compile_project(sample_project))
        assert (sub.color, sub.size) == (None, None)

    def test_an_srt_file_carries_its_color_and_its_size(
        self, sample_project: Project, srt: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", **YELLOW_LARGE)
        ]
        plan = compile_project(sample_project)
        (sub,) = subtitles_of(plan)
        assert sub.source is SubtitleSource.FILE
        assert (sub.color, sub.size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert IGNORED not in warnings_of(plan)

    def test_a_text_track_of_a_video_carries_them_too(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        with_streams(film, SubtitleStreamInfo(index=3, codec="subrip", language="eng"))
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="eng", size=SubtitleSize.SMALL)
        ]
        (sub,) = subtitles_of(compile_project(sample_project))
        assert sub.source is SubtitleSource.TEXT
        assert (sub.color, sub.size) == (None, SubtitleSize.SMALL)  # each one separately

    def test_the_tracks_of_the_title_each_have_their_own(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = sample_project.titles[0]
        with_streams(film, SubtitleStreamInfo(index=3, codec="subrip", language="eng"))
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="eng"),
            SubtitleTrack(path=srt, language="fre", **YELLOW_LARGE),
        ]
        looks = [(sub.color, sub.size) for sub in subtitles_of(compile_project(sample_project))]
        assert looks == [(None, None), (SubtitleColor.YELLOW, SubtitleSize.LARGE)]

    def test_a_styled_text_track_keeps_its_look_and_the_note_about_the_styles(
        self, sample_project: Project
    ) -> None:
        """An ASS track is drawn from its text, its own colors and positions left aside: the look
        of the project applies to it, the track's own included.
        """
        film = sample_project.titles[0]
        with_streams(film, SubtitleStreamInfo(index=3, codec="ass", language="eng"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=3, language="eng", **YELLOW_LARGE)]
        plan = compile_project(sample_project)
        (sub,) = subtitles_of(plan)
        assert (sub.color, sub.size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert "title.subtitle_styles_simplified" in warnings_of(plan)
        assert IGNORED not in warnings_of(plan)

    def test_an_unchecked_track_is_not_in_the_plan_and_says_nothing(
        self, sample_project: Project, srt: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", enabled=False, **YELLOW_LARGE)
        ]
        plan = compile_project(sample_project)
        assert subtitles_of(plan) == () and IGNORED not in warnings_of(plan)


class TestACopiedTrackKeepsItsOwnLook:
    def copied(self, project: Project, **look: object) -> Title:
        film = project.titles[0]
        with_streams(film, SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=4, language="fre", **look)]  # type: ignore[arg-type]
        return film

    def test_the_plan_drops_what_the_track_asked_for_and_says_so(
        self, sample_project: Project
    ) -> None:
        film = self.copied(sample_project, **YELLOW_LARGE)
        plan = compile_project(sample_project)
        (sub,) = subtitles_of(plan)
        assert sub.source is SubtitleSource.PGS
        assert (sub.color, sub.size) == (None, None) and sub.asset is None
        (issue,) = [each for each in plan.warnings if each.code == IGNORED]
        assert issue.severity is Severity.WARNING
        assert issue.title_id == film.id and issue.element_id is None
        assert issue.message.startswith(f"« {film.name} » : ")
        assert "piste de sous-titres 1" in issue.message and "PGS" in issue.message
        assert "reprise telle quelle" in issue.message and "garde son aspect" in issue.message

    def test_a_size_alone_is_dropped_and_said_as_well(self, sample_project: Project) -> None:
        self.copied(sample_project, size=SubtitleSize.SMALL)
        plan = compile_project(sample_project)
        assert subtitles_of(plan)[0].size is None
        assert warnings_of(plan).count(IGNORED) == 1

    def test_a_copied_track_that_asks_for_nothing_says_nothing(
        self, sample_project: Project
    ) -> None:
        self.copied(sample_project)
        assert IGNORED not in warnings_of(compile_project(sample_project))

    def test_the_note_names_the_number_of_the_track_on_the_disc(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = sample_project.titles[0]
        with_streams(
            film,
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=5, codec="hdmv_pgs_subtitle", language="eng"),
        )
        film.subtitle_tracks = [
            SubtitleTrack(path=srt, language="ger", **YELLOW_LARGE),  # track 1 of the disc
            SubtitleTrack(stream_index=4, language="fre", enabled=False, **YELLOW_LARGE),  # none
            SubtitleTrack(stream_index=5, language="eng", **YELLOW_LARGE),  # track 2
        ]
        plan = compile_project(sample_project)
        looks = [(sub.source, sub.color) for sub in subtitles_of(plan)]
        assert looks == [(SubtitleSource.FILE, SubtitleColor.YELLOW), (SubtitleSource.PGS, None)]
        (issue,) = [each for each in plan.warnings if each.code == IGNORED]
        assert "piste de sous-titres 2" in issue.message

    def test_a_copied_track_beside_a_drawn_one_does_not_change_the_drawn_one(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = self.copied(sample_project, **YELLOW_LARGE)
        film.subtitle_tracks.append(SubtitleTrack(path=srt, language="eng", **YELLOW_LARGE))
        plan = compile_project(sample_project)
        looks = [(sub.source, sub.color, sub.size) for sub in subtitles_of(plan)]
        assert looks == [
            (SubtitleSource.PGS, None, None),
            (SubtitleSource.FILE, SubtitleColor.YELLOW, SubtitleSize.LARGE),
        ]
        assert warnings_of(plan).count(IGNORED) == 1

    def test_a_pgs_track_that_is_not_burned_at_all_says_nothing_of_its_look(
        self, sample_project: Project
    ) -> None:
        """A PGS track made for another picture size is left out of the disc: it has the note of
        that, and what it asked for does not matter.
        """
        film = self.copied(sample_project, **YELLOW_LARGE)
        assert film.media is not None and film.media.video is not None
        film.media.video.width, film.media.video.height = 1280, 720  # the disc is 1920 x 1080
        plan = compile_project(sample_project)
        assert subtitles_of(plan) == ()
        assert IGNORED not in warnings_of(plan)
        assert "title.subtitle_pgs_resized" in warnings_of(plan)


class TestTheNoteOnItsOwn:
    def test_it_has_the_code_the_plan_and_the_tests_name(self) -> None:
        assert SUBTITLE_LOOK_IGNORED == IGNORED

    def test_it_gives_the_code_and_a_text_with_the_number(self) -> None:
        code, text = look_ignored_note(3)
        assert code == IGNORED
        assert "3" in text and "PGS" in text

    @pytest.mark.parametrize(
        ("name", "said"),
        [
            ("en", "copied as it is"),
            ("de", "unverändert kopierte PGS-Spur"),
            ("es", "copiada tal cual"),
            ("it", "copiata così com'è"),
            ("pl", "PGS przenoszona bez zmian"),
        ],
    )
    def test_it_is_translated(self, language: None, name: str, said: str) -> None:
        i18n.install(name)
        assert said in look_ignored_note(2)[1]


class TestThePlanCarriesTheLook:
    def test_the_plan_with_a_look_round_trips_through_its_json(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = sample_project.titles[0]
        film.subtitle_tracks = [SubtitleTrack(path=srt, language="fre", **YELLOW_LARGE)]
        plan = compile_project(sample_project)
        again = plan_from_json(plan_to_json(plan))
        assert again == plan
        assert subtitles_of(again)[0].color is SubtitleColor.YELLOW  # an enum, not its text

    def test_a_plan_written_without_the_look_still_loads(
        self, sample_project: Project, srt: Path
    ) -> None:
        """A plan saved by an earlier release has no ``color`` and ``size`` in its tracks."""
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        plan = compile_project(sample_project)
        data = json.loads(plan_to_json(plan))
        for sub in data["titles"][0]["subtitles"]:
            del sub["color"], sub["size"]
        assert plan_from_json(json.dumps(data)) == plan

    def test_a_plan_with_a_color_that_does_not_exist_is_refused(
        self, sample_project: Project, srt: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        data = json.loads(plan_to_json(compile_project(sample_project)))
        data["titles"][0]["subtitles"][0]["color"] = "red"
        with pytest.raises(ValueError, match="red"):
            plan_from_json(json.dumps(data))
