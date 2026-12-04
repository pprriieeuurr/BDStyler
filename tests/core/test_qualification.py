"""Qualification disc: content that describes itself, project, and agreement with the checklist.

The checklist (``docs/QUALIFICATION.md``) states precise things — this button leads there, that
arrow selects this button, this subtitle appears at that time: these tests check that it is true.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import DestinationKind, DiscPlan, SubtitleSource, compile_project
from bdstyler.core import qualification as q
from bdstyler.models import (
    FPS_23_976,
    AudioStreamInfo,
    EncodingMode,
    MediaInfo,
    SubtitleStreamInfo,
    TextElement,
    VideoStreamInfo,
)
from bdstyler.subtitles import Span, parse_srt

GRID = Path(__file__).resolve().parents[2] / "docs" / "QUALIFICATION.md"


def video(seconds: int) -> VideoStreamInfo:
    return VideoStreamInfo(
        index=0, codec="h264", width=1920, height=1080, frame_rate=FPS_23_976,
        duration_ms=seconds * 1000,
    )  # fmt: skip


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    result = q.QualificationSources(
        film=tmp_path / "film.mkv",
        bonus=tmp_path / "bonus.mkv",
        film_srt=tmp_path / "film.fr.srt",
        bonus_srt=tmp_path / "bonus.fr.srt",
        bonus_srt_en=tmp_path / "bonus.en.srt",
    )
    result.film_srt.write_text(q.film_subtitles_fr(), encoding="utf-8")
    result.bonus_srt.write_text(q.bonus_subtitles_fr(), encoding="utf-8")
    result.bonus_srt_en.write_text(q.bonus_subtitles_en(), encoding="utf-8")
    return result


def analyses(sources: q.QualificationSources) -> tuple[MediaInfo, MediaInfo]:
    """The analysis that the media made by the tool give: the movie's, the bonus's."""
    film = MediaInfo(
        path=sources.film,
        duration_ms=240_000,
        video=video(240),
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre"),
            AudioStreamInfo(index=2, codec="aac", channels=6, bit_rate=384_000, language="eng"),
        ],
        subtitles=[
            SubtitleStreamInfo(index=3, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="ger"),
        ],
    )
    bonus = MediaInfo(
        path=sources.bonus,
        duration_ms=185_000,
        video=video(185),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000)],
    )
    return film, bonus


@pytest.fixture
def plan(sources: q.QualificationSources) -> DiscPlan:
    """Plan of the disc, with the analysis that the media made by the tool give."""
    film, bonus = analyses(sources)
    project = q.build_project(sources, film_info=film, bonus_info=bonus)
    return compile_project(project)


def buttons(plan: DiscPlan, menu: str) -> dict[str, object]:
    found = next(m for m in plan.menus if m.name == menu)
    return {button.label: button for button in found.buttons}


class TestSubtitleTexts:
    def test_every_numbered_subtitle_announces_its_own_time(self) -> None:
        for text, pattern in (
            (q.film_subtitles_fr(), r"FR n° \d+ — prévu à (\d+:\d\d)"),
            (q.film_subtitles_en(), r"EN #\d+ — due at (\d+:\d\d)"),
            (q.film_subtitles_de(), r"DE Nr\. \d+ — erwartet um (\d+:\d\d)"),
        ):
            cues = parse_srt(text).cues
            announced = [(cue, re.search(pattern, cue.text)) for cue in cues]
            timed = [(cue, match) for cue, match in announced if match is not None]
            assert len(timed) >= 23  # every 10 s, from 0:05 to 3:55
            assert all(q.clock(cue.start) == match.group(1) for cue, match in timed)

    def test_the_special_french_cues(self) -> None:
        cues = {round(cue.start, 1): cue for cue in parse_srt(q.film_subtitles_fr()).cues}
        assert all(span.italic for span in cues[15.0].lines[0])
        assert cues[25.0].alignment == 8
        assert len(cues[35.0].text) > 120  # too long: the rendering cuts it
        assert cues[46.5].lines == ((Span("FR n° 5 bis — chevauchement", bold=True),),)
        assert (cues[46.5].start, cues[46.5].end) == (46.5, 48.5)
        assert "Été, à côté, œuvre" in cues[55.0].text

    def test_the_bonus_subtitles_start_at_once(self) -> None:
        for text in (q.bonus_subtitles_fr(), q.bonus_subtitles_en()):
            first = parse_srt(text).cues[0]
            assert (first.start, first.end) == (1.0, 6.0)

    def test_the_quick_version_stays_inside_its_titles(self) -> None:
        for text in (q.film_subtitles_fr(q.QUICK), q.film_subtitles_en(q.QUICK)):
            assert max(cue.end for cue in parse_srt(text).cues) <= q.QUICK.film_seconds


class TestDisc:
    def test_titles_tracks_and_chapters(self, plan: DiscPlan) -> None:
        film, bonus = plan.titles
        assert (film.name, film.chapters) == (q.FILM_NAME, (0.0, 60.0, 120.0, 180.0))
        assert [(a.channels, a.copy, a.language) for a in film.audio] == [
            (2, True, "fre"),  # AC-3 2.0 copied
            (6, False, "eng"),  # AAC 5.1 converted to AC-3 5.1
        ]
        assert [(s.source, s.language) for s in film.subtitles] == [
            (SubtitleSource.FILE, "fre"),
            (SubtitleSource.TEXT, "eng"),
            (SubtitleSource.PGS, "ger"),
        ]
        assert [(s.source, s.language) for s in bonus.subtitles] == [
            (SubtitleSource.FILE, "fre"),
            (SubtitleSource.FILE, "eng"),
        ]
        # the bonus starts on its track 2, chosen by the title's object before playback (D3)
        assert film.default_subtitle is None and bonus.default_subtitle == 2
        assert bonus.chapters == (0.0, 170.0)
        assert plan.volume_label == "BDSTYLER_ESSAI"

    @pytest.mark.parametrize("copy", [False, True])
    def test_the_bonus_may_be_copied(self, sources: q.QualificationSources, copy: bool) -> None:
        film, bonus = analyses(sources)
        assert bonus.video is not None  # encoded for a Blu-ray, as the tool does with --copy
        bonus.video.profile, bonus.video.level, bonus.video.pixel_format = "High", "4.1", "yuv420p"
        project = q.build_project(sources, film_info=film, bonus_info=bonus, copy_bonus=copy)
        modes = [EncodingMode.AUTO, EncodingMode.REMUX if copy else EncodingMode.AUTO]
        assert [title.encoding for title in project.titles] == modes
        assert [title.copy_video for title in compile_project(project).titles] == [False, copy]

    def test_where_titles_end(self, plan: DiscPlan) -> None:
        film, bonus = plan.titles
        assert (film.end.kind, film.end.number) == (DestinationKind.MENU, 1)  # main menu
        chapters = next(m for m in plan.menus if m.name == "Chapitres")
        assert (bonus.end.kind, bonus.end.number) == (DestinationKind.MENU, chapters.number)

    def test_main_menu_buttons_do_what_the_grid_says(self, plan: DiscPlan) -> None:
        main = buttons(plan, "Menu principal")
        assert list(main) == [
            "Lire le film",
            "Film en VO sous-titrée",
            "Chapitres",
            "Bonus",
            "Bonus sans sous-titres",
            "Langues (essais)",
        ]
        vo = main["Film en VO sous-titrée"]
        assert (vo.audio, vo.subtitle, vo.jump.kind, vo.jump.number) == (  # type: ignore[attr-defined]
            2, 2, DestinationKind.TITLE, 1,
        )  # fmt: skip
        silent = main["Bonus sans sous-titres"]
        assert (silent.subtitle, silent.jump.number) == (0, 2)  # type: ignore[attr-defined]

    def test_arrows_move_as_section_b_says(self, plan: DiscPlan) -> None:
        main = buttons(plan, "Menu principal")
        label = {button.id: name for name, button in main.items()}  # type: ignore[attr-defined]

        def move(start: str, *keys: str) -> str:
            current = main[start]
            for key in keys:
                target = getattr(current.neighbors, key)  # type: ignore[attr-defined]
                if target is not None:
                    current = main[label[target]]
            return label[current.id]  # type: ignore[attr-defined]

        assert move("Lire le film", "down") == "Film en VO sous-titrée"  # B1
        assert move("Lire le film", "down", "down") == "Chapitres"
        assert move("Chapitres", "right") == "Langues (essais)"  # B2
        assert move("Langues (essais)", "up") == "Bonus sans sous-titres"  # B3
        assert move("Langues (essais)", "up", "up", "left") == "Lire le film"

    def test_the_chapter_menu(self, plan: DiscPlan) -> None:
        chapters = buttons(plan, "Chapitres")
        jumps = [
            (button.jump.kind, button.jump.chapter)  # type: ignore[attr-defined]
            for name, button in chapters.items()
            if name.startswith("Chapitre ")
        ]
        assert jumps == [(DestinationKind.CHAPTER, n) for n in (1, 2, 3, 4)]
        assert list(chapters)[:4] == [
            "Chapitre 1 · 0:00", "Chapitre 2 · 1:00", "Chapitre 3 · 2:00", "Chapitre 4 · 3:00",
        ]  # fmt: skip

    def test_a_stamp_marks_the_main_menu(self, sources: q.QualificationSources) -> None:
        def stamps(stamp: str) -> list[str]:
            project = q.build_project(sources, film_info=None, bonus_info=None, stamp=stamp)
            elements = project.menus[0].elements
            return [e.text for e in elements if isinstance(e, TextElement) and e.name == "repère"]

        assert stamps("") == []  # without a stamp, the menu stays the one of the first disc
        assert stamps("fabriqué le 03/12/2026 à 15:42") == ["fabriqué le 03/12/2026 à 15:42"]

    def test_the_known_behaviours_are_announced_by_the_plan_and_nothing_else(
        self, plan: DiscPlan
    ) -> None:
        codes = sorted(issue.code for issue in plan.warnings if issue.code.startswith("action."))
        assert codes == [
            "action.audio_clears_subtitles",  # "Film, audio 2 seul" (test E3)
            "action.subtitle_choice_reset",  # "Sous-titres FR, puis menu" (E1)
            "action.subtitle_choice_reset",  # "Sous-titres coupés, puis menu" (E2)
        ]


class TestGrid:
    def test_the_grid_has_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert text.index("<!-- grille -->") < text.index("<!-- /grille -->")

    def test_the_checklist_of_a_copied_bonus_follows_the_grid(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- copie -->"), text.index("<!-- /copie -->")
        assert text.index("<!-- /grille -->") < start < end
        block = text[start:end]
        assert "CHAPITRE 2 / 2" in block and q.clock(q.FULL.bonus_chapters[1]) in block

    def test_the_grid_names_every_button(self, plan: DiscPlan) -> None:
        text = GRID.read_text(encoding="utf-8")
        labels = [button.label for menu in plan.menus for button in menu.buttons]
        missing = [label for label in labels if label not in text and "Chapitre " not in label]
        assert missing == []

    def test_the_grid_gives_the_real_landmarks(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        for landmark in ("0:00, 1:00, 2:00, 3:00", "0:00 and 2:50", "4 min", "3 min 05"):
            assert landmark in text, landmark
        for tone in (q.FILM_FRENCH_TONE, q.FILM_ENGLISH_TONE, q.BONUS_TONE):
            assert f"{tone} Hz" in text
