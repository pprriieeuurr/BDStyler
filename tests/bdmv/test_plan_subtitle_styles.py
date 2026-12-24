"""Keeping the styles of an ASS or SSA track in the plan (since 1.5.0, EXPERIMENTAL): which tracks
keep them, what the plan says of it once for each movie in place of the sentence of the tracks that
keep nothing, and the track that asks to keep what it does not have.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.bdmv.plan import (
    DiscPlan,
    SubtitleSource,
    compile_project,
    plan_from_json,
    plan_to_json,
    subtitle_source_for,
    subtitle_styled,
)
from bdstyler.bdmv.subtitle_notes import (
    SUBTITLE_KEEP_STYLES_IGNORED,
    SUBTITLE_STYLES_EXPERIMENTAL,
    SUBTITLE_STYLES_SIMPLIFIED,
    keep_styles_ignored_note,
    styles_experimental_note,
)
from bdstyler.models import (
    Issue,
    MediaInfo,
    Project,
    Severity,
    SubtitleColor,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)

STREAMS = (
    SubtitleStreamInfo(index=3, codec="ass", language="eng"),
    SubtitleStreamInfo(index=4, codec="ssa", language="fre"),
    SubtitleStreamInfo(index=5, codec="subrip", language="ger"),
    SubtitleStreamInfo(index=6, codec="hdmv_pgs_subtitle", language="spa"),
    SubtitleStreamInfo(index=7, codec="dvd_subtitle", language="ita"),
    SubtitleStreamInfo(index=8, codec="webvtt", language="jpn"),
)
CONTENT = "1\n00:00:01,000 --> 00:00:02,000\nBonjour\n"


def analyzed(title: Title, *subtitles: SubtitleStreamInfo) -> Title:
    title.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080, duration_ms=3_599_000
        ),
        subtitles=list(subtitles),
    )
    return title


@pytest.fixture
def files(tmp_path: Path) -> dict[str, Path]:
    """One file of each suffix."""
    made = {}
    for suffix in ("ass", "ssa", "srt", "vtt", "ASS"):
        path = tmp_path / f"film.{suffix}"
        path.write_text(CONTENT, encoding="utf-8")
        made[suffix] = path
    return made


def film(project: Project, files: dict[str, Path], keep: bool = True) -> Title:
    """The movie with an .ass, an .ssa, an .srt and a .vtt file and the six streams, in this
    order; every track asks to keep its styles unless ``keep`` is False."""
    title = analyzed(project.titles[0], *STREAMS)
    title.subtitle_tracks = [
        SubtitleTrack(path=files["ass"], language="fre", keep_styles=keep),
        SubtitleTrack(path=files["ssa"], language="eng", keep_styles=keep),
        SubtitleTrack(path=files["srt"], language="ger", keep_styles=keep),
        SubtitleTrack(path=files["vtt"], language="ita", keep_styles=keep),
    ] + [SubtitleTrack(stream_index=s.index, language="und", keep_styles=keep) for s in STREAMS]
    return title


def said(plan: DiscPlan, code: str) -> list[Issue]:
    return [issue for issue in plan.warnings if issue.code == code]


class TestWhichTracksKeepThem:
    def test_no_track_keeps_them_by_default(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files, keep=False)
        plan = compile_project(sample_project)
        assert [sub.keep_styles for sub in plan.titles[0].subtitles] == [False] * 10
        assert not said(plan, SUBTITLE_STYLES_EXPERIMENTAL)
        assert not said(plan, SUBTITLE_KEEP_STYLES_IGNORED)

    def test_an_ass_or_ssa_file_or_stream_keeps_them_and_nothing_else_does(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files)
        subs = compile_project(sample_project).titles[0].subtitles
        assert [(sub.source, sub.keep_styles) for sub in subs] == [
            (SubtitleSource.FILE, True),  # film.ass
            (SubtitleSource.FILE, True),  # film.ssa
            (SubtitleSource.FILE, False),  # film.srt
            (SubtitleSource.FILE, False),  # film.vtt
            (SubtitleSource.TEXT, True),  # ass
            (SubtitleSource.TEXT, True),  # ssa
            (SubtitleSource.TEXT, False),  # subrip
            (SubtitleSource.PGS, False),
            (SubtitleSource.BITMAP, False),
            (SubtitleSource.TEXT, False),  # webvtt
        ]

    def test_the_suffix_is_read_without_regard_to_case(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = analyzed(sample_project.titles[0])
        title.subtitle_tracks = [SubtitleTrack(path=files["ASS"], keep_styles=True)]
        (sub,) = compile_project(sample_project).titles[0].subtitles
        assert sub.keep_styles

    def test_the_panel_and_the_phone_follow_the_rule_of_the_plan(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        """The interfaces ask ``subtitle_styled`` (and the source): the tracks they let keep
        their styles are those that the plan has keep them."""
        title = film(sample_project, files)
        plan = compile_project(sample_project)
        frame = sample_project.disc.video_format.size
        offered = [
            subtitle_source_for(track, title.media, frame)
            in (SubtitleSource.FILE, SubtitleSource.TEXT)
            and subtitle_styled(track, title.media)
            for track in title.subtitle_tracks
        ]
        assert [sub.keep_styles for sub in plan.titles[0].subtitles] == offered

    def test_the_rest_of_the_track_is_the_same_with_or_without_it(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = film(sample_project, files, keep=False)
        before = compile_project(sample_project).titles[0].subtitles
        for track in title.subtitle_tracks:
            track.keep_styles = True
        after = compile_project(sample_project).titles[0].subtitles
        for one, other in zip(before, after, strict=True):
            assert (one.source, one.language, one.path, one.asset) == (
                other.source,
                other.language,
                other.path,
                other.asset,
            )

    def test_the_color_a_track_holds_is_kept_and_not_used(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = analyzed(sample_project.titles[0])
        title.subtitle_tracks = [
            SubtitleTrack(path=files["ass"], keep_styles=True, color=SubtitleColor.YELLOW)
        ]
        (sub,) = compile_project(sample_project).titles[0].subtitles
        assert sub.keep_styles and sub.color is SubtitleColor.YELLOW

    def test_a_track_that_is_not_checked_keeps_nothing_and_says_nothing(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = film(sample_project, files)
        for track in title.subtitle_tracks:
            track.enabled = False
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        assert not said(plan, SUBTITLE_STYLES_EXPERIMENTAL)
        assert not said(plan, SUBTITLE_KEEP_STYLES_IGNORED)
        assert not said(plan, SUBTITLE_STYLES_SIMPLIFIED)

    def test_a_stream_of_a_video_that_was_not_analyzed_keeps_nothing(
        self, sample_project: Project
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(stream_index=3, keep_styles=True)]
        sample_project.titles[0].media = None
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        assert not said(plan, SUBTITLE_STYLES_EXPERIMENTAL)


class TestTheNoteOfTracksThatKeepThem:
    def test_it_is_said_once_for_a_movie_with_the_numbers_of_the_tracks(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files)
        (note,) = said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)
        assert note.severity is Severity.WARNING
        assert note.title_id == sample_project.titles[0].id
        assert note.message.startswith(f"« {sample_project.titles[0].name} » : ")
        assert "les pistes de sous-titres 1, 2, 5, 6 gardent les styles" in note.message

    def test_it_says_that_a_black_text_is_lost_in_the_outline_that_stays_black(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files)
        (note,) = said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)
        assert "le contour reste noir : un texte noir ou très foncé s'y perd" in note.message

    def test_one_track_is_a_sentence_in_the_singular(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = analyzed(sample_project.titles[0])
        title.subtitle_tracks = [
            SubtitleTrack(path=files["srt"]),
            SubtitleTrack(path=files["ass"], keep_styles=True),
        ]
        (note,) = said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)
        assert "la piste de sous-titres 2 garde les styles" in note.message

    def test_the_numbers_are_those_of_the_disc_not_of_the_project(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = analyzed(sample_project.titles[0])
        title.subtitle_tracks = [
            SubtitleTrack(path=files["srt"], enabled=False),
            SubtitleTrack(path=files["vtt"]),
            SubtitleTrack(path=files["ass"], keep_styles=True),
        ]
        (note,) = said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)
        assert "la piste de sous-titres 2 garde" in note.message

    def test_it_says_what_is_kept_and_what_is_not(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files)
        (note,) = said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)
        text = note.message
        assert "expérimental" in text and "jamais essayé sur une platine" in text
        kept, _, not_kept = text.partition("Pas gardés")
        for word in ("couleurs du texte", "alignement", "marges", "positions"):
            assert word in kept, word
        assert "jamais plus près d'un bord que les marges du disque" in kept
        for word in (
            "transparence",
            "contour et de l'ombre",
            "polices et les tailles",
            "déplacements",
            "fondus",
            "karaoké",
            "dessins",
            "rotation",
            "échelle",
            "étirée sur toute l'image du disque",
            "couleur choisie",
        ):
            assert word in not_kept, word

    def test_each_movie_has_its_own(self, sample_project: Project, files: dict[str, Path]) -> None:
        film(sample_project, files)
        other = sample_project.titles[1]
        other.subtitle_tracks = [SubtitleTrack(path=files["ass"], keep_styles=True)]
        notes = said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)
        assert sorted(note.title_id or "" for note in notes) == sorted(
            [sample_project.titles[0].id, other.id]
        )

    def test_it_takes_the_place_of_the_sentence_of_the_tracks_that_keep_nothing(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = film(sample_project, files)
        title.subtitle_tracks[1].keep_styles = False  # film.ssa keeps nothing
        title.subtitle_tracks[5].keep_styles = False  # the ssa stream too
        plan = compile_project(sample_project)
        (note,) = said(plan, SUBTITLE_STYLES_EXPERIMENTAL)
        assert "les pistes de sous-titres 1, 5 gardent" in note.message
        simplified = said(plan, SUBTITLE_STYLES_SIMPLIFIED)
        assert len(simplified) == 2  # the two tracks that keep nothing, each its own sentence
        assert any("film.ssa" in issue.message for issue in simplified)
        assert any("sous-titres #4" in issue.message for issue in simplified)
        assert not any("film.ass" in issue.message for issue in simplified)

    def test_the_old_sentence_is_there_for_a_track_that_keeps_nothing(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files, keep=False)
        plan = compile_project(sample_project)
        assert len(said(plan, SUBTITLE_STYLES_SIMPLIFIED)) == 4  # two files, two streams
        assert not said(plan, SUBTITLE_STYLES_EXPERIMENTAL)

    def test_a_track_that_keeps_its_styles_has_no_old_sentence(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files)
        assert not said(compile_project(sample_project), SUBTITLE_STYLES_SIMPLIFIED)

    def test_a_disc_without_such_a_track_has_none(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = analyzed(sample_project.titles[0], *STREAMS)
        title.subtitle_tracks = [SubtitleTrack(path=files["srt"]), SubtitleTrack(stream_index=5)]
        assert not said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)

    def test_it_is_a_pure_text_in_both_numbers(self) -> None:
        code, one = styles_experimental_note([2])
        _, two = styles_experimental_note([1, 4])
        assert code == SUBTITLE_STYLES_EXPERIMENTAL == "title.subtitle_styles_experimental"
        assert one.startswith("la piste de sous-titres 2 garde les styles")
        assert two.startswith("les pistes de sous-titres 1, 4 gardent les styles")

    def test_it_is_translated(
        self, sample_project: Project, files: dict[str, Path], language: None
    ) -> None:
        film(sample_project, files)
        for code in ("en", "de", "es", "it", "pl"):
            i18n.install(code)
            (note,) = said(compile_project(sample_project), SUBTITLE_STYLES_EXPERIMENTAL)
            assert "garde les styles" not in note.message, code
            assert "ASS" in note.message, code


class TestATrackThatHasNoneToKeep:
    def test_the_plan_says_so_for_each_such_track_with_its_number(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files)
        notes = said(compile_project(sample_project), SUBTITLE_KEEP_STYLES_IGNORED)
        assert all(note.severity is Severity.WARNING for note in notes)
        assert all(note.title_id == sample_project.titles[0].id for note in notes)
        numbers = [int(note.message.split("sous-titres ")[1].split(" ")[0]) for note in notes]
        assert numbers == [3, 4, 7, 8, 9, 10]  # film.srt, film.vtt, subrip, pgs, dvd, webvtt
        assert all(
            "« garder les styles » de cette piste ne change rien" in n.message for n in notes
        )

    def test_a_track_that_does_not_ask_says_nothing(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files, keep=False)
        assert not said(compile_project(sample_project), SUBTITLE_KEEP_STYLES_IGNORED)

    def test_a_track_that_is_not_checked_says_nothing(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        title = analyzed(sample_project.titles[0])
        title.subtitle_tracks = [SubtitleTrack(path=files["srt"], keep_styles=True, enabled=False)]
        assert not said(compile_project(sample_project), SUBTITLE_KEEP_STYLES_IGNORED)

    def test_a_track_that_the_disc_does_not_take_says_nothing(
        self, sample_project: Project
    ) -> None:
        title = analyzed(sample_project.titles[0], SubtitleStreamInfo(index=3, codec="xsub"))
        title.subtitle_tracks = [SubtitleTrack(stream_index=3, keep_styles=True)]
        plan = compile_project(sample_project)
        assert plan.titles[0].subtitles == ()
        assert not said(plan, SUBTITLE_KEEP_STYLES_IGNORED)

    def test_the_text_of_the_sentence(self) -> None:
        code, text = keep_styles_ignored_note(3)
        assert code == SUBTITLE_KEEP_STYLES_IGNORED == "title.subtitle_keep_styles_ignored"
        assert text.startswith("la piste de sous-titres 3 n'est pas un fichier ou un flux ASS")


class TestTheJsonOfThePlan:
    def test_the_plan_survives_json_with_its_choice(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files)
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan
        written = json.loads(plan_to_json(plan))["titles"][0]["subtitles"]
        assert [sub["keep_styles"] for sub in written] == [
            True, True, False, False, True, True, False, False, False, False,
        ]  # fmt: skip

    def test_a_plan_written_before_the_choice_existed_loads_without_it(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files, keep=False)
        plan = compile_project(sample_project)
        data = json.loads(plan_to_json(plan))
        for sub in data["titles"][0]["subtitles"]:
            del sub["keep_styles"]
        assert plan_from_json(json.dumps(data)) == plan

    def test_the_choice_is_false_for_every_track_of_a_default_project(
        self, sample_project: Project, files: dict[str, Path]
    ) -> None:
        film(sample_project, files, keep=False)
        written = json.loads(plan_to_json(compile_project(sample_project)))
        assert {sub["keep_styles"] for sub in written["titles"][0]["subtitles"]} == {False}
