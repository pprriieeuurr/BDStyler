"""Subtitle plan: sources, numbering, track at startup, button pitfalls."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.plan import (
    MAX_SUBTITLE_TRACKS,
    DiscPlan,
    PlanError,
    SubtitlePlan,
    SubtitleSource,
    compile_project,
    plan_from_json,
    plan_to_json,
    subtitle_source_for,
)
from bdstyler.models import (
    Action,
    ActionKind,
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)


def analyzed(title: Title, *subtitles: SubtitleStreamInfo, size: tuple[int, int] = (1920, 1080)):
    """Gives the title an analysis: video of ``size``, and the given subtitle streams."""
    width, height = size
    title.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", width=width, height=height, duration_ms=3_599_000
        ),
        subtitles=list(subtitles),
    )
    return title


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


def codes(plan: DiscPlan) -> set[str]:
    return {issue.code for issue in plan.warnings}


def button_codes(plan: DiscPlan, button_id: str) -> set[str]:
    return {issue.code for issue in plan.warnings if issue.element_id == button_id}


class TestSources:
    def test_an_srt_file_is_rendered(self, sample_project: Project, srt: Path) -> None:
        film = sample_project.titles[0]
        film.subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        (only,) = compile_project(sample_project).titles[0].subtitles
        assert only == SubtitlePlan(
            source=SubtitleSource.FILE,
            language="fre",
            path=srt,
            asset="subtitles/t01_s01.sup",
        )
        assert only.rendered

    def test_text_streams_are_rendered_and_pgs_streams_copied(
        self, sample_project: Project
    ) -> None:
        film = analyzed(
            sample_project.titles[0],
            SubtitleStreamInfo(index=3, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"),
        )
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=4, language="fre"),
            SubtitleTrack(stream_index=3, language="eng"),
        ]
        pgs, text = compile_project(sample_project).titles[0].subtitles
        assert (pgs.source, pgs.stream_index, pgs.asset, pgs.rendered) == (
            SubtitleSource.PGS,
            4,
            None,
            False,
        )
        assert (text.source, text.stream_index, text.asset) == (
            SubtitleSource.TEXT,
            3,
            "subtitles/t01_s02.sup",  # number = rank among the burned tracks
        )

    def test_ass_styles_are_announced_as_simplified(self, sample_project: Project) -> None:
        film = analyzed(sample_project.titles[0], SubtitleStreamInfo(index=3, codec="ass"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=3)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles[0].source is SubtitleSource.TEXT
        assert "title.subtitle_styles_simplified" in codes(plan)

    @pytest.mark.parametrize(
        ("stream", "size", "code"),
        [
            (SubtitleStreamInfo(index=3, codec="xsub"), (1920, 1080), "unsupported"),
            (SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle"), (1280, 720), "pgs_resized"),
            (SubtitleStreamInfo(index=3, codec="eia_608"), (1920, 1080), "unsupported"),
            (SubtitleStreamInfo(index=3, codec="dvb_teletext"), (1920, 1080), "unsupported"),
        ],
    )
    def test_what_cannot_be_burnt_is_skipped_and_said(
        self,
        sample_project: Project,
        stream: SubtitleStreamInfo,
        size: tuple[int, int],
        code: str,
    ) -> None:
        film = analyzed(sample_project.titles[0], stream, size=size)
        film.subtitle_tracks = [SubtitleTrack(stream_index=3)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == () and f"title.subtitle_{code}" in codes(plan)

    def test_a_stream_of_an_unanalyzed_title_is_skipped(self, sample_project: Project) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(stream_index=3)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == () and "title.subtitle_unknown" in codes(plan)

    def test_a_file_that_is_not_srt_is_skipped(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        other = tmp_path / "film.ass"
        other.write_text("[Script Info]", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=other)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == () and "title.subtitle_unsupported" in codes(plan)

    def test_a_missing_srt_file_blocks_the_compilation(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=tmp_path / "absent.srt")]
        with pytest.raises(PlanError) as error:
            compile_project(sample_project)
        assert "title.subtitle_file_missing" in {issue.code for issue in error.value.issues}

    def test_an_unchecked_missing_file_does_not_block(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=tmp_path / "absent.srt", enabled=False)
        ]
        assert compile_project(sample_project).titles[0].subtitles == ()


class TestNumbering:
    def test_unchecked_tracks_leave_no_hole_and_the_default_follows(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = analyzed(
            sample_project.titles[0],
            SubtitleStreamInfo(index=3, codec="subrip"),
            SubtitleStreamInfo(index=4, codec="subrip"),
        )
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=3, enabled=False),
            SubtitleTrack(stream_index=4),
            SubtitleTrack(path=srt, default=True),
        ]
        title = compile_project(sample_project).titles[0]
        assert [s.stream_index for s in title.subtitles] == [4, None]
        assert [s.asset for s in title.subtitles] == [
            "subtitles/t01_s01.sup",
            "subtitles/t01_s02.sup",
        ]
        assert title.default_subtitle == 2

    def test_no_default_by_default_and_none_for_an_unchecked_track(
        self, sample_project: Project, srt: Path
    ) -> None:
        film = sample_project.titles[0]
        film.subtitle_tracks = [SubtitleTrack(path=srt)]
        assert compile_project(sample_project).titles[0].default_subtitle is None
        film.subtitle_tracks = [SubtitleTrack(path=srt, enabled=False, default=True)]
        assert compile_project(sample_project).titles[0].default_subtitle is None

    def test_beyond_the_limit_tracks_are_dropped(self, sample_project: Project, srt: Path) -> None:
        film = sample_project.titles[0]
        film.subtitle_tracks = [SubtitleTrack(path=srt) for _ in range(MAX_SUBTITLE_TRACKS + 2)]
        plan = compile_project(sample_project)
        assert len(plan.titles[0].subtitles) == MAX_SUBTITLE_TRACKS
        assert "title.subtitle_too_many" in codes(plan)

    def test_each_title_numbers_its_own_assets(self, sample_project: Project, srt: Path) -> None:
        for title in sample_project.titles:
            title.subtitle_tracks = [SubtitleTrack(path=srt)]
        film, bonus = compile_project(sample_project).titles
        assert (film.subtitles[0].asset, bonus.subtitles[0].asset) == (
            "subtitles/t01_s01.sup",
            "subtitles/t02_s01.sup",
        )

    def test_the_duration_comes_from_the_picture(self, sample_project: Project) -> None:
        analyzed(sample_project.titles[0])
        film, bonus = compile_project(sample_project).titles
        assert film.duration_s == 3599.0 and bonus.duration_s is None

    def test_the_plan_survives_json(self, sample_project: Project, srt: Path) -> None:
        film = analyzed(sample_project.titles[0], SubtitleStreamInfo(index=4, codec="subrip"))
        film.subtitle_tracks = [
            SubtitleTrack(path=srt, default=True),
            SubtitleTrack(stream_index=4),
        ]
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan


class TestButtons:
    """Sample project: "Lire" plays the movie, "Bonus" the bonus, "Chapitres" a menu."""

    def with_subtitles(self, project: Project, srt: Path, count: int = 1) -> None:
        project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt) for _ in range(count)]

    def add(self, project: Project, button_id: str, *actions: Action) -> None:
        button = project.menus[0].get_button(button_id)
        assert button is not None
        button.actions = [*actions, *button.actions]

    def test_no_note_when_no_title_has_subtitles(self, sample_project: Project) -> None:
        self.add(sample_project, "btn-play", Action(kind=ActionKind.SET_AUDIO, stream_number=1))
        assert not button_codes(compile_project(sample_project), "btn-play")

    def test_audio_alone_cuts_the_subtitles(self, sample_project: Project, srt: Path) -> None:
        self.with_subtitles(sample_project, srt)
        self.add(sample_project, "btn-play", Action(kind=ActionKind.SET_AUDIO, stream_number=1))
        assert button_codes(compile_project(sample_project), "btn-play") == {
            "action.audio_clears_subtitles"
        }

    def test_audio_with_subtitles_and_a_title_is_clean(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.with_subtitles(sample_project, srt)
        self.add(
            sample_project,
            "btn-play",
            Action(kind=ActionKind.SET_AUDIO, stream_number=1),
            Action(kind=ActionKind.SET_SUBTITLE, stream_number=1),
        )
        plan = compile_project(sample_project)
        assert not button_codes(plan, "btn-play")
        play = plan.menus[0].buttons[0]
        assert (play.audio, play.subtitle) == (1, 1)

    def test_a_choice_made_without_starting_a_title_lasts(
        self, sample_project: Project, srt: Path
    ) -> None:
        """The disc keeps it (stream_memory): nothing to warn of, subtitles off included."""
        for title in sample_project.titles:
            title.subtitle_tracks = [SubtitleTrack(path=srt)]
        self.add(
            sample_project, "btn-scenes", Action(kind=ActionKind.SET_SUBTITLE, stream_number=1)
        )
        assert not button_codes(compile_project(sample_project), "btn-scenes")
        self.add(sample_project, "btn-scenes", Action(kind=ActionKind.SET_SUBTITLE))
        assert not button_codes(compile_project(sample_project), "btn-scenes")

    def choose(self, project: Project, number: int, button_id: str = "btn-scenes") -> list[str]:
        """The warnings of a button that chooses subtitle track ``number``."""
        self.add(project, button_id, Action(kind=ActionKind.SET_SUBTITLE, stream_number=number))
        plan = compile_project(project)
        return [f"{w.code} {w.message}" for w in plan.warnings if w.element_id == button_id]

    def test_a_movie_with_fewer_tracks_keeps_its_own_setting(
        self, sample_project: Project, srt: Path
    ) -> None:
        film, bonus = sample_project.titles
        film.subtitle_tracks = [SubtitleTrack(path=srt), SubtitleTrack(path=srt)]
        bonus.subtitle_tracks = [SubtitleTrack(path=srt)]
        (warning,) = self.choose(sample_project, 2)
        assert warning.startswith("action.subtitle_track_missing ")
        assert "n° 2 n'existe pas dans « Bonus », qui garde alors" in warning

    def test_several_movies_with_fewer_tracks(self, sample_project: Project, srt: Path) -> None:
        film, bonus = sample_project.titles
        film.subtitle_tracks = [SubtitleTrack(path=srt), SubtitleTrack(path=srt)]
        bonus.subtitle_tracks = [SubtitleTrack(path=srt)]
        for number in range(1, 5):
            sample_project.add_title(
                Title(
                    name=f"Suite {number}",
                    source_path=film.source_path,
                    subtitle_tracks=[SubtitleTrack(path=srt)],
                )
            )
        (warning,) = self.choose(sample_project, 2)
        assert "dans « Bonus » ; « Suite 1 » ; « Suite 2 » (+ 2 autres), qui gardent" in warning

    def test_a_movie_without_subtitles_is_not_counted(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.with_subtitles(sample_project, srt, count=2)  # the bonus has none
        assert self.choose(sample_project, 2) == []

    def test_the_movie_the_button_plays_is_reported_once(
        self, sample_project: Project, srt: Path
    ) -> None:
        film, bonus = sample_project.titles
        film.subtitle_tracks = [SubtitleTrack(path=srt)]
        bonus.subtitle_tracks = [SubtitleTrack(path=srt), SubtitleTrack(path=srt)]
        (warning,) = self.choose(sample_project, 2, "btn-play")  # "Lire" plays the movie
        assert warning.startswith("action.subtitle_out_of_range ")

    @pytest.mark.parametrize(
        ("first", "second", "shown"),
        [
            (("fre", "French"), ("fre", "French (Canada)"), "French|French (Canada)"),
            (("fre", ""), ("eng", ""), "fre|eng"),
            (("fre", "Dialogues"), ("eng", "dialogues"), "fre|eng"),
            (("fre", "French"), ("fre", "french "), None),
            (("fre", "French"), ("fre", ""), None),
            (("und", ""), ("eng", "English"), None),
            (("fra", ""), ("fre", ""), None),  # two codes of one language
        ],
    )
    def test_a_number_that_is_not_the_same_track_everywhere(
        self,
        sample_project: Project,
        first: tuple[str, str],
        second: tuple[str, str],
        shown: str | None,
    ) -> None:
        for title, (language, name) in zip(sample_project.titles, (first, second), strict=True):
            analyzed(title, SubtitleStreamInfo(index=3, codec="subrip", title=name))
            title.subtitle_tracks = [SubtitleTrack(stream_index=3, language=language)]
        warnings = self.choose(sample_project, 1)
        if shown is None:
            assert warnings == []
            return
        (warning,) = warnings
        assert warning.startswith("action.subtitle_track_differs ")
        track, other = shown.split("|")
        film, bonus = sample_project.titles
        assert f"« {track} » dans « {film.name} », « {other} » dans « {bonus.name} »" in warning

    def test_the_names_of_files_are_not_compared(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        other = tmp_path / "bonus.fr.srt"
        other.write_text(srt.read_text(encoding="utf-8"), encoding="utf-8")
        film, bonus = sample_project.titles
        film.subtitle_tracks = [SubtitleTrack(path=srt, language="fre", label=srt.name)]
        bonus.subtitle_tracks = [SubtitleTrack(path=other, language="fre", label=other.name)]
        assert self.choose(sample_project, 1) == []

    def test_only_the_burned_tracks_are_numbered(self, sample_project: Project, srt: Path) -> None:
        film, bonus = sample_project.titles
        film.subtitle_tracks = [
            SubtitleTrack(path=srt, language="ger", label="German", enabled=False),
            SubtitleTrack(path=srt, language="fre", label="French"),
        ]
        bonus.subtitle_tracks = [SubtitleTrack(path=srt, language="fre", label="French")]
        assert self.choose(sample_project, 1) == []

    def test_a_track_beyond_the_title_s_own(self, sample_project: Project, srt: Path) -> None:
        self.with_subtitles(sample_project, srt, count=2)
        self.add(sample_project, "btn-play", Action(kind=ActionKind.SET_SUBTITLE, stream_number=2))
        self.add(
            sample_project, "btn-extras", Action(kind=ActionKind.SET_SUBTITLE, stream_number=2)
        )
        plan = compile_project(sample_project)
        assert "action.subtitle_out_of_range" not in button_codes(plan, "btn-play")
        extras = [w for w in plan.warnings if w.element_id == "btn-extras"]
        assert [w.code for w in extras] == ["action.subtitle_out_of_range"]
        assert "le titre qu'il lance n'en a que 0" in extras[0].message

    def test_turning_subtitles_off_before_a_title_is_clean(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.with_subtitles(sample_project, srt)
        self.add(sample_project, "btn-play", Action(kind=ActionKind.SET_SUBTITLE))  # disabled
        plan = compile_project(sample_project)
        assert not button_codes(plan, "btn-play") and plan.menus[0].buttons[0].subtitle == 0


class TestSharedRule:
    """The "On the disc" column of the panel and the plan apply the same rule."""

    @pytest.mark.parametrize("size", [(1920, 1080), (1280, 720)])
    def test_the_panel_rule_matches_the_plan(
        self, sample_project: Project, srt: Path, tmp_path: Path, size: tuple[int, int]
    ) -> None:
        film = analyzed(
            sample_project.titles[0],
            SubtitleStreamInfo(index=3, codec="subrip"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle"),
            SubtitleStreamInfo(index=5, codec="dvd_subtitle"),
            SubtitleStreamInfo(index=6, codec="ass"),
            size=size,
        )
        other = tmp_path / "film.ass"
        other.write_text("[Script Info]", encoding="utf-8")
        film.subtitle_tracks = [
            *(SubtitleTrack(stream_index=index) for index in (3, 4, 5, 6, 9)),
            SubtitleTrack(path=srt),
            SubtitleTrack(path=other),
        ]
        expected = [subtitle_source_for(track, film.media) for track in film.subtitle_tracks]
        planned = compile_project(sample_project).titles[0].subtitles
        assert [plan.source for plan in planned] == [s for s in expected if s is not None]
