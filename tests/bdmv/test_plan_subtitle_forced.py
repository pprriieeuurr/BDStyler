"""The forced flag in the plan (since 1.5.0, EXPERIMENTAL): which tracks carry it, what the plan
says of it once for each movie, and the copied PGS track that keeps the flags it has.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.bdmv.plan import (
    FORCEABLE_SOURCES,
    DiscPlan,
    SubtitleSource,
    compile_project,
    plan_from_json,
    plan_to_json,
    subtitle_source_for,
)
from bdstyler.bdmv.subtitle_notes import (
    SUBTITLE_FORCED_EXPERIMENTAL,
    SUBTITLE_FORCED_IGNORED,
    forced_ignored_note,
    forced_note,
)
from bdstyler.models import (
    Issue,
    MediaInfo,
    Project,
    Severity,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)

STREAMS = (
    SubtitleStreamInfo(index=3, codec="subrip", language="eng"),
    SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre"),
    SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="ger"),
)


def analyzed(title: Title, *subtitles: SubtitleStreamInfo, size: tuple[int, int] = (1920, 1080)):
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
    path = tmp_path / "film.forced.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


def film(project: Project, srt: Path, forced: tuple[bool, bool, bool, bool]) -> Title:
    """The movie with a file, a text, a copied PGS and a DVD track, flagged as ``forced`` says."""
    title = analyzed(project.titles[0], *STREAMS)
    title.subtitle_tracks = [
        SubtitleTrack(path=srt, language="fre", forced=forced[0]),
        SubtitleTrack(stream_index=3, language="eng", forced=forced[1]),
        SubtitleTrack(stream_index=4, language="fre", forced=forced[2]),
        SubtitleTrack(stream_index=5, language="ger", forced=forced[3]),
    ]
    return title


def said(plan: DiscPlan, code: str) -> list[Issue]:
    return [issue for issue in plan.warnings if issue.code == code]


class TestWhichTracksCarryIt:
    def test_no_track_is_forced_by_default(self, sample_project: Project, srt: Path) -> None:
        film(sample_project, srt, (False,) * 4)
        plan = compile_project(sample_project)
        assert [sub.forced for sub in plan.titles[0].subtitles] == [False] * 4

    def test_a_file_a_text_and_a_picture_track_carry_it(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (True, True, False, True))
        file, text, pgs, bitmap = compile_project(sample_project).titles[0].subtitles
        assert [sub.source for sub in (file, text, pgs, bitmap)] == [
            SubtitleSource.FILE,
            SubtitleSource.TEXT,
            SubtitleSource.PGS,
            SubtitleSource.BITMAP,
        ]
        assert [sub.forced for sub in (file, text, pgs, bitmap)] == [True, True, False, True]
        assert not said(compile_project(sample_project), SUBTITLE_FORCED_IGNORED)  # none is copied

    def test_a_copied_track_never_carries_it(self, sample_project: Project, srt: Path) -> None:
        film(sample_project, srt, (False, False, True, False))
        plan = compile_project(sample_project)
        assert [sub.forced for sub in plan.titles[0].subtitles] == [False] * 4

    def test_the_sources_that_can_be_forced_are_those_that_are_written(self) -> None:
        assert set(FORCEABLE_SOURCES) == set(SubtitleSource) - {SubtitleSource.PGS}

    def test_the_flag_follows_its_track_when_another_one_is_left_out(
        self, sample_project: Project, srt: Path
    ) -> None:
        title = film(sample_project, srt, (False, True, False, False))
        title.subtitle_tracks[0].enabled = False
        plan = compile_project(sample_project)
        assert [(sub.language, sub.forced) for sub in plan.titles[0].subtitles] == [
            ("eng", True),
            ("fre", False),
            ("ger", False),
        ]

    def test_a_track_the_disc_does_not_take_carries_nothing(self, sample_project: Project) -> None:
        title = analyzed(sample_project.titles[0], SubtitleStreamInfo(index=3, codec="xsub"))
        title.subtitle_tracks = [SubtitleTrack(stream_index=3, forced=True)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        assert not said(plan, SUBTITLE_FORCED_EXPERIMENTAL)

    def test_a_track_that_is_not_checked_carries_nothing(
        self, sample_project: Project, srt: Path
    ) -> None:
        title = film(sample_project, srt, (True, True, True, True))
        for track in title.subtitle_tracks:
            track.enabled = False
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        assert not said(plan, SUBTITLE_FORCED_EXPERIMENTAL)
        assert not said(plan, SUBTITLE_FORCED_IGNORED)

    def test_the_panel_and_the_phone_follow_the_rule_of_the_plan(
        self, sample_project: Project, srt: Path
    ) -> None:
        """The interfaces ask ``subtitle_source_for`` and ``FORCEABLE_SOURCES``: the tracks that
        they let be flagged are those that the plan writes flagged."""
        title = film(sample_project, srt, (True, True, True, True))
        plan = compile_project(sample_project)
        frame = sample_project.disc.video_format.size
        offered = [
            subtitle_source_for(track, title.media, frame) in FORCEABLE_SOURCES
            for track in title.subtitle_tracks
        ]
        assert offered == [True, True, False, True]
        assert [sub.forced for sub in plan.titles[0].subtitles] == offered


class TestTheNoteOfAForcedTrack:
    def test_it_is_said_once_for_a_movie_with_the_number_of_the_track(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (False, True, False, False))
        plan = compile_project(sample_project)
        (note,) = said(plan, SUBTITLE_FORCED_EXPERIMENTAL)
        assert note.severity is Severity.WARNING
        assert note.title_id == sample_project.titles[0].id
        assert "piste de sous-titres 2 est" in note.message  # the second track of the disc
        assert "expérimental" in note.message and "jamais essayé sur une platine" in note.message
        assert note.message.startswith(f"« {sample_project.titles[0].name} » : ")

    def test_two_forced_tracks_are_one_sentence_in_the_plural(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (True, False, False, True))
        (note,) = said(compile_project(sample_project), SUBTITLE_FORCED_EXPERIMENTAL)
        assert "les pistes de sous-titres 1, 4 sont marquées comme forcées" in note.message

    def test_the_numbers_are_those_of_the_disc_not_of_the_project(
        self, sample_project: Project, srt: Path
    ) -> None:
        title = film(sample_project, srt, (False, False, False, True))
        title.subtitle_tracks[0].enabled = False  # the DVD track is the third of the disc
        (note,) = said(compile_project(sample_project), SUBTITLE_FORCED_EXPERIMENTAL)
        assert "piste de sous-titres 3 est" in note.message

    def test_each_movie_has_its_own(self, sample_project: Project, srt: Path) -> None:
        film(sample_project, srt, (True, False, False, False))
        other = sample_project.titles[1]
        other.subtitle_tracks = [SubtitleTrack(path=srt, language="fre", forced=True)]
        notes = said(compile_project(sample_project), SUBTITLE_FORCED_EXPERIMENTAL)
        assert sorted(note.title_id or "" for note in notes) == sorted(
            [sample_project.titles[0].id, other.id]
        )

    def test_it_says_the_open_point(self, sample_project: Project, srt: Path) -> None:
        film(sample_project, srt, (True, False, False, False))
        (note,) = said(compile_project(sample_project), SUBTITLE_FORCED_EXPERIMENTAL)
        assert "sous-titres sont coupés" in note.message
        assert "ne commande pas" in note.message

    def test_a_disc_without_a_forced_track_has_none(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (False,) * 4)
        plan = compile_project(sample_project)
        assert not said(plan, SUBTITLE_FORCED_EXPERIMENTAL)
        assert not said(plan, SUBTITLE_FORCED_IGNORED)

    def test_it_is_a_pure_text_in_both_numbers(self) -> None:
        code, one = forced_note([2])
        _, two = forced_note([1, 4])
        assert code == SUBTITLE_FORCED_EXPERIMENTAL == "title.subtitle_forced_experimental"
        assert "la piste de sous-titres 2 est marquée" in one
        assert "les pistes de sous-titres 1, 4 sont marquées" in two

    def test_it_is_translated(self, sample_project: Project, srt: Path, language: None) -> None:
        film(sample_project, srt, (True, False, False, False))
        for code in ("en", "de", "es", "it", "pl"):
            i18n.install(code)
            (note,) = said(compile_project(sample_project), SUBTITLE_FORCED_EXPERIMENTAL)
            assert "expérimental" not in note.message, code
            assert "BDStyler" in note.message, code


class TestACopiedTrackAskedToBeForced:
    def test_the_plan_says_that_it_keeps_its_own_flags(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (False, False, True, False))
        plan = compile_project(sample_project)
        (note,) = said(plan, SUBTITLE_FORCED_IGNORED)
        assert note.severity is Severity.WARNING
        assert note.title_id == sample_project.titles[0].id
        assert "piste de sous-titres 3 est une piste PGS reprise telle quelle" in note.message
        assert "ses propres indicateurs" in note.message
        assert not said(plan, SUBTITLE_FORCED_EXPERIMENTAL)  # nothing is written flagged

    def test_the_number_is_the_one_of_the_disc(self, sample_project: Project, srt: Path) -> None:
        title = film(sample_project, srt, (False, False, True, False))
        title.subtitle_tracks[1].enabled = False
        (note,) = said(compile_project(sample_project), SUBTITLE_FORCED_IGNORED)
        assert "piste de sous-titres 2 est" in note.message

    def test_each_copied_track_has_its_own_sentence(
        self, sample_project: Project, srt: Path
    ) -> None:
        title = analyzed(
            sample_project.titles[0],
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="eng"),
        )
        title.subtitle_tracks = [
            SubtitleTrack(stream_index=3, forced=True),
            SubtitleTrack(stream_index=4, forced=True),
        ]
        notes = said(compile_project(sample_project), SUBTITLE_FORCED_IGNORED)
        assert [("piste de sous-titres 1 est" in n.message) for n in notes] == [True, False]
        assert "piste de sous-titres 2 est" in notes[1].message

    def test_a_copied_track_that_is_not_asked_says_nothing(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (False, False, False, False))
        assert not said(compile_project(sample_project), SUBTITLE_FORCED_IGNORED)

    def test_a_copied_track_that_is_not_checked_says_nothing(
        self, sample_project: Project, srt: Path
    ) -> None:
        title = film(sample_project, srt, (False, False, True, False))
        title.subtitle_tracks[2].enabled = False
        assert not said(compile_project(sample_project), SUBTITLE_FORCED_IGNORED)

    def test_a_pgs_track_that_the_disc_does_not_take_says_nothing_of_it(
        self, sample_project: Project
    ) -> None:
        """A PGS track made for another picture size is not burned: its own sentence is said."""
        title = analyzed(
            sample_project.titles[0],
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle"),
            size=(1280, 720),
        )
        title.subtitle_tracks = [SubtitleTrack(stream_index=3, forced=True)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        assert not said(plan, SUBTITLE_FORCED_IGNORED)

    def test_the_text_of_the_sentence(self) -> None:
        code, text = forced_ignored_note(3)
        assert code == SUBTITLE_FORCED_IGNORED == "title.subtitle_forced_ignored"
        assert text.startswith("la piste de sous-titres 3 ")


class TestTheJsonOfThePlan:
    def test_the_plan_survives_json_with_its_flags(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (True, True, False, True))
        plan = compile_project(sample_project)
        again = plan_from_json(plan_to_json(plan))
        assert again == plan
        written = json.loads(plan_to_json(plan))["titles"][0]["subtitles"]
        assert [sub["forced"] for sub in written] == [True, True, False, True]

    def test_a_plan_written_before_the_flag_existed_loads_without_it(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (False,) * 4)
        plan = compile_project(sample_project)
        data = json.loads(plan_to_json(plan))
        for sub in data["titles"][0]["subtitles"]:
            del sub["forced"]
        assert plan_from_json(json.dumps(data)) == plan

    def test_the_other_keys_of_a_track_of_the_plan_are_untouched(
        self, sample_project: Project, srt: Path
    ) -> None:
        film(sample_project, srt, (False,) * 4)
        written = json.loads(plan_to_json(compile_project(sample_project)))
        for sub in written["titles"][0]["subtitles"]:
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
            assert sub["forced"] is False
