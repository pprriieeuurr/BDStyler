"""The standard pop-up menu of a title: what it offers, where its buttons are, and that the disc
does what they say.

What the buttons ask for is compared with the plan of the disc, not with the title: a track that is
not checked, or that the disc cannot take, has no number. Where they are is compared with the frame,
with the part of it that every television shows and with what one page of the format can hold. The
labels are measured with a real font, the one that the Android application bundles.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from itertools import combinations, pairwise, product
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.bdmv.plan import (
    MAX_AUDIO_TRACKS,
    DestinationKind,
    MenuPlan,
    TitlePlan,
    compile_project,
)
from bdstyler.bdmv.popup_stream import MAX_GROUPS, PopupButton, PopupPictures, page_of, parts_around
from bdstyler.core.languages import language_label
from bdstyler.core.palette import popup_accent
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.standard_popup import (
    MAX_CHAPTERS,
    popups_follow,
    remade_popups,
    standard_popup,
    standard_titles,
)
from bdstyler.core.templates import BLANK, Template, templates
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    Action,
    ActionKind,
    AudioMode,
    AudioStreamInfo,
    Button,
    Chapter,
    DiscType,
    Guide,
    GuideOrientation,
    Menu,
    MenuResolution,
    Project,
    Rect,
    ShapeElement,
    SubtitleTrack,
    TextElement,
    Title,
    VideoFormat,
    validate_project,
)
from bdstyler.raster.fonts import read_face

from .popup_support import contrast, disc_of, film, over, popup_on, without_identifiers

#: As many languages as a title can have tracks of one kind, each with a name of its own (the last
#: one is unknown).
LANGUAGES = (
    "fre", "eng", "ger", "spa", "ita", "por", "dut", "swe", "nor", "dan", "fin", "pol", "cze",
    "hun", "rum", "tur", "vie", "ind", "may", "ice", "est", "lav", "lit", "slo", "slv", "hrv",
    "cat", "baq", "ara", "jpn", "chi", "und",
)  # fmt: skip
#: The others that have a name.
MORE_LANGUAGES = (
    "alb", "arm", "bul", "geo", "gre", "heb", "hin", "kor", "mac", "per", "rus", "srp", "tha",
    "tib", "ukr", "wel",
)  # fmt: skip


def shortest(count: int) -> list[str]:
    """The languages with the shortest names: they make the lines with the most buttons."""
    names = {code: language_label(code) or "" for code in (*LANGUAGES[:-1], *MORE_LANGUAGES)}
    assert len(set(names.values())) == len(names)  # nothing is added to any of them
    return sorted(names, key=lambda code: len(names[code]))[:count]


def _every_forced(title: Title) -> Title:
    """``title``, all its subtitles forced."""
    for track in title.subtitle_tracks:
        track.forced = True
    return title


#: The titles that every rule below is checked on: nothing to choose, usual discs, then as much as
#: the format lets a title have (32 tracks of each kind), and more than a picture can show.
TITLES: dict[str, Callable[[], Title]] = {
    "nothing to choose": film,
    "two sounds": lambda: film([("fre", 6), ("eng", 2)]),
    "one subtitle track and two chapters": lambda: film(subtitles=("fre",), chapters=2),
    "a usual film": lambda: film(
        [("fre", 6), ("eng", 6), ("eng", 2)], ("fre", "fre", "eng", "ger", "und"), 24
    ),
    "sixty chapters": lambda: film(chapters=60),
    "a hundred chapters": lambda: film(chapters=100),
    "subtitles in every language": lambda: film(subtitles=LANGUAGES, chapters=60),
    "all that a title can have": lambda: film([(each, 6) for each in LANGUAGES], LANGUAGES, 60),
    "tracks that nothing tells apart": lambda: film([("und", 6)] * 32, ["und"] * 32, 60),
    "the longest names": lambda: _every_forced(film([("ind", 6)] * 32, ["ind"] * 32, 60)),
    "the most buttons": lambda: film([(each, 6) for each in shortest(30)], shortest(23), 60),
}
EVERY_TITLE = pytest.mark.parametrize("make", TITLES.values(), ids=TITLES.keys())
EVERY_FORMAT = pytest.mark.parametrize("video_format", VideoFormat, ids=lambda each: each.value)
EVERY_INTERFACE = pytest.mark.parametrize("code", i18n.available_languages())
#: Colors all over the range: whatever the main menu selects a button with is near one of them.
COLORS = [f"#{r}{g}{b}FF" for r, g, b in product(("00", "55", "AA", "FF"), repeat=3)]


def rows(popup: Menu) -> dict[str, list[Button]]:
    """The buttons of each row, by its caption ("" for the last one, which has none): those below a
    caption, down to the next one.
    """
    captions = sorted(
        ((each.rect.y, each.text) for each in popup.elements if isinstance(each, TextElement)),
        reverse=True,
    )
    last = max(button.rect.y for button in popup.buttons())
    found: dict[str, list[Button]] = {text: [] for _, text in reversed(captions)} | {"": []}
    for button in popup.buttons():
        above = (text for y, text in captions if y < button.rect.bottom)
        found["" if button.rect.y == last else next(above)].append(button)
    return found


def labels(buttons: Iterable[Button]) -> list[str]:
    return [button.label for button in buttons]


def asked(buttons: Iterable[Button]) -> list[tuple[str, int | None]]:
    """The label of each button with the number of the track that it chooses."""
    return [(button.label, button.actions[0].stream_number) for button in buttons]


def bar_of(popup: Menu) -> ShapeElement:
    (bar,) = (element for element in popup.elements if isinstance(element, ShapeElement))
    return bar


def on_the_disc(project: Project) -> tuple[TitlePlan, MenuPlan]:
    """The first movie of the disc, and its pop-up menu."""
    title = compile_project(project).titles[0]
    assert title.popup is not None
    return title, title.popup


class TestWhatItOffers:
    def test_nothing_to_choose_leaves_the_main_menu_and_the_way_out(self) -> None:
        popup = standard_popup(disc_of(title := film()), title)
        assert rows(popup) == {"": popup.buttons()}
        assert labels(popup.buttons()) == ["Menu principal", "Depuis le début", "Fermer"]
        assert [button.actions for button in popup.buttons()] == [
            [Action(kind=ActionKind.JUMP_MENU)],
            [Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
            [],  # every button closes the menu: this one does nothing else
        ]
        assert popup.default_button() is popup.buttons()[0]

    def test_a_disc_without_a_menu_has_no_way_to_it(self) -> None:
        project = disc_of(title := film([("fre", 6), ("eng", 2)]), menu=False)
        popup = popup_on(project, title)
        assert labels(rows(popup)[""]) == ["Depuis le début", "Fermer"]
        assert labels(popup.buttons()) == ["Français", "English", "Depuis le début", "Fermer"]
        assert validate_project(project) == []

    def test_its_buttons_have_no_name_but_their_label(self) -> None:
        """An element without a name is called by what it shows: once "Français" reads "VF", so do
        the lists and the messages. A name would go on saying "Français"."""
        title = film([("fre", 6), ("eng", 2)], ("fre",), 12)
        buttons = standard_popup(disc_of(title), title).buttons()
        assert len(buttons) == 19 and {button.name for button in buttons} == {""}

    def test_the_rows_in_their_order_with_their_captions(self) -> None:
        title = film([("fre", 6), ("eng", 2)], ("fre", "jpn"), 3)
        popup = standard_popup(disc_of(title), title)
        assert {caption: labels(found) for caption, found in rows(popup).items()} == {
            "Son": ["Français", "English"],
            "Sous-titres": ["Aucun", "Français", "Japonais"],
            "Chapitres": ["1", "2", "3"],
            "": ["Menu principal", "Depuis le début", "Fermer"],
        }
        assert list(rows(popup)) == ["Son", "Sous-titres", "Chapitres", ""]

    def test_one_sound_is_no_choice_but_one_subtitle_track_is(self) -> None:
        """Subtitles can be shown or not; a single sound is the one that is heard."""
        title = film([("fre", 6)], ("fre",))
        found = rows(standard_popup(disc_of(title), title))
        assert "Son" not in found
        assert asked(found["Sous-titres"]) == [("Aucun", None), ("Français", 1)]

    @pytest.mark.parametrize(
        ("chapters", "buttons"), [(0, 0), (1, 0), (2, 2), (60, 60), (100, MAX_CHAPTERS)]
    )
    def test_a_button_for_each_chapter_by_its_number(self, chapters: int, buttons: int) -> None:
        title = film(chapters=chapters)
        found = rows(standard_popup(disc_of(title), title)).get("Chapitres", [])
        assert len(found) == buttons
        for number, button in enumerate(found, 1):
            assert button.label == str(number)
            assert button.actions == [
                Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number)
            ]

    def test_the_chapters_are_those_of_the_title_even_when_the_first_is_not_the_start(
        self,
    ) -> None:
        """The disc adds a chapter at the start of a movie that has none there, and moves the
        numbers: the button "1" leads to the first chapter of the title all the same.
        """
        title = film(chapters=2)
        title.chapters = [Chapter(time_ms=60_000), Chapter(time_ms=90_000)]
        project = disc_of(title)
        popup_on(project, title)
        movie, popup = on_the_disc(project)
        jumps = {button.label: button.jump for button in popup.buttons}
        for label, second in (("1", 60.0), ("2", 90.0)):
            jump = jumps[label]
            assert jump is not None and jump.kind is DestinationKind.CHAPTER
            assert movie.chapters[jump.chapter - 1] == second

    def test_it_opens_on_its_first_button_one_key_away_from_the_main_menu(self) -> None:
        """A remote with a single key for both menus opens this one during a movie."""
        title = film([("fre", 6), ("eng", 2)], ("fre", "eng"), 24)
        popup = standard_popup(disc_of(title), title)
        first = popup.default_button()
        assert first is popup.buttons()[0] and first.label == "Français"
        above = popup.get_button(first.navigation.up)
        assert above is not None and above.label == "Menu principal"

    @EVERY_INTERFACE
    @pytest.mark.usefixtures("language")
    def test_its_words_are_those_of_the_interface(self, code: str) -> None:
        i18n.install(code)
        title = film([("fre", 6), ("eng", 2)], ("fre",), 2)
        found = labels(standard_popup(disc_of(title), title).buttons())
        texts = ("Aucun", "Menu principal", "Depuis le début", "Fermer")
        assert {i18n.tr(text) for text in texts} < set(found)
        assert found[0] == "Français"  # a language says its own name


class TestTheTracks:
    def test_the_numbers_are_those_of_the_disc_not_those_of_the_title(self) -> None:
        title = film([("fre", 6), ("eng", 6), ("ger", 6)], ("fre", "eng", "ger", "spa"))
        title.audio_tracks[0].enabled = False
        title.subtitle_tracks[1].enabled = title.subtitle_tracks[2].enabled = False
        found = rows(standard_popup(disc_of(title), title))
        assert asked(found["Son"]) == [("English", 1), ("Deutsch", 2)]
        assert asked(found["Sous-titres"]) == [("Aucun", None), ("Français", 1), ("Español", 2)]

    def test_the_order_is_that_of_the_disc(self) -> None:
        title = film([("fre", 6), ("eng", 6)], ("fre", "eng"))
        title.audio_tracks.reverse()
        title.subtitle_tracks.reverse()
        found = rows(standard_popup(disc_of(title), title))
        assert asked(found["Son"]) == [("English", 1), ("Français", 2)]
        assert asked(found["Sous-titres"])[1:] == [("English", 1), ("Français", 2)]

    def test_subtitles_that_the_disc_cannot_take_have_no_button_and_no_number(self) -> None:
        """The pictures of the subtitles of a video that is not 1920 x 1080 (a film without its
        black bars, a UHD one) are not burned: the file added by hand is the only track.
        """
        title = film(subtitles=("fre", "eng"))
        media = title.media
        assert media is not None and media.video is not None
        media.video.height = 800
        for stream in media.subtitles:
            stream.codec = "hdmv_pgs_subtitle"
        project = disc_of(title)
        assert "Sous-titres" not in rows(standard_popup(project, title))  # nothing to show
        title.subtitle_tracks.append(SubtitleTrack(path=Path("film.ger.srt"), language="ger"))
        found = rows(standard_popup(project, title))["Sous-titres"]
        assert asked(found) == [("Aucun", None), ("Deutsch", 1)]
        media.video.height = 1080  # now they fit the disc
        found = rows(standard_popup(project, title))["Sous-titres"]
        assert asked(found)[1:] == [("Français", 1), ("English", 2), ("Deutsch", 3)]
        # and those of a 1080 video do not fit a 720p one
        smaller = disc_of(title, VideoFormat.HD_720)
        assert asked(rows(standard_popup(smaller, title))["Sous-titres"])[1:] == [("Deutsch", 1)]

    def test_there_are_no_more_subtitle_buttons_than_tracks_on_the_disc(self) -> None:
        project = disc_of(title := film(subtitles=["dan"] * 40))
        popup_on(project, title)
        movie, popup = on_the_disc(project)
        numbers = [button.subtitle for button in popup.buttons if button.subtitle]
        assert numbers == list(range(1, len(movie.subtitles) + 1)) == list(range(1, 33))

    @EVERY_FORMAT
    @EVERY_TITLE
    def test_the_disc_plays_the_track_that_a_button_names(
        self, make: Callable[[], Title], video_format: VideoFormat
    ) -> None:
        project = disc_of(title := make(), video_format)
        popup_on(project, title)
        plan = compile_project(project)
        # nothing it asks for is missing: the only warning is that the function is experimental
        codes = {issue.code for issue in plan.warnings if issue.menu_id == title.popup.id}  # type: ignore[union-attr]
        assert codes == {"popup.experimental"}
        movie, popup = on_the_disc(project)
        seen = {"audio": 0, "subtitles": 0}
        for button in popup.buttons:
            for kind, number, tracks in (
                ("audio", button.audio, [track.language for track in movie.audio]),
                ("subtitles", button.subtitle, [track.language for track in movie.subtitles]),
            ):
                if number:
                    name = language_label(tracks[number - 1]) or f"Piste {number}"
                    assert re.match(re.escape(name) + r"(?!\d)", button.label), button.label
                    seen[kind] += 1
        assert seen["audio"] or len(movie.audio) == 1
        assert seen["subtitles"] or not movie.subtitles


class TestTheNamesOfTheTracks:
    def names(self, title: Title, row: str, **disc: bool) -> list[str]:
        project = disc_of(title)
        for setting, value in disc.items():
            setattr(project.disc, setting, value)
        found = labels(rows(standard_popup(project, title))[row])
        return found[1:] if row == "Sous-titres" else found

    def test_a_language_alone_is_only_its_name(self) -> None:
        title = _every_forced(film([("fre", 6), ("eng", 2)], ("fre", "zho", "ell")))
        assert self.names(title, "Son") == ["Français", "English"]
        assert self.names(title, "Sous-titres") == ["Français", "Chinois", "Grec"]

    def test_forced_subtitles_are_told_from_the_others_of_their_language(self) -> None:
        title = film(subtitles=("fre", "fre", "eng"))
        title.subtitle_tracks[0].forced = True
        assert self.names(title, "Sous-titres") == ["Français (forcés)", "Français", "English"]

    def test_the_forced_subtitles_of_a_track_that_is_copied_are_told_too(self) -> None:
        """A copied track keeps the flags of its own pictures: only its file says that they are
        forced, and the project cannot say otherwise.
        """
        title = film(subtitles=("fre", "fre"))
        assert title.media is not None
        for stream in title.media.subtitles:
            stream.codec = "hdmv_pgs_subtitle"
        title.media.subtitles[1].forced = True
        assert self.names(title, "Sous-titres") == ["Français", "Français (forcés)"]

    def test_the_project_has_the_last_word_on_a_track_that_is_drawn(self) -> None:
        title = film(subtitles=("fre", "fre"))
        assert title.media is not None
        title.media.subtitles[0].forced = True  # as the file says; then unchecked by hand
        assert [track.forced for track in title.subtitle_tracks] == [False, False]
        assert self.names(title, "Sous-titres") == ["Français (1)", "Français (2)"]

    def test_no_button_chooses_a_sound_beyond_what_a_title_holds(self) -> None:
        title = film([("fre", 6)] * (MAX_AUDIO_TRACKS + 2))
        buttons = rows(standard_popup(disc_of(title), title))["Son"]
        assert [number for _, number in asked(buttons)] == list(range(1, MAX_AUDIO_TRACKS + 1))

    def test_sounds_of_one_language_are_told_by_their_channels(self) -> None:
        title = film([("fre", 6), ("fre", 2), ("eng", 6)])
        assert self.names(title, "Son") == ["Français 5.1", "Français 2.0", "English"]

    def test_the_channels_are_those_of_the_disc_not_those_of_the_file(self) -> None:
        """A sound is converted to 5.1 at the most, and to stereo below 6 channels, unless the
        disc keeps it: the menu must not promise 7.1 where there is none.
        """
        title = film([("fre", 8), ("fre", 1), ("eng", 5)])
        assert title.media is not None
        for stream in title.media.audio:
            stream.codec, stream.bit_depth = "flac", 16
        assert self.names(title, "Son") == ["Français 5.1", "Français 2.0", "English"]
        title.audio_tracks[0].audio_mode = AudioMode.KEEP  # written as LPCM, with its 8 channels
        assert self.names(title, "Son") == ["Français 7.1", "Français 2.0", "English"]

    def test_a_compliant_track_is_copied_with_the_channels_it_has(self) -> None:
        title = film([("fre", 1), ("fre", 6)])
        assert self.names(title, "Son") == ["Français 1.0", "Français 5.1"]
        # unless the volume of the disc is set: it is encoded again then, in stereo
        names = self.names(title, "Son", normalize_loudness=True)
        assert names == ["Français 2.0", "Français 5.1"]

    def test_tracks_that_nothing_tells_apart_are_numbered(self) -> None:
        title = _every_forced(film([("fre", 6), ("fre", 6), ("fre", 2)], ("fre", "fre")))
        title.subtitle_tracks.append(SubtitleTrack(path=Path("film.srt"), language="fre"))
        assert self.names(title, "Son") == ["Français 5.1 (1)", "Français 5.1 (2)", "Français 2.0"]
        assert self.names(title, "Sous-titres") == [
            "Français (forcés) (1)",
            "Français (forcés) (2)",
            "Français",
        ]

    def test_an_unknown_language_is_the_number_of_its_track(self) -> None:
        title = film([("fre", 6), ("und", 6), ("qaa", 2)], ("und", "fre", ""))
        assert self.names(title, "Son") == ["Français", "Piste 2", "Piste 3"]
        assert self.names(title, "Sous-titres") == ["Piste 1", "Français", "Piste 3"]

    @EVERY_TITLE
    def test_no_two_buttons_of_a_row_say_the_same(self, make: Callable[[], Title]) -> None:
        for found in rows(standard_popup(disc_of(title := make()), title)).values():
            assert len(set(labels(found))) == len(found)

    def test_a_title_that_is_not_analysed_has_the_menu_of_what_is_known(self) -> None:
        """A title without its video yet, with a subtitle file: nothing else can be said of it."""
        title = Title(name="Film", chapters=[Chapter(time_ms=0), Chapter(time_ms=5000)])
        title.subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="eng"),  # of a file nobody has read
            SubtitleTrack(path=Path("film.fr.srt"), language="fre"),
        ]
        found = rows(standard_popup(disc_of(title), title))
        assert asked(found["Sous-titres"]) == [("Aucun", None), ("Français", 1)]
        assert labels(found["Chapitres"]) == ["1", "2"] and "Son" not in found


class TestWhereItIs:
    @EVERY_FORMAT
    @EVERY_TITLE
    def test_everything_is_in_the_part_of_the_picture_that_televisions_show(
        self, make: Callable[[], Title], video_format: VideoFormat
    ) -> None:
        project = disc_of(title := make(), video_format)
        popup = standard_popup(project, title)
        assert popup.resolution is video_format.menu_resolution
        width, height = popup.size
        # a television may hide 5 % of the picture at each edge
        shown = Rect(width // 20, height // 20, width * 9 // 10, height * 9 // 10)
        for element in popup.elements:
            assert shown.contains(element.rect), element.name
        bar = bar_of(popup).rect
        assert (bar.x, bar.right, bar.bottom) == (shown.x, shown.right, shown.bottom)
        assert all(bar.contains(element.rect) for element in popup.elements)

    @EVERY_FORMAT
    @EVERY_TITLE
    def test_no_two_buttons_overlap_and_no_caption_is_under_one(
        self, make: Callable[[], Title], video_format: VideoFormat
    ) -> None:
        project = disc_of(title := make(), video_format)
        popup = standard_popup(project, title)
        placed = [element for element in popup.elements if element is not bar_of(popup)]
        for one, other in combinations(placed, 2):
            assert not one.rect.intersects(other.rect), (one.name, other.name)

    @EVERY_FORMAT
    @EVERY_TITLE
    def test_the_arrows_reach_every_button_and_come_back(
        self, make: Callable[[], Title], video_format: VideoFormat
    ) -> None:
        project = disc_of(title := make(), video_format)
        popup = standard_popup(project, title)
        every = {button.id for button in popup.buttons()}
        first = popup.buttons()[0].id
        assert popup.default_button_id == first
        for button in popup.buttons():  # a button from which nothing leads anywhere is a trap
            popup.default_button_id = button.id
            reached = popup.reachable_buttons()
            assert reached == every if button.id == first else first in reached

    @EVERY_TITLE
    def test_the_arrows_go_where_they_point(self, make: Callable[[], Title]) -> None:
        popup = standard_popup(disc_of(title := make()), title)
        found = rows(popup)
        lines = sorted({button.rect.y for button in popup.buttons()})
        for button in popup.buttons():
            line = lines.index(button.rect.y)
            for key, step in (("up", -1), ("down", 1)):
                other = popup.get_button(getattr(button.navigation, key))
                if len(lines) == 1:
                    assert other is None
                else:  # from the first line to the last one, and back
                    assert other is not None
                    assert lines.index(other.rect.y) == (line + step) % len(lines)
        for row in found.values():  # left and right go through a row, and stop at its ends
            assert row[0].navigation.left is None and row[-1].navigation.right is None
            for one, other in pairwise(row):
                assert (one.navigation.right, other.navigation.left) == (other.id, one.id)
                assert (one.rect.y, one.rect.x) < (other.rect.y, other.rect.x)

    @EVERY_FORMAT
    @EVERY_TITLE
    def test_the_checks_of_a_project_have_nothing_to_say(
        self, make: Callable[[], Title], video_format: VideoFormat
    ) -> None:
        project = disc_of(title := make(), video_format)
        before = validate_project(project)
        popup_on(project, title)
        assert validate_project(project) == before == []

    @EVERY_INTERFACE
    @EVERY_FORMAT
    @pytest.mark.usefixtures("language")
    def test_each_label_and_each_caption_fits_on_a_line(
        self, video_format: VideoFormat, code: str, bundled_fonts: Path
    ) -> None:
        """A label wider than its button would be cut in two lines, or lose its end."""
        face = read_face(bundled_fonts)
        i18n.install(code)
        for make in TITLES.values():
            popup = standard_popup(disc_of(title := make(), video_format), title)
            for button in popup.buttons():
                letters = face.place(button.label, button.font.size)[1]
                assert letters <= button.rect.width - 2 * 8, button.label
                line = face.ascent(button.font.size) + face.descent(button.font.size)
                assert line <= button.rect.height - 2 * 4
            for element in popup.elements:
                if isinstance(element, TextElement):
                    assert face.place(element.text, element.font.size)[1] <= element.rect.width


class TestAMenuThatWouldBeTooHigh:
    def test_the_videos_give_their_place_before_the_tracks(self) -> None:
        project = disc_of(film([("fre", 6)], LANGUAGES))
        for number in range(20):
            extra = film()
            extra.name = f"Une longue vidéo de vacances {number}"
            project.add_title(extra)
        found = rows(standard_popup(project, project.titles[0]))
        assert len(found["Sous-titres"]) == len(LANGUAGES) + 1  # every track, and "Aucun"
        assert 0 < len(found["Vidéos"]) < 20

    def test_the_chapters_give_their_place_first(self) -> None:
        """The keys of the remote go through the chapters: the tracks keep their buttons."""
        title = film([(each, 6) for each in LANGUAGES[:12]], LANGUAGES, 60)
        found = rows(standard_popup(disc_of(title), title))
        assert len(found["Son"]) == 12 and len(found["Sous-titres"]) == 1 + 32
        chapters = labels(found["Chapitres"])
        assert 1 < len(chapters) < 60  # the first ones, a full line of them at least
        assert chapters == [str(number) for number in range(1, len(chapters) + 1)]
        assert labels(found[""]) == ["Menu principal", "Depuis le début", "Fermer"]

    def test_then_the_last_tracks_of_the_longest_row(self) -> None:
        title = _every_forced(film([("ind", 6), ("eng", 2)], ["ind"] * 32, 60))
        found = rows(standard_popup(disc_of(title), title))
        assert asked(found["Son"]) == [("Bahasa Indonesia", 1), ("English", 2)]
        numbers = [number for _, number in asked(found["Sous-titres"])]
        assert numbers[0] is None and 16 < len(numbers) < 33
        assert numbers[1:] == list(range(1, len(numbers)))  # the first ones, none left out
        assert len(found["Chapitres"]) > 1 and len(found[""]) == 3

    def test_a_disc_that_fits_loses_nothing(self) -> None:
        title = film([("fre", 6), ("eng", 6)], LANGUAGES, 60)
        found = rows(standard_popup(disc_of(title), title))
        assert [len(row) for row in found.values()] == [2, 33, 60, 3]

    @EVERY_FORMAT
    @pytest.mark.parametrize("name", ["all that a title can have", "the most buttons"])
    def test_a_page_of_the_format_can_hold_it(self, name: str, video_format: VideoFormat) -> None:
        """The bar is cut around the buttons, and each piece counts as one of the 255 that a page
        can have; all the pictures stay in the memory of the player, which is limited too.
        """
        project = disc_of(title := TITLES[name](), video_format)
        popup = standard_popup(project, title)
        buttons = popup.buttons()
        rects = [button.rect for button in buttons]
        parts = parts_around(_bar_alone(popup, rects), popup.size, rects)
        assert len(buttons) + len(parts) <= MAX_GROUPS
        flat = [
            PopupButton(
                id=button.id,
                rect=button.rect,
                normal=b"\x40\x40\x40\xff" * (button.rect.width * button.rect.height),
                selected=b"\x25\x63\xeb\xff" * (button.rect.width * button.rect.height),
                activated=b"\xff\xff\xff\xff" * (button.rect.width * button.rect.height),
            )
            for button in buttons
        ]
        page_of(PopupPictures(popup.size, buttons[0].id, tuple(flat), tuple(parts)))


def _bar_alone(popup: Menu, holes: Sequence[Rect]) -> bytes:
    """The picture of the bar as large as the frame, with a hole at each button."""
    width, height = popup.size
    bar = bar_of(popup).rect
    lines = []
    for y in range(height):
        line = bytearray(4 * width)
        if bar.y <= y < bar.bottom:
            line[4 * bar.x : 4 * bar.right] = b"\x0b\x12\x20\xd9" * bar.width
            for hole in holes:
                if hole.y <= y < hole.bottom:
                    line[4 * hole.x : 4 * hole.right] = bytes(4 * hole.width)
        lines.append(bytes(line))
    return b"".join(lines)


class TestHowItLooks:
    @pytest.mark.parametrize(
        ("template", "variant"),
        [
            (template, variant.key)
            for template in templates()
            if template.key != BLANK
            for variant in template.variants
        ],
        ids=lambda each: each.key if isinstance(each, Template) else each,
    )
    def test_its_texts_are_read_whatever_the_template_and_the_movie(
        self, template: Template, variant: str
    ) -> None:
        project = template.build(variant)
        popup = standard_popup(project, project.titles[0])
        _check_readable(popup, popup_accent(project))

    def test_and_on_a_disc_without_a_menu(self) -> None:
        project = disc_of(title := film(), menu=False)
        _check_readable(standard_popup(project, title), popup_accent(project))

    @pytest.mark.parametrize("color", COLORS)
    def test_the_selected_button_is_read_in_any_color(self, color: str) -> None:
        """The main menu may have been painted by hand."""
        project = disc_of(title := film())
        project.menus[0].buttons()[0].style.selected.fill = color
        popup = standard_popup(project, title)
        _check_readable(popup, popup_accent(project), least=4.3)

    def test_the_buttons_share_nothing_that_can_be_edited(self) -> None:
        title = film([("fre", 6), ("eng", 6)], ("fre",), 3)
        popup = standard_popup(disc_of(title), title)
        one, *others = popup.buttons()
        before = copy.deepcopy(others)
        one.style.selected.fill = one.style.normal.text_color = "#FF00FFFF"
        one.style.corner_radius = one.font.size = 12
        one.actions[0].stream_number = 7
        one.navigation.down = None
        assert others == before


def _check_readable(popup: Menu, accent: str, least: float = 4.45) -> None:
    """Every text of ``popup`` contrasts enough with what is under it, over a black movie and over
    a white one: 4.5 to 1 is what the W3C asks of a text (to a rounding: the accents are the
    templates').
    """
    bar = bar_of(popup)
    for movie in ("#000000FF", "#808080FF", "#FFFFFFFF"):
        ground = over(bar.fill, movie)
        for element in popup.elements:
            if isinstance(element, TextElement):
                assert contrast(element.color, ground) >= least, element.text
        for button in popup.buttons():
            style = button.style
            assert (style.selected.fill, style.selected.border_width > 0) == (accent, True)
            for state in (style.normal, style.selected, style.activated):
                assert contrast(state.text_color, over(state.fill, ground)) >= least, button.label
            # the button selected is seen at once: by its border at least, if not by its color
            assert contrast(style.selected.border_color, ground) >= 4.5
            assert style.selected.border_color != style.normal.border_color


class TestMakingIt:
    @EVERY_FORMAT
    @EVERY_TITLE
    def test_nothing_of_the_project_is_changed(
        self, make: Callable[[], Title], video_format: VideoFormat
    ) -> None:
        project = disc_of(title := make(), video_format)
        before = copy.deepcopy(project)
        standard_popup(project, title)
        assert project == before

    @EVERY_FORMAT
    def test_making_it_again_gives_the_same_menu_with_other_identifiers(
        self, video_format: VideoFormat
    ) -> None:
        project = disc_of(title := TITLES["a usual film"](), video_format)
        first = popup_on(project, title)
        # the menu that the title has now changes nothing of the next one
        first.buttons()[0].label = "Autre"
        first.elements.pop()
        again, last = standard_popup(project, title), standard_popup(project, title)
        assert without_identifiers(again) == without_identifiers(last)
        assert not {each.id for each in again.elements} & {each.id for each in last.elements}
        assert again.id != last.id
        assert without_identifiers(again) != without_identifiers(first)

    def test_it_is_saved_and_read_again_as_it_is(self) -> None:
        project = disc_of(title := TITLES["a usual film"]())
        popup_on(project, title)
        read = project_from_dict(project_to_dict(project))
        assert read.titles[0].popup == title.popup

    def test_it_can_be_edited_like_any_menu(self) -> None:
        """What is not a button is locked, and has a name: a click in the editor takes a button,
        not the bar."""
        popup = standard_popup(disc_of(title := TITLES["a usual film"]()), title)
        assert popup.resolution is MenuResolution.HD_1080
        for element in popup.elements:
            assert element.locked is not isinstance(element, Button)
            assert bool(element.name) is element.locked
            assert element.visible
        assert popup.elements[0] is bar_of(popup)  # under everything


class TestOpening:
    def test_with_only_the_videos_to_choose_it_opens_on_the_main_menu(self) -> None:
        project = disc_of(film())
        extra = film()
        extra.name = "Bonus"
        project.add_title(extra)
        popup = standard_popup(project, project.titles[0])
        assert list(rows(popup)) == ["Vidéos", ""]
        opened = popup.get_button(popup.default_button_id or "")
        assert opened is not None and opened.label == "Menu principal"


class TestKeptUpToDate:
    """A pop-up menu that nobody has edited follows its title and the other videos of the disc."""

    def disc(self) -> Project:
        """A film and a bonus on a disc with a main menu, each with its standard pop-up menu."""
        project = disc_of(film([("fre", 6), ("eng", 2)], ("fre",), 3))
        bonus = film()
        bonus.name = "Bonus"
        project.add_title(bonus)
        for title in project.titles:
            popup_on(project, title)
        return project

    def videos(self, popup: Menu) -> list[str]:
        return labels(rows(popup).get("Vidéos", []))

    def test_a_menu_made_as_it_is_counts_as_standard_whatever_its_identifiers(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        assert set(standard_titles(project)) == {film_.id, bonus.id}
        for button in film_.popup.buttons():  # type: ignore[union-attr]
            button.id = button.id[::-1]
        assert film_.id not in standard_titles(project)  # the neighbors name the old ones
        popup_on(project, film_)
        assert set(standard_titles(project)) == {film_.id, bonus.id}

    def test_a_title_without_a_menu_is_not_standard(self) -> None:
        project = self.disc()
        project.titles[1].popup = None
        assert set(standard_titles(project)) == {project.titles[0].id}

    def test_an_edited_menu_is_left_to_its_author(self) -> None:
        project = self.disc()
        film_ = project.titles[0]
        edited = film_.popup
        assert edited is not None
        edited.buttons()[0].label = "VF"
        before = copy.deepcopy(edited)
        assert film_.id not in standard_titles(project)
        with popups_follow(project):
            film_.name = "Nouveau nom"
        assert film_.popup == before

    def test_it_follows_the_name_of_a_video_of_the_disc(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        menu_id = film_.popup.id  # type: ignore[union-attr]
        assert self.videos(film_.popup) == ["Bonus"]  # type: ignore[arg-type]
        with popups_follow(project):
            bonus.name = "Making of"
        assert film_.popup is not None and film_.popup.id == menu_id
        assert self.videos(film_.popup) == ["Making of"]
        assert set(standard_titles(project)) == {film_.id, bonus.id}

    def test_it_follows_the_tracks_and_the_chapters(self) -> None:
        project = self.disc()
        film_ = project.titles[0]
        with popups_follow(project):
            film_.audio_tracks[1].enabled = False
            del film_.chapters[1:]
        popup = film_.popup
        assert popup is not None
        found = rows(popup)
        assert "Son" not in found and "Chapitres" not in found
        assert labels(found[""]) == ["Menu principal", "Depuis le début", "Fermer"]

    def test_it_follows_the_chapters_alone(self) -> None:
        project = self.disc()
        film_ = project.titles[0]
        with popups_follow(project):
            film_.chapters.append(Chapter(time_ms=200_000))
        assert film_.popup is not None
        assert labels(rows(film_.popup)["Chapitres"]) == ["1", "2", "3", "4"]

    def test_long_names_are_cut_and_equal_ones_numbered(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        bonus.name = "Making of " * 8
        other = film()
        other.name = bonus.name
        project.add_title(other)
        first, second = self.videos(popup_on(project, film_))
        assert len(first) < len(bonus.name) and first.endswith("\u2026 (1)")
        assert second == first.removesuffix("(1)") + "(2)"
        bonus.name = other.name = "Bonus"
        assert self.videos(popup_on(project, film_)) == ["Bonus (1)", "Bonus (2)"]

    def test_each_button_keeps_its_own_colors(self) -> None:
        project = self.disc()
        film_ = project.titles[0]

        def what(button: Button) -> tuple[object, ...]:
            return tuple(
                (a.kind, a.title_id, a.chapter_number, a.stream_number) for a in button.actions
            )

        def painted(popup: Menu) -> dict[tuple[object, ...], list[str]]:
            return {
                what(button): [
                    color
                    for state in (
                        button.style.normal,
                        button.style.selected,
                        button.style.activated,
                    )
                    for color in (state.fill, state.border_color, state.text_color)
                ]
                for button in popup.buttons()
            }

        assert film_.popup is not None
        for number, button in enumerate(film_.popup.buttons()):
            states = (button.style.normal, button.style.selected, button.style.activated)
            for at, state in enumerate(states):
                state.fill = state.border_color = state.text_color = f"#{number:02X}{at:02X}00FF"
        before = painted(film_.popup)
        with popups_follow(project):
            extra = film()
            extra.name = "Coulisses"
            project.add_title(extra)
        assert film_.popup is not None and self.videos(film_.popup) == ["Bonus", "Coulisses"]
        after = painted(film_.popup)
        assert {key: after[key] for key in before} == before

    def test_it_follows_the_leveling_of_the_sound_and_a_new_analysis(self) -> None:
        project = disc_of(film([("fre", 6), ("fre", 1)]))  # leveled, the mono is made stereo
        (film_,) = project.titles
        popup_on(project, film_)
        for change in (
            lambda: setattr(project.disc, "normalize_loudness", True),
            lambda: setattr(film_, "media", film([("fre", 6), ("fre", 6)]).media),
        ):
            assert film_.popup is not None
            before = labels(rows(film_.popup)["Son"])
            with popups_follow(project):
                change()
            assert labels(rows(film_.popup)["Son"]) != before
            assert set(standard_titles(project)) == {film_.id}

    def test_a_video_that_arrives_or_leaves(self) -> None:
        project = self.disc()
        film_ = project.titles[0]
        with popups_follow(project):
            extra = film()
            extra.name = "Coulisses"
            project.add_title(extra)
        assert self.videos(film_.popup) == ["Bonus", "Coulisses"]  # type: ignore[arg-type]
        with popups_follow(project):
            del project.titles[1]
        assert self.videos(film_.popup) == ["Coulisses"]  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        "formats",
        [
            (VideoFormat.HD_720, VideoFormat.HD_1080),  # there and back: some edges move by a pixel
            (VideoFormat.HD_720,),
        ],
    )
    def test_it_still_follows_once_the_disc_has_changed_its_format(
        self, formats: tuple[VideoFormat, ...]
    ) -> None:
        project = self.disc()
        film_, bonus = project.titles
        for video_format in formats:
            apply_video_format(project, video_format)
        assert set(standard_titles(project)) == {film_.id, bonus.id}
        with popups_follow(project):
            bonus.name = "Making of"
        popup = film_.popup
        assert popup is not None and self.videos(popup) == ["Making of"]
        assert without_identifiers(popup) == without_identifiers(standard_popup(project, film_))

    def test_a_menu_that_was_edited_stays_edited_after_a_change_of_format(self) -> None:
        project = self.disc()
        film_ = project.titles[0]
        popup = film_.popup
        assert popup is not None
        popup.buttons()[0].rect = replace(popup.buttons()[0].rect, x=popup.buttons()[0].rect.x + 4)
        apply_video_format(project, VideoFormat.HD_720)
        apply_video_format(project, VideoFormat.HD_1080)
        assert film_.id not in standard_titles(project)

    def test_colors_changed_by_hand_stay(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        popup = film_.popup
        assert popup is not None
        bar_of(popup).fill = "#123456CC"
        for button in popup.buttons():
            button.style.selected.fill = "#FF0000FF"
        assert film_.id in standard_titles(project)  # colors are not what makes a menu standard
        with popups_follow(project):
            bonus.name = "Making of"
        popup = film_.popup
        assert popup is not None and self.videos(popup) == ["Making of"]
        assert bar_of(popup).fill == "#123456CC"
        assert {button.style.selected.fill for button in popup.buttons()} == {"#FF0000FF"}

    def test_the_outline_and_the_shadow_of_the_labels_stay(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        popup = film_.popup
        assert popup is not None
        for number, button in enumerate(popup.buttons()):
            button.style = replace(
                button.style,
                text_outline_width=2,
                text_outline_color=f"#{number:02X}0000FF",
                text_shadow=True,
                text_shadow_color="#00FF0080",
                text_shadow_dx=-3,
                text_shadow_dy=5,
                text_shadow_blur=1,
            )
        assert film_.id in standard_titles(project)  # as colors, they leave it standard

        def effects(popup: Menu) -> dict[str, tuple[object, ...]]:
            return {
                button.label: (
                    button.style.text_outline_width,
                    button.style.text_outline_color,
                    button.style.text_shadow,
                    button.style.text_shadow_color,
                    button.style.text_shadow_dx,
                    button.style.text_shadow_dy,
                    button.style.text_shadow_blur,
                )
                for button in popup.buttons()
            }

        before = effects(popup)
        with popups_follow(project):
            bonus.name = "Making of"
        popup = film_.popup
        assert popup is not None and self.videos(popup) == ["Making of"]
        after = effects(popup)
        assert after.pop("Making of") == before.pop("Bonus")
        assert after == before

    def test_a_720_menu_of_a_file_without_effects_stays_standard(self) -> None:
        """Its file has none of them, which are read as a button made now has them, in a menu of
        1920 × 1080: a menu made again at 1280 × 720 has other ones (schema 16).
        """
        project = disc_of(film([("fre", 6), ("eng", 2)]), VideoFormat.HD_720)
        popup_on(project, project.titles[0])
        data = project_to_dict(project)
        data["schema_version"] = 15
        for element in data["project"]["titles"][0]["popup"]["elements"]:
            for name in list(element.get("style", {})):
                if name.startswith("text_"):
                    del element["style"][name]
        loaded = project_from_dict(data)
        title = loaded.titles[0]
        assert title.popup is not None
        button = title.popup.buttons()[0]
        assert button.style.text_shadow_dx == 4  # not the 3 of a menu of 1280 × 720
        assert set(standard_titles(loaded)) == {title.id}
        with popups_follow(loaded):
            title.audio_tracks[1].enabled = False
        # made again, without effects: as a menu made now
        assert title.popup is not None
        made_now = standard_popup(loaded, title)
        assert without_identifiers(title.popup) == without_identifiers(made_now)

    def test_the_captions_keep_the_color_of_their_row(self) -> None:
        """Rows that come or go move the captions, not their colors."""
        project = self.disc()
        film_ = project.titles[0]
        popup = film_.popup
        assert popup is not None
        captions = {e.text: e for e in popup.elements if isinstance(e, TextElement)}
        captions["Vidéos"].color = "#FF0000FF"
        with popups_follow(project):
            del film_.audio_tracks[1:]  # the row "Son" goes, those below move up
        popup = film_.popup
        assert popup is not None
        colors = {e.text: e.color for e in popup.elements if isinstance(e, TextElement)}
        assert "Son" not in colors and colors["Vidéos"] == "#FF0000FF"
        assert colors["Chapitres"] != "#FF0000FF"

    def test_the_guides_and_the_identifiers_of_what_stays_are_kept(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        popup = film_.popup
        assert popup is not None
        popup.guides = [Guide(orientation=GuideOrientation.VERTICAL, position=960)]
        ids = {button.label: button.id for button in popup.buttons()}
        default = popup.default_button_id
        with popups_follow(project):
            bonus.name = "Making of"
        popup = film_.popup
        assert popup is not None and self.videos(popup) == ["Making of"]
        assert popup.guides == [Guide(orientation=GuideOrientation.VERTICAL, position=960)]
        kept = {button.label: button.id for button in popup.buttons()}
        assert kept.pop("Making of") == ids.pop("Bonus") and kept == ids
        assert popup.default_button_id == default
        known = {button.id for button in popup.buttons()}
        for button in popup.buttons():
            assert set(button.navigation.targets()) <= known

    def test_a_video_without_a_name_is_numbered_by_its_place_on_the_disc(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        for _ in range(2):
            extra = film()
            extra.name = ""
            project.add_title(extra)
        bonus.name = ""
        popup_on(project, film_)
        assert self.videos(film_.popup) == ["Vidéo 2", "Vidéo 3", "Vidéo 4"]  # type: ignore[arg-type]

    def test_a_copy_of_before_serves_to_find_the_standard_menus(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        edited = bonus.popup
        assert edited is not None
        edited.buttons()[-1].label = "OK"
        with popups_follow(project, copy.deepcopy(project)):
            bonus.name = "Making of"
            film_.name = "Nouveau nom"
        assert bonus.popup is edited  # not the standard one: left to its author
        assert film_.popup is not None and self.videos(film_.popup) == ["Making of"]

    def test_it_follows_a_disc_that_converts_a_sound(self) -> None:
        """A DVD (AVCHD) converts a kept DTS-HD 7.1 to AC-3 5.1: the button says what is heard."""
        project = disc_of(film([("fre", 8), ("fre", 2)]))
        film_ = project.titles[0]
        assert film_.media is not None
        film_.media.audio[0] = AudioStreamInfo(
            index=1, codec="dts", profile="DTS-HD MA", channels=8, language="fre"
        )
        film_.audio_tracks[0].audio_mode = AudioMode.KEEP
        popup_on(project, film_)
        popup = film_.popup
        assert popup is not None and labels(rows(popup)["Son"]) == ["Français 7.1", "Français 2.0"]
        for disc_type, first in ((DiscType.DVD5, "Français 5.1"), (DiscType.BD25, "Français 7.1")):
            with popups_follow(project):
                project.disc.disc_type = disc_type
            popup = film_.popup
            assert popup is not None and labels(rows(popup)["Son"])[0] == first
            assert film_.id in standard_titles(project)

    def test_a_menu_made_before_a_truehd_was_copied_still_follows(self) -> None:
        """2.13.0 converted a 7.1 TrueHD of 24 bits set to Original sound to AC-3 5.1, and
        the button of the menu that it made said so; it is copied since 2.14.0, in 7.1.
        """
        project = disc_of(film([("fre", 8), ("fre", 6)]))
        film_ = project.titles[0]
        assert film_.media is not None
        film_.media.audio[0] = AudioStreamInfo(
            index=1, codec="truehd", channels=8, language="fre", bit_depth=24, channel_layout="7.1"
        )
        popup_on(project, film_)  # the sound not kept yet: the menu that 2.13.0 made
        popup = film_.popup
        assert popup is not None
        assert labels(rows(popup)["Son"]) == ["Français 5.1 (1)", "Français 5.1 (2)"]
        film_.audio_tracks[0].audio_mode = AudioMode.KEEP  # as a project of 2.13.0 reads it
        standard = standard_titles(project)
        assert film_.id in standard
        made = remade_popups(project, standard)[film_.id]
        assert labels(rows(made)["Son"]) == ["Français 7.1", "Français 5.1"]

    def test_nothing_changed_leaves_the_very_same_menus(self) -> None:
        project = self.disc()
        kept = [title.popup for title in project.titles]
        with popups_follow(project):
            project.name = "Autre"
        assert [title.popup for title in project.titles] == kept
        assert [id(title.popup) for title in project.titles] == [id(each) for each in kept]

    def test_only_what_differs_is_remade(self) -> None:
        project = self.disc()
        film_, bonus = project.titles
        standard = standard_titles(project)
        assert standard == {film_.id: "fr", bonus.id: "fr"}
        assert remade_popups(project, standard) == {}
        bonus.name = "Making of"
        made = remade_popups(project, standard)
        assert set(made) == {film_.id}  # the bonus itself does not name its own name
        assert made[film_.id].id == film_.popup.id  # type: ignore[union-attr]

    def test_the_rows_after_a_video_is_removed_are_those_of_a_disc_without_it(self) -> None:
        project = self.disc()
        film_ = project.titles[0]
        with popups_follow(project):
            del project.titles[1]
        popup = film_.popup
        assert popup is not None and "Vidéos" not in rows(popup)
        assert without_identifiers(popup) == without_identifiers(standard_popup(project, film_))

    @pytest.mark.usefixtures("language")
    def test_a_menu_made_in_another_language_still_follows_and_stays_in_it(self) -> None:
        i18n.install("fr")
        project = self.disc()
        i18n.install("en")
        film_, bonus = project.titles
        assert standard_titles(project) == {film_.id: "fr", bonus.id: "fr"}
        with popups_follow(project):
            bonus.name = "Making of"
        popup = film_.popup
        assert popup is not None and self.videos(popup) == ["Making of"]
        assert labels(rows(popup)[""]) == ["Menu principal", "Depuis le début", "Fermer"]
        assert i18n.current_language() == "en"  # the interface keeps its own
