"""Subtitle plan: sources, numbering, track at startup, button pitfalls."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from bdstyler import i18n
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
    subtitle_styled,
)
from bdstyler.models import (
    Action,
    ActionKind,
    MediaInfo,
    Project,
    Severity,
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

    @pytest.mark.parametrize(
        "name",
        [
            "film.srt",
            "film.ass",
            "film.ssa",
            "film.vtt",
            "FILM.SRT",
            "Film.Ass",
            "film.SSA",
            "x.VTT",
        ],
    )
    def test_the_four_subtitle_formats_are_accepted_whatever_the_case(
        self, sample_project: Project, tmp_path: Path, name: str
    ) -> None:
        """A file that is not an SRT one used to be skipped: the plan now takes the ASS, SSA and
        WebVTT files as well (their suffix, in any case), and draws them like an SRT one."""
        path = tmp_path / name
        path.write_text("x", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=path)]
        plan = compile_project(sample_project)
        (only,) = plan.titles[0].subtitles
        assert (only.source, only.path, only.rendered) == (SubtitleSource.FILE, path, True)
        assert "title.subtitle_unsupported" not in codes(plan)

    @pytest.mark.parametrize(
        "name", ["film.txt", "film.sub", "film.sup", "film.idx", "film", "ass"]
    )
    def test_another_file_is_skipped_and_the_four_formats_are_named(
        self, sample_project: Project, tmp_path: Path, name: str
    ) -> None:
        other = tmp_path / name
        other.write_text("x", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=other)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        (issue,) = [i for i in plan.warnings if i.code == "title.subtitle_unsupported"]
        assert name in issue.message
        assert all(word in issue.message for word in ("SRT", "ASS", "SSA", "WebVTT"))

    def test_an_ass_file_says_that_its_styles_are_simplified_once(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        ass, ssa = tmp_path / "film.ass", tmp_path / "other.SSA"
        for path in (ass, ssa):
            path.write_text("x", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=ass),
            SubtitleTrack(path=ssa),
        ]
        plan = compile_project(sample_project)
        said = [i for i in plan.warnings if i.code == "title.subtitle_styles_simplified"]
        assert len(said) == 2  # one for each file, with its name
        assert "film.ass" in said[0].message and "other.SSA" in said[1].message
        assert all(issue.severity is Severity.WARNING for issue in said)

    @pytest.mark.parametrize("name", ["film.srt", "film.vtt"])
    def test_an_srt_or_webvtt_file_has_no_styles_to_simplify(
        self, sample_project: Project, tmp_path: Path, name: str
    ) -> None:
        path = tmp_path / name
        path.write_text("x", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=path)]
        assert "title.subtitle_styles_simplified" not in codes(compile_project(sample_project))

    def test_an_unchecked_ass_file_says_nothing(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "film.ass"
        path.write_text("x", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=path, enabled=False)]
        assert "title.subtitle_styles_simplified" not in codes(compile_project(sample_project))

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


class TestTheOffset:
    """``SubtitleTrack.offset_ms`` reaches the plan, whatever the source of the track."""

    def film(self, project: Project, srt: Path, offsets: tuple[int, int, int, int]) -> None:
        film = analyzed(
            project.titles[0],
            SubtitleStreamInfo(index=3, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="ger"),
        )
        film.subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=offsets[0]),
            SubtitleTrack(stream_index=3, language="eng", offset_ms=offsets[1]),
            SubtitleTrack(stream_index=4, language="fre", offset_ms=offsets[2]),
            SubtitleTrack(stream_index=5, language="ger", offset_ms=offsets[3]),
        ]

    def test_a_track_that_is_not_shifted_has_an_offset_of_zero(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.film(sample_project, srt, (0, 0, 0, 0))
        plan = compile_project(sample_project)
        assert [sub.offset_ms for sub in plan.titles[0].subtitles] == [0, 0, 0, 0]

    def test_each_kind_of_track_carries_its_offset(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.film(sample_project, srt, (1500, -800, 250, -3_600_000))
        file, text, pgs, bitmap = compile_project(sample_project).titles[0].subtitles
        assert [sub.source for sub in (file, text, pgs, bitmap)] == [
            SubtitleSource.FILE,
            SubtitleSource.TEXT,
            SubtitleSource.PGS,
            SubtitleSource.BITMAP,
        ]
        assert [sub.offset_ms for sub in (file, text, pgs, bitmap)] == [1500, -800, 250, -3_600_000]

    def test_the_offset_follows_its_track_when_another_one_is_left_out(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.film(sample_project, srt, (1500, -800, 250, 40))
        sample_project.titles[0].subtitle_tracks[1].enabled = False
        plan = compile_project(sample_project)
        assert [(sub.language, sub.offset_ms) for sub in plan.titles[0].subtitles] == [
            ("fre", 1500),
            ("fre", 250),
            ("ger", 40),
        ]

    def test_a_track_that_the_disc_does_not_take_carries_nothing(
        self, sample_project: Project
    ) -> None:
        film = analyzed(sample_project.titles[0], SubtitleStreamInfo(index=3, codec="xsub"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=3, offset_ms=900)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()

    def test_the_plan_survives_json_with_its_offsets(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.film(sample_project, srt, (1500, -800, 250, 40))
        plan = compile_project(sample_project)
        again = plan_from_json(plan_to_json(plan))
        assert again == plan
        assert [sub.offset_ms for sub in again.titles[0].subtitles] == [1500, -800, 250, 40]
        written = json.loads(plan_to_json(plan))["titles"][0]["subtitles"]
        assert [sub["offset_ms"] for sub in written] == [1500, -800, 250, 40]

    def test_a_plan_written_before_the_offset_existed_loads_without_one(
        self, sample_project: Project, srt: Path
    ) -> None:
        self.film(sample_project, srt, (0, 0, 0, 0))
        plan = compile_project(sample_project)
        data = json.loads(plan_to_json(plan))
        for sub in data["titles"][0]["subtitles"]:
            del sub["offset_ms"]
        assert plan_from_json(json.dumps(data)) == plan

    def test_an_offset_makes_no_warning_whatever_the_track(
        self, sample_project: Project, srt: Path
    ) -> None:
        """The offset is meant for every track, a copied one too: nothing is refused or said."""
        self.film(sample_project, srt, (0, 0, 0, 0))
        before = codes(compile_project(sample_project))
        self.film(sample_project, srt, (1500, -800, 250, 40))
        assert codes(compile_project(sample_project)) == before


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

    @pytest.mark.parametrize(
        ("code", "names"),
        [
            ("en", "“Bonus”; “Suite”"),
            ("de", "„Bonus“; „Suite“"),
            ("es", "«Bonus»; «Suite»"),
            ("it", "«Bonus»; «Suite»"),
        ],
    )
    def test_their_names_are_quoted_as_the_language_does(
        self, sample_project: Project, srt: Path, language: None, code: str, names: str
    ) -> None:
        film, bonus = sample_project.titles
        film.subtitle_tracks = [SubtitleTrack(path=srt), SubtitleTrack(path=srt)]
        bonus.subtitle_tracks = [SubtitleTrack(path=srt)]
        sample_project.add_title(replace(bonus, id="suite", name="Suite"))
        i18n.install(code)
        (warning,) = self.choose(sample_project, 2)
        assert names in warning, warning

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
        others = [tmp_path / name for name in ("film.ass", "film.vtt", "film.SSA", "film.txt")]
        for other in others:
            other.write_text("x", encoding="utf-8")
        film.subtitle_tracks = [
            *(SubtitleTrack(stream_index=index) for index in (3, 4, 5, 6, 9)),
            SubtitleTrack(path=srt),
            *(SubtitleTrack(path=other) for other in others),
        ]
        expected = [subtitle_source_for(track, film.media) for track in film.subtitle_tracks]
        planned = compile_project(sample_project).titles[0].subtitles
        assert [plan.source for plan in planned] == [s for s in expected if s is not None]


class TestStyled:
    """``subtitle_styled``: a track that is a SubStation Alpha one, file or stream."""

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("film.ass", True),
            ("film.ssa", True),
            ("FILM.ASS", True),
            ("film.fr.Ssa", True),
            ("film.srt", False),
            ("film.vtt", False),
            ("film.txt", False),
            ("ass", False),  # a name, not a suffix
        ],
    )
    def test_a_file_by_its_suffix(self, name: str, expected: bool) -> None:
        assert subtitle_styled(SubtitleTrack(path=Path(name)), None) is expected

    @pytest.mark.parametrize(
        ("codec", "expected"),
        [
            ("ass", True),
            ("ssa", True),
            ("subrip", False),
            ("webvtt", False),
            ("mov_text", False),
            ("hdmv_pgs_subtitle", False),
            ("dvd_subtitle", False),
        ],
    )
    def test_a_stream_by_its_codec(
        self, sample_project: Project, codec: str, expected: bool
    ) -> None:
        film = analyzed(sample_project.titles[0], SubtitleStreamInfo(index=3, codec=codec))
        assert subtitle_styled(SubtitleTrack(stream_index=3), film.media) is expected

    def test_a_stream_the_analysis_does_not_know_is_not_styled(
        self, sample_project: Project
    ) -> None:
        film = analyzed(sample_project.titles[0], SubtitleStreamInfo(index=3, codec="ass"))
        assert not subtitle_styled(SubtitleTrack(stream_index=4), film.media)  # another stream
        assert not subtitle_styled(SubtitleTrack(stream_index=3), None)  # no analysis
        assert not subtitle_styled(SubtitleTrack(), film.media)  # neither stream nor file

    def test_the_stream_rule_is_the_one_the_plan_warns_with(self, sample_project: Project) -> None:
        film = analyzed(
            sample_project.titles[0],
            SubtitleStreamInfo(index=3, codec="ass"),
            SubtitleStreamInfo(index=4, codec="subrip"),
        )
        film.subtitle_tracks = [SubtitleTrack(stream_index=3), SubtitleTrack(stream_index=4)]
        said = [
            i
            for i in compile_project(sample_project).warnings
            if i.code == "title.subtitle_styles_simplified"
        ]
        assert len(said) == 1  # for the ASS stream (its sentence is the one of the streams)
        assert "#3" in said[0].message
