"""Qualification disc: content that describes itself, project, and agreement with the checklist.

The checklist (``docs/QUALIFICATION.md``) states precise things — this button leads there, that
arrow selects this button, this subtitle appears at that time: these tests check that it is true.
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import DestinationKind, DiscPlan, SubtitleSource, compile_project
from bdstyler.core import effects
from bdstyler.core import qualification as q
from bdstyler.core.qualification_menu import EFFECTS_WORD
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    AudioStreamInfo,
    Button,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    ImageElement,
    MediaInfo,
    Menu,
    MenuElement,
    MenuMusic,
    Project,
    Rect,
    ScanType,
    ShapeElement,
    ShapeKind,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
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


def interlaced_analysis(sources: q.QualificationSources, seconds: int = 185) -> MediaInfo:
    """The analysis of the interlaced source that the tool makes: a movie coded with fields."""
    assert sources.interlaced is not None
    interlaced = video(seconds)
    interlaced.scan_type = ScanType.INTERLACED
    audio = [AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre")]
    return MediaInfo(
        path=sources.interlaced, duration_ms=seconds * 1000, video=interlaced, audio=audio
    )


def with_interlaced(
    sources: q.QualificationSources, *, music: MenuMusic | None = None, analysed: bool = True
) -> DiscPlan:
    """Plan of the disc that the tool makes with ``--interlaced`` (and ``--music``, if asked)."""
    film, bonus = analyses(sources)
    made = replace(sources, interlaced=sources.film.with_name("entrelace.mkv"))
    info = interlaced_analysis(made) if analysed else None
    project = q.build_project(
        made, film_info=film, bonus_info=bonus, music=music, interlaced_info=info
    )
    return compile_project(project)


@pytest.fixture
def interlaced_plan(sources: q.QualificationSources) -> DiscPlan:
    return with_interlaced(sources)


@pytest.fixture
def music_plan(sources: q.QualificationSources) -> DiscPlan:
    """Plan of the disc that the tool makes with ``--music``: its main menu plays a music."""
    film, bonus = analyses(sources)
    path = sources.film.with_name("musique.flac")
    path.write_bytes(b"fLaC")
    music = MenuMusic(path=path, duration_ms=q.FULL.music_seconds * 1000)
    project = q.build_project(sources, film_info=film, bonus_info=bonus, music=music)
    return compile_project(project)


def native_analysis(sources: q.QualificationSources, *, rate: FrameRate = FPS_25) -> MediaInfo:
    """The analysis of the interlaced source that ``--fields`` makes: 25 pictures a second of two
    fields, the top one first, in 4:2:0.
    """
    info = interlaced_analysis(sources)
    assert info.video is not None
    info.video.frame_rate = rate
    info.video.field_order = FieldOrder.TFF
    info.video.pixel_format = "yuv420p"
    return info


def with_native_fields(
    sources: q.QualificationSources, *, info: MediaInfo | None = None
) -> tuple[Project, DiscPlan]:
    """Project and plan of the disc that the tool makes with ``--fields``."""
    made = replace(sources, interlaced=sources.film.with_name("entrelace.mkv"))
    film, bonus = analyses(made)
    assert film.video is not None and bonus.video is not None
    film.video.frame_rate = bonus.video.frame_rate = FPS_25  # the media of the tool, at 25
    project = q.build_project(
        made,
        film_info=film,
        bonus_info=bonus,
        interlaced_info=info or native_analysis(made),
        native_fields=True,
    )
    return project, compile_project(project)


def buttons(plan: DiscPlan, menu: str) -> dict[str, object]:
    found = next(m for m in plan.menus if m.name == menu)
    return {button.label: button for button in found.buttons}


def decorated(element: MenuElement) -> bool:
    """Whether an element has one of the graphic effects: turned, a gradient, a shadow, an
    outline around its letters, or a picture that is not opaque.
    """
    if isinstance(element, ShapeElement):
        return bool(element.rotation) or element.gradient or element.shadow
    if isinstance(element, TextElement):
        return element.outline_width > 0 or element.shadow
    return isinstance(element, ImageElement) and element.opacity < 100


def drawn(element: MenuElement) -> Rect:
    """The part of the menu that an element may draw on: its box and what its effects add."""
    left, top, right, bottom = effects.reach(element)
    rect = element.rect
    return Rect(rect.x - left, rect.y - top, rect.width + left + right, rect.height + top + bottom)


def named(menu: Menu, name: str) -> MenuElement:
    (found,) = [element for element in menu.elements if element.name == name]
    return found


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

    def test_the_usual_disc_has_the_usual_look_of_its_subtitles(
        self, sources: q.QualificationSources
    ) -> None:
        """Without ``--subtitle-look`` (1.5.0): the box, the outline, the margin, the font and the
        look of each track are those of every earlier disc, and the plan has nothing to say of them.
        """
        film, bonus = analyses(sources)
        usual = q.build_project(sources, film_info=film, bonus_info=bonus)
        asked = q.build_project(sources, film_info=film, bonus_info=bonus, subtitle_look=None)
        for project in (usual, asked):
            disc = project.disc
            assert (disc.subtitle_box, disc.subtitle_outline, disc.subtitle_margin) == (
                False, SubtitleOutline.NORMAL, SubtitleMargin.NORMAL,
            )  # fmt: skip
            assert (disc.subtitle_size, disc.subtitle_color, disc.subtitle_font) == (
                SubtitleSize.NORMAL, SubtitleColor.WHITE, "",
            )  # fmt: skip
            tracks = [track for title in project.titles for track in title.subtitle_tracks]
            assert [(track.color, track.size) for track in tracks] == [(None, None)] * 5
            codes = {warning.code for warning in compile_project(project).warnings}
            assert not {"disc.subtitle_box_experimental", "title.subtitle_look_ignored"} & codes
        assert usual.disc == asked.disc

    def test_the_usual_disc_has_no_picture_subtitle_track_and_converts_nothing(
        self, sources: q.QualificationSources
    ) -> None:
        """Without ``--bitmap-subtitles`` (1.5.0): the movie has its three subtitle tracks and no
        picture track, and the plan has no conversion to announce."""
        film, bonus = analyses(sources)
        usual = q.build_project(sources, film_info=film, bonus_info=bonus)
        asked = q.build_project(sources, film_info=film, bonus_info=bonus, bitmap_subtitles=False)
        for project in (usual, asked):
            assert len(project.titles[0].subtitle_tracks) == 3
            plan = compile_project(project)
            kinds = {track.source for title in plan.titles for track in title.subtitles}
            assert SubtitleSource.BITMAP not in kinds
            assert "title.subtitle_converted_experimental" not in {w.code for w in plan.warnings}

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

    def test_the_main_menu_alone_shows_the_graphic_effects(
        self, sources: q.QualificationSources
    ) -> None:
        project = q.build_project(sources, film_info=None, bonus_info=None)
        main, *others = project.menus
        assert [e.name for e in main.elements if decorated(e)] == ["étoile", "effets"]
        assert [e.name for menu in others for e in menu.elements if decorated(e)] == []
        star, word = named(main, "étoile"), named(main, "effets")
        assert isinstance(star, ShapeElement) and isinstance(word, TextElement)
        # A4: a turned star, a gradient that has two colors, a shadow that is blurred and shows
        assert (star.shape, star.rotation) == (ShapeKind.STAR, 15)
        assert star.gradient and star.fill != star.gradient_color
        assert star.shadow and star.shadow_blur > 0
        assert (star.shadow_dx, star.shadow_dy) != (0, 0)
        # … and a word with an outline, which is not the stamp
        assert (word.text, word.outline_width > 0) == (EFFECTS_WORD, True)
        assert not star.stroke_width and not word.shadow  # one effect to judge at a time
        assert effects.has_underlay(star) and effects.has_underlay(word)  # in colors that show

    def test_the_graphic_effects_cover_nothing_else_of_the_main_menu(
        self, sources: q.QualificationSources
    ) -> None:
        stamp = "fabriqué le 03/12/2026 à 15:42"
        project = q.build_project(sources, film_info=None, bonus_info=None, stamp=stamp)
        main = project.menus[0]
        star, word = named(main, "étoile"), named(main, "effets")
        assert drawn(star) != star.rect and drawn(word) != word.rect  # the shadow, the outline
        assert not drawn(star).intersects(drawn(word))
        others = [e for e in main.elements if e is not star and e is not word]
        assert sum(isinstance(e, Button) for e in others) == 6
        assert {e.name for e in others} >= {"bandeau", "titre", "aide", "repère"}
        for decoration in (star, word):
            assert main.bounds.contains(drawn(decoration))  # nothing of it is cut by the frame
            assert [e.name for e in others if drawn(decoration).intersects(e.rect)] == []

    def test_the_known_behaviours_are_announced_by_the_plan_and_nothing_else(
        self, plan: DiscPlan
    ) -> None:
        codes = sorted(issue.code for issue in plan.warnings if issue.code.startswith("action."))
        assert codes == ["action.audio_clears_subtitles"]  # "Film, audio 2 seul" (test E3)


class TestMusic:
    """The disc made with ``--music``: the same disc, its main menu playing a music."""

    def test_the_music_is_three_notes_and_a_silence(self) -> None:
        assert (q.FULL.music_seconds, q.QUICK.music_seconds) == (20, 4)
        tones = {q.FILM_FRENCH_TONE, q.FILM_ENGLISH_TONE, q.BONUS_TONE, q.INTERLACED_TONE}
        assert len(tones) == 4  # each title has a tone of its own
        assert list(q.MUSIC_NOTES) == sorted(q.MUSIC_NOTES)  # rising
        assert tones.isdisjoint(q.MUSIC_NOTES)  # never taken for the sound of a title

    def test_the_main_menu_alone_plays_it(self, plan: DiscPlan, music_plan: DiscPlan) -> None:
        assert [menu.music for menu in plan.menus] == [None, None, None]
        played = [(menu.name, menu.music, menu.music_s) for menu in music_plan.menus]
        (music,) = [path for _, path, _ in played if path is not None]
        assert music.name == "musique.flac"
        assert played == [
            ("Menu principal", music, 20.0),
            ("Chapitres", None, None),
            ("Langues (essais)", None, None),
        ]

    def test_one_more_button_chooses_a_track_before_the_music(
        self, plan: DiscPlan, music_plan: DiscPlan
    ) -> None:
        before, after = buttons(plan, "Langues (essais)"), buttons(music_plan, "Langues (essais)")
        assert list(after) == [*before, q.AUDIO_THEN_MENU]  # the buttons of before, where they were
        added = after[q.AUDIO_THEN_MENU]
        assert (added.audio, added.subtitle) == (2, None)  # type: ignore[attr-defined]
        assert (added.jump.kind, added.jump.number) == (  # type: ignore[attr-defined]
            DestinationKind.MENU,
            1,
        )
        assert list(buttons(music_plan, "Menu principal")) == list(buttons(plan, "Menu principal"))
        assert list(buttons(music_plan, "Chapitres")) == list(buttons(plan, "Chapitres"))

    def test_the_plan_warns_as_for_any_project_with_a_music(
        self, plan: DiscPlan, music_plan: DiscPlan
    ) -> None:
        assert not [issue for issue in plan.warnings if issue.code.startswith("menu.music")]
        notes = {issue.code: issue.message for issue in music_plan.warnings}
        assert "menu.music_experimental" in notes
        codes = sorted(i.code for i in music_plan.warnings if i.code.startswith("action."))
        assert codes == [
            "action.audio_clears_subtitles",  # "Film, audio 2 seul" (test E3)
            "action.audio_clears_subtitles",  # "Audio 2, puis menu" (H7)
        ]


class TestInterlacedSource:
    """The disc made with ``--interlaced``: a third title, coded with fields, that the plan
    deinterlaces, and the button that plays it.
    """

    def test_a_disc_without_it_stays_what_it_was(self, plan: DiscPlan) -> None:
        assert [title.name for title in plan.titles] == [q.FILM_NAME, q.BONUS_NAME]
        assert list(buttons(plan, "Langues (essais)")) == [
            "Sous-titres FR, puis menu",
            "Sous-titres coupés, puis menu",
            "Film, audio 2 seul",
            "Retour au menu",
        ]
        assert not any(title.deinterlace for title in plan.titles)
        assert not [i for i in plan.warnings if i.code.startswith("title.interlaced")]

    def test_the_third_title_is_deinterlaced_by_default(self, interlaced_plan: DiscPlan) -> None:
        assert [title.name for title in interlaced_plan.titles] == [
            q.FILM_NAME,
            q.BONUS_NAME,
            q.INTERLACED_NAME,
        ]
        film, bonus, interlaced = interlaced_plan.titles
        assert (interlaced.deinterlace, interlaced.copy_video) == (True, False)
        assert not film.deinterlace and not bonus.deinterlace
        (note,) = [w for w in interlaced_plan.warnings if w.code == "title.deinterlaced"]
        assert note.message.startswith(f"« {q.INTERLACED_NAME} » : source entrelacée")
        # the source runs at the rate of the disc: nothing to convert
        assert not [w for w in interlaced_plan.warnings if w.code == "title.frame_rate_resampled"]

    def test_the_choice_of_the_title_is_the_default_one(
        self, sources: q.QualificationSources
    ) -> None:
        made = replace(sources, interlaced=sources.film.with_name("entrelace.mkv"))
        project = q.build_project(
            made, film_info=None, bonus_info=None, interlaced_info=interlaced_analysis(made)
        )
        assert [title.deinterlace for title in project.titles] == [Deinterlace.AUTO] * 3
        assert project.titles[2].chapters == []  # the picture shows the time only

    def test_the_title_goes_back_to_the_language_menu(self, interlaced_plan: DiscPlan) -> None:
        languages = next(m for m in interlaced_plan.menus if m.name == "Langues (essais)")
        end = interlaced_plan.titles[2].end
        assert (end.kind, end.number) == (DestinationKind.MENU, languages.number)

    def test_its_button_is_the_last_of_the_language_menu_and_plays_it(
        self, interlaced_plan: DiscPlan
    ) -> None:
        found = buttons(interlaced_plan, "Langues (essais)")
        assert list(found) == [
            "Sous-titres FR, puis menu",
            "Sous-titres coupés, puis menu",
            "Film, audio 2 seul",
            "Retour au menu",
            q.INTERLACED_NAME,
        ]
        jump = found[q.INTERLACED_NAME].jump  # type: ignore[attr-defined]
        assert (jump.kind, jump.number) == (DestinationKind.TITLE, 3)

    def test_the_other_menus_are_untouched(self, plan: DiscPlan, interlaced_plan: DiscPlan) -> None:
        for name in ("Menu principal", "Chapitres"):
            assert list(buttons(interlaced_plan, name)) == list(buttons(plan, name))

    def test_the_menu_holds_six_buttons_with_the_music(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        found = list(buttons(with_interlaced(sources, music=music), "Langues (essais)"))
        assert found[-2:] == [q.AUDIO_THEN_MENU, q.INTERLACED_NAME] and len(found) == 6

    def test_a_title_that_is_not_analysed_is_still_built(
        self, sources: q.QualificationSources
    ) -> None:
        plan = with_interlaced(sources, analysed=False)
        assert [title.name for title in plan.titles][-1] == q.INTERLACED_NAME
        assert not plan.titles[2].deinterlace  # nothing says that it is interlaced

    def test_its_length_is_one_a_libbluray_lists_in_the_full_version(self) -> None:
        assert q.FULL.interlaced_seconds >= 180 > q.QUICK.interlaced_seconds


class TestNativeFields:
    """The disc made with ``--fields``: the same third title, whose fields are kept and written
    as 1080i, on a disc at 25 frames per second.
    """

    def test_the_disc_runs_at_25_and_the_third_title_asks_for_its_fields(
        self, sources: q.QualificationSources
    ) -> None:
        project, _ = with_native_fields(sources)
        assert project.disc.frame_rate == FPS_25
        assert [title.deinterlace for title in project.titles] == [
            Deinterlace.AUTO,
            Deinterlace.AUTO,
            Deinterlace.FIELDS,
        ]

    def test_the_other_discs_stay_at_23_976_and_never_ask_for_fields(
        self, sources: q.QualificationSources
    ) -> None:
        made = replace(sources, interlaced=sources.film.with_name("entrelace.mkv"))
        film, bonus = analyses(made)
        project = q.build_project(
            made, film_info=film, bonus_info=bonus, interlaced_info=interlaced_analysis(made)
        )
        assert project.disc.frame_rate == FPS_23_976
        assert Deinterlace.FIELDS not in {title.deinterlace for title in project.titles}

    def test_the_plan_keeps_the_fields_of_that_title_alone_and_says_it_is_experimental(
        self, sources: q.QualificationSources
    ) -> None:
        _, plan = with_native_fields(sources)
        interlaced = plan.titles[2]
        assert [t.field_coding for t in plan.titles] == [None, None, FieldOrder.TFF]
        assert (interlaced.deinterlace, interlaced.copy_video) == (False, False)
        (note,) = [w for w in plan.warnings if w.code == "title.fields_native"]
        assert note.message.startswith(f"« {q.INTERLACED_NAME} » : 1080i natif")
        assert "expérimental" in note.message
        assert "essayé en partie sur une seule platine" in note.message
        codes = {w.code for w in plan.warnings}
        assert not codes & {
            "title.deinterlaced",
            "title.interlaced_source",
            "title.fields_unavailable",
            "title.frame_rate_resampled",  # the three videos run at the rate of the disc
        }

    def test_the_menus_and_the_buttons_are_those_of_the_interlaced_disc(
        self, sources: q.QualificationSources, interlaced_plan: DiscPlan
    ) -> None:
        _, plan = with_native_fields(sources)
        for name in ("Menu principal", "Chapitres", "Langues (essais)"):
            assert list(buttons(plan, name)) == list(buttons(interlaced_plan, name))
        end = plan.titles[2].end
        languages = next(m for m in plan.menus if m.name == "Langues (essais)")
        assert (end.kind, end.number) == (DestinationKind.MENU, languages.number)

    @pytest.mark.parametrize("rate", [FPS_23_976, FrameRate(30000, 1001)])
    def test_a_source_that_does_not_run_at_25_is_not_kept_as_fields(
        self, sources: q.QualificationSources, rate: FrameRate
    ) -> None:
        # the media of the tool are at 25: anything else (an analysis read wrongly, a tool that
        # changed) is told by the plan, not written as a 1080i that the disc cannot hold
        made = replace(sources, interlaced=sources.film.with_name("entrelace.mkv"))
        _, plan = with_native_fields(sources, info=native_analysis(made, rate=rate))
        assert plan.titles[2].field_coding is None
        (note,) = [w for w in plan.warnings if w.code == "title.fields_unavailable"]
        assert f"source à {rate.label} i/s, le disque est à 25 i/s" in note.message

    def test_a_title_that_is_not_analysed_is_still_built_and_says_why_it_falls_back(
        self, sources: q.QualificationSources
    ) -> None:
        made = replace(sources, interlaced=sources.film.with_name("entrelace.mkv"))
        film, bonus = analyses(made)
        project = q.build_project(
            made, film_info=film, bonus_info=bonus, interlaced_info=None, native_fields=True
        )
        plan = compile_project(project)
        assert plan.titles[2].field_coding is None
        assert [w.code for w in plan.warnings if w.code.startswith("title.fields")] == [
            "title.fields_unavailable"
        ]

    def test_without_an_interlaced_source_there_is_nothing_to_keep(
        self, sources: q.QualificationSources
    ) -> None:
        film, bonus = analyses(sources)
        with pytest.raises(ValueError, match="native_fields needs an interlaced source"):
            q.build_project(sources, film_info=film, bonus_info=bonus, native_fields=True)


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

    def test_the_checklist_of_the_music_follows_the_others(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- musique -->"), text.index("<!-- /musique -->")
        assert text.index("<!-- /copie -->") < start < end
        block = text[start:end]
        assert f'"{q.AUDIO_THEN_MENU}"' in block and '"Film en VO sous-titrée"' in block
        assert [f"| H{k} |" in block for k in range(1, 8)] == [True] * 7
        low, middle, high = q.MUSIC_NOTES
        assert f"{low}, {middle} and {high} Hz" in text  # what the tool makes, as §1 says it
        assert f"{q.FULL.music_note} s each" in block
        assert f"every {q.FULL.music_seconds} s" in block

    def test_the_checklist_of_the_interlaced_source_follows_the_others(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- entrelace -->"), text.index("<!-- /entrelace -->")
        assert text.index("<!-- /musique -->") < start < end
        block = text[start:end]
        assert "interlaced source: no combing on motion" in block
        assert "not tried on a player yet" in block
        assert f'"{q.INTERLACED_NAME}"' in block and f"{q.INTERLACED_TONE} Hz" in block
        assert [f"| I{k} |" in block for k in range(1, 4)] == [True] * 3
        assert "`--interlaced`" in text.split("<!-- grille -->")[0]  # §1 says how it is built

    def test_the_checklist_of_the_1080i_title_follows_the_others(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- champs -->"), text.index("<!-- /champs -->")
        assert text.index("<!-- /entrelace -->") < start < end
        block = text[start:end]
        assert "1080i title plays, smooth motion, correct field order" in block
        assert "not tried on a player yet" in block and "experimental" in block
        assert f'"{q.INTERLACED_NAME}"' in block and f"{q.INTERLACED_TONE} Hz" in block
        assert "25 frames per second" in block
        assert [f"| J{k} |" in block for k in range(1, 5)] == [True] * 4
        intro = " ".join(text.split("<!-- grille -->")[0].split())
        assert "`--fields`" in intro and "at 25 frames per second" in intro  # §1 says how
        assert "advanced-guide/02-video-and-audio.md#interlaced-videos" in intro  # …and the recipe

    def test_the_grid_names_every_button(
        self, plan: DiscPlan, music_plan: DiscPlan, interlaced_plan: DiscPlan
    ) -> None:
        text = GRID.read_text(encoding="utf-8")
        every = (plan, music_plan, interlaced_plan)
        labels = [button.label for p in every for m in p.menus for button in m.buttons]
        missing = [label for label in labels if label not in text and "Chapitre " not in label]
        assert missing == []

    def test_the_grid_has_a_look_at_the_graphic_effects(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        block = text[text.index("<!-- grille -->") : text.index("<!-- /grille -->")]
        rows = [line for line in block.splitlines() if re.match(r"\| A\d+ \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == ["A1", "A2", "A3", "A4"]
        landmarks, row = block[: block.index("### A. ")], rows[-1]
        assert f'"{EFFECTS_WORD}"' in landmarks and f'"{EFFECTS_WORD}"' in row
        for looked_at in ("star", "gradient", "shadow", "outline"):
            assert looked_at in landmarks and looked_at in row, looked_at
        after = text[text.index("## 4. After the trials") : text.index("## 5. Results")]
        assert "**A4**" in after

    def test_the_grid_gives_the_real_landmarks(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        for landmark in ("0:00, 1:00, 2:00, 3:00", "0:00 and 2:50", "4 min", "3 min 05"):
            assert landmark in text, landmark
        for tone in (q.FILM_FRENCH_TONE, q.FILM_ENGLISH_TONE, q.BONUS_TONE):
            assert f"{tone} Hz" in text
