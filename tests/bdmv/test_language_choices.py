"""Sound and subtitles chosen by their language (:mod:`bdstyler.bdmv.language_choices`): the plan
and its warnings, then the navigation of the real ``bdmvkit``, no video being read nor written.

What the disc does is found by running the movie objects with the registers that the buttons have
set, and by reading the PlayList that each then plays.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from bdstyler.bdmv.language_choices import LANGUAGE_BASE, DiscLanguages, LanguageChoice
from bdstyler.bdmv.plan import (
    AudioPlan,
    ButtonPlan,
    Destination,
    DiscPlan,
    SubtitlePlan,
    SubtitleSource,
    TitlePlan,
    compile_project,
    disc_language,
    plan_from_json,
    plan_to_json,
)
from bdstyler.bdmv.stream_memory import AUDIO_REGISTER, SUBTITLE_REGISTER, SUBTITLES_OFF
from bdstyler.bdmv.title_sequences import SEQUENCE_REGISTER, SequenceStart, played_in_turn
from bdstyler.core.project_io import load_project, save_project
from bdstyler.diagnostics import bdparse
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Project,
    Severity,
    Slide,
    Slideshow,
    SubtitleTrack,
    Title,
    validate_project,
)

from .test_plan_popup import film, popup_of
from .test_popup import Made, button, disc_of, made, movie
from .test_stream_memory import Disc, heard, run, shown, words

pytest.importorskip("bdmvkit.nav")

#: The registers that a button writes: the subtitle and sound choices, the list of titles, and
#: whether a link chose the streams (bdmvkit).
STREAMS_REGISTER = 5


# --------------------------------------------------------------------------- #
# A disc and what its buttons and movies do
# --------------------------------------------------------------------------- #
def choosing(
    name: str,
    *,
    audio_language: str | None = None,
    subtitle_language: str | None = None,
    jump: Destination | None = None,
    audio: int | None = None,
    subtitle: int | None = None,
) -> ButtonPlan:
    plain = button(name, jump, audio=audio, subtitle=subtitle)
    return replace(plain, audio_language=audio_language, subtitle_language=subtitle_language)


def tracks(
    number: int,
    sounds: Sequence[str],
    texts: Sequence[str] = (),
    *buttons: ButtonPlan,
    shown_at_start: int | None = None,
) -> TitlePlan:
    """A movie of these sound and subtitle tracks, with a pop-up menu if there are ``buttons``."""
    plain = movie(number, *buttons)
    return replace(
        plain,
        audio=tuple(AudioPlan(language=language) for language in sounds),
        subtitles=tuple(
            SubtitlePlan(source=SubtitleSource.PGS, stream_index=9, language=language)
            for language in texts
        ),
        default_subtitle=shown_at_start,
    )


#: A film in French and English, its bonus the other way round, a third movie in English only
#: that shows its English subtitles at start, and one in German and of no language.
FILM = tracks(1, ["fra", "eng"], ["fra", "eng"])
BONUS = tracks(2, ["eng", "fra"], ["eng", "fra"])
ENGLISH = tracks(3, ["eng"], ["eng"], shown_at_start=1)
GERMAN = tracks(4, ["und", "deu"])
MOVIES = (FILM, BONUS, ENGLISH, GERMAN)

MENU = [
    choosing("fr", audio_language="fre"),
    choosing("en", audio_language="eng"),
    choosing("st fr", subtitle_language="fre"),
    choosing("st en", subtitle_language="eng"),
    choosing("st off", subtitle=0),
    choosing("audio 1", audio=1),
    choosing("vost", audio_language="eng", subtitle_language="fre", jump=Destination.to_title(1)),
    choosing("mixed", audio=2, subtitle_language="fre", jump=Destination.to_title(3)),
    choosing("chapter", jump=Destination.to_chapter(2, 2)),
]


def registers(commands: Sequence[bytes], before: dict[int, int] | None = None) -> dict[int, int]:
    """The registers after the commands of a button, those that it wrote."""
    values = dict(before or {})
    for command in commands:
        first, second, third = words(command)
        if bdparse.Instruction.decode(first).name == "MOVE":
            values[second] = third
    return values


class Written:
    """The disc of :data:`MOVIES` with :data:`MENU`, its commands and PlayLists."""

    def __init__(self, plan: DiscPlan, root: Path) -> None:
        self.plan = plan
        self.disc: Made = made(plan, root)
        self.folder = Disc(self.disc.folder, [], self.disc.objects, {})

    def press(self, name: str, **before: int) -> dict[int, int]:
        """The registers after the button ``name`` of the main menu."""
        start = {int(key[1:]): value for key, value in before.items()}
        return registers(self.disc.links[name], start)

    def start(self, number: int, values: dict[int, int]) -> tuple[int, int | None, int | None]:
        """(sound track, subtitle track, asked sound place) that title ``number`` comes to when
        it starts with these registers; the subtitle track ``None`` when none shows.
        """
        given = {f"r{key}": value for key, value in values.items()}
        played = run(self.disc.objects[number - 1], **given)
        return heard(self.folder, played), shown(self.folder, played), played.sound

    def heard(self, number: int, values: dict[int, int]) -> int:
        return self.start(number, values)[0]

    def shown(self, number: int, values: dict[int, int]) -> int | None:
        return self.start(number, values)[1]


@pytest.fixture(scope="module")
def written(tmp_path_factory: pytest.TempPathFactory) -> Written:
    plan = disc_of(*MOVIES, menu=MENU)
    return Written(plan, tmp_path_factory.mktemp("languages"))


# --------------------------------------------------------------------------- #
# Languages
# --------------------------------------------------------------------------- #
class TestLanguages:
    @pytest.mark.parametrize(
        ("code", "found"),
        [
            ("fre", "fre"),
            ("FRA", "fre"),
            ("fr", "fre"),
            (" deu ", "ger"),
            ("eng", "eng"),
            ("tlh", "tlh"),
            ("und", None),
            ("", None),
            (None, None),
            ("french", None),
            ("f1", None),
        ],
    )
    def test_codes_are_compared_in_their_disc_form(
        self, code: str | None, found: str | None
    ) -> None:
        assert disc_language(code) == found

    def test_the_first_track_of_a_language(self) -> None:
        title = tracks(1, ["eng", "fre", "fra"], ["fre", "fre"])
        assert title.audio_track("fre") == 2 and title.audio_track("fra") == 2
        assert title.subtitle_track("fre") == 1
        assert title.audio_track("ger") is None and title.audio_track("und") is None
        assert title.audio_played("ger") == 1
        assert tracks(1, []).audio_played("fre") is None

    def test_what_a_movie_shows_without_the_language(self) -> None:
        assert ENGLISH.subtitle_shown("fre") == 1  # its own, shown at start
        assert FILM.subtitle_shown("ger") == 0  # none shown at start
        assert GERMAN.subtitle_shown("fre") is None  # no subtitles at all

    def test_und_matches_no_choice(self) -> None:
        assert GERMAN.audio_track("und") is None

    def test_the_values_of_the_registers(self) -> None:
        languages = DiscLanguages.of(disc_of(*MOVIES, menu=MENU))
        assert languages.audio == {"eng": LANGUAGE_BASE + 1, "fre": LANGUAGE_BASE + 2}
        assert languages.subtitle == {"eng": LANGUAGE_BASE + 1, "fre": LANGUAGE_BASE + 2}
        assert languages.audio_tracks["2"] == {LANGUAGE_BASE + 1: 1, LANGUAGE_BASE + 2: 2}
        assert languages.audio_tracks["4"] == {}
        assert LANGUAGE_BASE > SUBTITLES_OFF

    def test_the_action_of_a_button_carries_the_values(self) -> None:
        languages = DiscLanguages({"fre": LANGUAGE_BASE + 1})
        assert languages.choosing("title:2", None, None) == "title:2"
        chosen = languages.choosing(SequenceStart("title:2", 3), "fre", None)
        assert isinstance(chosen, LanguageChoice) and chosen == "title:2"
        assert (chosen.audio_value, chosen.subtitle_value) == (LANGUAGE_BASE + 1, None)
        assert chosen.sequence == 3
        assert languages.choosing(None, "fre", None) == "stop"

    def test_a_disc_without_a_language_is_as_before(self) -> None:
        assert DiscLanguages.of(disc_of(FILM, menu=[choosing("a", audio=2)])) == DiscLanguages(
            {}, {}, {"1": {}}, {"1": {}}
        )


# --------------------------------------------------------------------------- #
# The buttons of the menus
# --------------------------------------------------------------------------- #
class TestMenuButtons:
    def test_a_language_is_kept_as_a_value_of_its_own(self, written: Written) -> None:
        french = written.press("fr")
        english = written.press("en")
        assert french == {AUDIO_REGISTER: LANGUAGE_BASE + 2}
        assert english == {AUDIO_REGISTER: LANGUAGE_BASE + 1}
        names = [bdparse.Instruction.decode(words(c)[0]).name for c in written.disc.links["fr"]]
        assert names == ["MOVE"]  # nothing asked of the player yet
        assert written.press("st fr") == {SUBTITLE_REGISTER: LANGUAGE_BASE + 2}

    @pytest.mark.parametrize(("name", "sounds"), [("fr", [1, 2, 1, 1]), ("en", [2, 1, 1, 1])])
    def test_every_movie_plays_the_language_whatever_the_order(
        self, written: Written, name: str, sounds: list[int]
    ) -> None:
        values = written.press(name)
        assert [written.heard(number, values) for number in (1, 2, 3, 4)] == sounds
        # a movie with several tracks is asked for the first one listed: the player may have
        # been on another one
        assert [written.start(number, values)[2] for number in (1, 2, 4)] == [1, 1, 1]

    def test_before_any_choice_nothing_is_asked(self, written: Written) -> None:
        for number in (1, 2, 3, 4):
            played = run(written.disc.objects[number - 1])
            assert played.sound is None and played.playlist == number

    @pytest.mark.parametrize(
        ("name", "texts"), [("st fr", [1, 2, 1, None]), ("st en", [2, 1, 1, None])]
    )
    def test_every_movie_shows_the_subtitles_of_the_language(
        self, written: Written, name: str, texts: list[int | None]
    ) -> None:
        # the third movie has no French subtitles: it shows its own, its English ones
        values = written.press(name)
        assert [written.shown(number, values) for number in (1, 2, 3, 4)] == texts

    def test_off_and_numbers_replace_a_language(self, written: Written) -> None:
        values = written.press("st fr")
        off = written.press("st off", **{f"r{key}": value for key, value in values.items()})
        assert off[SUBTITLE_REGISTER] == SUBTITLES_OFF
        assert [written.shown(number, off) for number in (1, 2, 3)] == [None, None, None]
        first = written.press("audio 1", r102=LANGUAGE_BASE + 2)
        assert first[AUDIO_REGISTER] == 1
        assert [written.heard(number, first) for number in (1, 2)] == [1, 1]

    def test_a_button_that_chooses_and_plays(self, written: Written) -> None:
        values = written.press("vost")
        assert STREAMS_REGISTER not in values  # the title keeps its own streams but for the choice
        assert written.start(1, values)[:2] == (2, 1)  # English sound, French subtitles
        assert written.start(2, values)[:2] == (1, 2)

    def test_a_movie_without_the_language_after_a_link_that_chose_streams(
        self, written: Written
    ) -> None:
        values = written.press("mixed")
        assert values[STREAMS_REGISTER] == 1 and values[AUDIO_REGISTER] == 2
        assert written.start(3, values)[:2] == (1, 1)  # one sound, its own subtitles
        assert written.start(1, values)[:2] == (2, 1)
        assert written.start(4, values)[:2] == (2, None)

    def test_a_sound_language_keeps_the_subtitles_shown_at_start(self, tmp_path: Path) -> None:
        """Asking for a sound hides the subtitles (libbluray): the movie shows its own again."""
        other = tracks(1, ["eng", "fra"], ["fra", "eng"], shown_at_start=2)
        lacking = tracks(2, ["eng", "spa"], ["eng"], shown_at_start=1)
        disc = Written(disc_of(other, lacking, menu=MENU[:2]), tmp_path)
        french, english = disc.press("fr"), disc.press("en")
        assert [disc.start(1, values)[:2] for values in (french, english)] == [(2, 2), (1, 2)]
        assert [disc.start(2, values)[:2] for values in (french, english)] == [(1, 1), (1, 1)]

    def test_titles_played_in_turn_take_the_language(self, tmp_path: Path) -> None:
        all_of_them = choosing("all", audio_language="fre", jump=Destination.to_title(1))
        plan = disc_of(FILM, BONUS, menu=[replace(all_of_them, sequence=1)])
        plan = replace(plan, sequences=((1, 2),))
        with played_in_turn(plan.sequences):  # before the stream memory, as the writer
            disc = Written(plan, tmp_path)
        values = disc.press("all")
        assert values[AUDIO_REGISTER] == LANGUAGE_BASE + 1 and values[SEQUENCE_REGISTER] == 1
        assert [disc.heard(number, values) for number in (1, 2)] == [1, 2]

    def test_a_chapter_takes_the_language_too(self, written: Written) -> None:
        values = written.press("fr")
        given = {f"r{key}": value for key, value in values.items()}
        index = written.disc.numbers["chapter:2:2"]  # an object, not a title
        played = run(written.disc.objects[index], **given)
        assert played.mark == 1 and heard(written.folder, played) == 2

    def test_the_copies_list_the_tracks_of_the_language_first(self, written: Written) -> None:
        orders = {(source, sound) for source, sound, _ in written.disc.relisted.values()}
        assert (2, (2, 1)) in orders  # the French sound of the bonus
        assert (1, (2, 1)) in orders  # the English one of the film


# --------------------------------------------------------------------------- #
# The buttons of a pop-up menu
# --------------------------------------------------------------------------- #
#: Over the bonus (English then French), as the plan resolves them; then over the third movie.
OVER_BONUS = [
    choosing("fr", audio_language="fre", audio=2),
    choosing("en", audio_language="eng", audio=1),
    choosing("st fr", subtitle_language="fre", subtitle=2),
    choosing("elsewhere", audio_language="eng", audio=1, jump=Destination.to_title(1)),
    choosing("close"),
]


@pytest.fixture(scope="module")
def popup(tmp_path_factory: pytest.TempPathFactory) -> Made:
    bonus = replace(BONUS, popup=movie(2, *OVER_BONUS).popup)
    plan = disc_of(FILM, bonus, ENGLISH, menu=[choosing("play", jump=Destination.to_title(2))])
    return made(plan, tmp_path_factory.mktemp("popup-languages"))


class TestPopUps:
    def test_the_movie_over_which_it_is_takes_the_track_at_once(self, popup: Made) -> None:
        player = popup.press(2, "fr")
        assert popup.sound(2, player.sound) == 2 and player.closed
        assert player.registers[AUDIO_REGISTER] == LANGUAGE_BASE + 2
        assert popup.press(2, "en").registers[AUDIO_REGISTER] == LANGUAGE_BASE + 1
        texts = popup.press(2, "st fr")
        assert popup.text(2, texts.subtitle) == 2 and texts.subtitles_shown
        assert texts.registers[SUBTITLE_REGISTER] == LANGUAGE_BASE + 1

    def test_a_copy_asks_for_its_place(self, popup: Made) -> None:
        copies = [
            number
            for number, (source, sound, _) in popup.relisted.items()
            if source == 2 and sound == (2, 1)
        ]
        assert copies
        assert popup.press(copies[0], "fr").sound == 1

    def test_the_movies_to_come_take_the_language(self, popup: Made) -> None:
        values = popup.press(2, "fr").registers
        given = {f"r{key}": value for key, value in values.items()}
        folder = Disc(popup.folder, [], popup.objects, {})
        assert [heard(folder, run(popup.objects[n], **given)) for n in (0, 1, 2)] == [1, 2, 1]

    def test_a_button_that_leaves_the_movie(self, popup: Made) -> None:
        player = popup.press(2, "elsewhere")
        assert player.went == ("title", 1) and not player.closed
        assert player.registers[AUDIO_REGISTER] == LANGUAGE_BASE + 1


# --------------------------------------------------------------------------- #
# The plan
# --------------------------------------------------------------------------- #
def sound_of(language: str) -> Action:
    return Action(kind=ActionKind.SET_AUDIO, language=language)


def text_of(language: str) -> Action:
    return Action(kind=ActionKind.SET_SUBTITLE, language=language)


def project() -> Project:
    """The film and its bonus of :data:`MOVIES`, one title in English only, and buttons that
    choose languages in the main menu and in the pop-up menu of the bonus.
    """
    made_project = Project.new("Langues")
    one = film("Film", sounds=("fra", "eng"), texts=("fra", "eng"))
    two = film("Bonus", sounds=("eng", "fra"), texts=("eng", "fra"))
    three = film("Anglais", sounds=("eng",), texts=("eng",))
    for title in (one, two, three):
        made_project.add_title(title)
    names = ["fr", "st fr", "audio 2", "vost"]
    actions = [
        [sound_of("fr")],
        [text_of("fre")],
        [Action(kind=ActionKind.SET_AUDIO, stream_number=2)],
        [sound_of("eng"), text_of("fre"), Action(kind=ActionKind.JUMP_TITLE, title_id=one.id)],
    ]
    made_project.menus[0].elements.extend(
        Button(id=name, label=name, actions=acts) for name, acts in zip(names, actions, strict=True)
    )
    made_project.menus[0].default_button_id = "fr"
    popup_of(two, ("pop fr", [sound_of("fre")]), ("pop st", [text_of("fre")]))
    popup_of(three, ("pop st 3", [text_of("fre")]), ("pop snd 3", [sound_of("fre")]))
    return made_project


class TestPlan:
    def test_the_buttons_of_the_menus_keep_the_language(self) -> None:
        plan = compile_project(project())
        buttons = {button.id: button for button in plan.menus[0].buttons}
        french = buttons["fr"]
        assert (french.audio, french.audio_language) == (None, "fre")
        assert (buttons["st fr"].subtitle, buttons["st fr"].subtitle_language) == (None, "fre")
        assert (buttons["audio 2"].audio, buttons["audio 2"].audio_language) == (2, None)
        vost = buttons["vost"]
        assert (vost.audio_language, vost.subtitle_language) == ("eng", "fre")
        assert vost.jump == Destination.to_title(1)

    def test_those_of_a_pop_up_menu_also_say_the_track_of_their_movie(self) -> None:
        plan = compile_project(project())
        over_bonus = {button.id: button for button in plan.titles[1].popup.buttons}
        assert (over_bonus["pop fr"].audio, over_bonus["pop fr"].audio_language) == (2, "fre")
        assert over_bonus["pop st"].subtitle == 2
        # the English movie lacks French: its first sound, and no subtitles, its own "at start"
        over_english = {button.id: button for button in plan.titles[2].popup.buttons}
        assert over_english["pop snd 3"].audio == 1
        assert over_english["pop st 3"].subtitle == 0

    def test_the_movies_without_the_language_are_named_once(self) -> None:
        plan = compile_project(project())
        texts = [issue for issue in plan.warnings if issue.code.endswith("_language_missing")]
        assert sorted(issue.code for issue in texts) == [
            "action.audio_language_missing",  # French: English only in the third movie
            "action.subtitle_language_missing",
        ]
        for issue in texts:
            assert issue.severity is Severity.WARNING
            assert "« Anglais »" in issue.message
            assert "« Film »" not in issue.message and "« Bonus »" not in issue.message
        assert "fr" in {issue.element_id for issue in texts}

    def test_a_language_of_the_subtitles_keeps_them_after_a_number(self) -> None:
        source = project()
        source.menus[0].elements.clear()
        sound_and_text = Button(
            id="both",
            label="both",
            actions=[Action(kind=ActionKind.SET_AUDIO, stream_number=2), text_of("fre")],
        )
        source.menus[0].elements.append(sound_and_text)
        source.menus[0].default_button_id = "both"
        codes = {issue.code for issue in compile_project(source).warnings}
        assert "action.audio_clears_subtitles" not in codes

    def test_the_last_choice_of_a_kind_wins(self) -> None:
        source = project()
        source.menus[0].elements.clear()
        number = Action(kind=ActionKind.SET_AUDIO, stream_number=2)
        source.menus[0].elements.extend(
            [
                Button(id="a", label="a", actions=[sound_of("eng"), number]),
                Button(id="b", label="b", actions=[number, sound_of("eng")]),
            ]
        )
        source.menus[0].default_button_id = "a"
        first, second = compile_project(source).menus[0].buttons
        assert (first.audio, first.audio_language) == (2, None)
        assert (second.audio, second.audio_language) == (None, "eng")

    def test_the_plan_as_text_keeps_the_languages(self) -> None:
        plan = compile_project(project())
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_a_project_keeps_the_languages_it_chooses(self, tmp_path: Path) -> None:
        source = project()
        target = tmp_path / "Langues.bdstyler"
        save_project(source, target)
        read = load_project(target)
        french = read.menus[0].buttons()[0].actions[0]
        assert (french.language, french.stream_number) == ("fr", None)


def choices_of(*titles: Title) -> Project:
    """These titles, and a button of the main menu that chooses French sound and subtitles."""
    made_project = Project.new("Langues")
    for title in titles:
        made_project.add_title(title)
    french = Button(id="fr", label="fr", actions=[sound_of("fr"), text_of("fre")])
    made_project.menus[0].elements.append(french)
    made_project.menus[0].default_button_id = "fr"
    return made_project


def language_warnings(source: Project, suffix: str) -> dict[str, str]:
    """The messages of the warnings about languages whose code ends with ``suffix``, by code."""
    found = [each for each in compile_project(source).warnings if each.code.endswith(suffix)]
    assert all(each.severity is Severity.WARNING for each in found)
    assert len({each.code for each in found}) == len(found)  # each kind said once
    return {each.code: each.message for each in found}


def files(root: Path, *forced: bool) -> list[SubtitleTrack]:
    """French subtitle files in ``root``, forced or full, in this order."""
    tracks = []
    for place, each in enumerate(forced):
        path = root / f"{place}-{each}.srt"
        path.write_text("1\n00:00:01,000 --> 00:00:02,000\nOui\n", encoding="utf-8")
        tracks.append(SubtitleTrack(path=path, language="fre", forced=each))
    return tracks


class TestSeveralTracks:
    """Several tracks of a language in a title: the first one is taken (issue #15), and said."""

    def test_the_titles_that_have_them_are_named(self, tmp_path: Path) -> None:
        commented = film("Commenté", sounds=("fra", "fre", "eng"), texts=("fre", "eng"))
        forced = film("Forcés")
        forced.subtitle_tracks = files(tmp_path, True, False)
        copied = film("Copiés", texts=("fra", "fra"))  # a copied track: the flags of its file
        assert copied.media is not None
        copied.media.subtitles[0].forced = True
        full = film("Complets")
        full.subtitle_tracks = files(tmp_path, False, True)  # the full one is taken
        source = choices_of(commented, forced, copied, full)
        popup_of(commented, ("pop", [sound_of("fre"), text_of("fre")]))
        messages = language_warnings(source, "_language_several")
        sound = messages["action.audio_language_several"]
        assert sound.endswith("dans « Commenté » : la première est prise.")
        text = messages["action.subtitle_language_several"]
        assert (
            "dans « Forcés » ; « Copiés » ; « Complets » : la première de chaque titre est prise. "
            "Dans « Forcés » ; « Copiés », c'est la forcée : montez la piste complète au-dessus"
            in text
        )
        assert "« Commenté »" not in text

    def test_without_a_full_one_after_it_nothing_more_is_said(self, tmp_path: Path) -> None:
        only_forced = film("Forcés")
        only_forced.subtitle_tracks = files(tmp_path, True, True)  # no full one to move above
        commented = film("Commenté", texts=("fre", "fre"))
        messages = language_warnings(choices_of(only_forced, commented), "_language_several")
        text = messages["action.subtitle_language_several"]
        assert text.endswith("« Commenté » : la première de chaque titre est prise.")
        assert "action.audio_language_several" not in messages


class TestMissingLanguage:
    def test_only_titles_with_a_sound_or_subtitles_are_named(self) -> None:
        english = film("Anglais", sounds=("eng",), texts=("eng",))  # one sound: still named
        mute = film("Muet", sounds=())
        shows = [
            Title(name="Diaporama", slideshow=Slideshow(slides=[Slide(path=Path("a.jpg"))])),
            Title(
                name="Mis en musique",
                slideshow=Slideshow(slides=[Slide(path=Path("b.jpg"))], music=Path("air.mp3")),
            ),
        ]
        french = film("Film", sounds=("fra",), texts=("fra",))
        source = choices_of(french, mute, *shows, english)
        messages = language_warnings(source, "_language_missing")
        assert "dans « Anglais »," in messages["action.audio_language_missing"]
        assert "dans « Anglais »," in messages["action.subtitle_language_missing"]


class TestChecks:
    def problems(self, action: Action) -> list[str]:
        source = project()
        source.menus[0].buttons()[0].actions = [action]
        return [
            issue.code
            for issue in validate_project(source)
            if issue.severity is Severity.ERROR and issue.code.startswith("action.")
        ]

    @pytest.mark.parametrize("kind", [ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE])
    def test_a_language_alone_is_a_choice(self, kind: ActionKind) -> None:
        assert self.problems(Action(kind=kind, language="ger")) == []

    @pytest.mark.parametrize("kind", [ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE])
    def test_a_number_and_a_language_at_once(self, kind: ActionKind) -> None:
        action = Action(kind=kind, stream_number=1, language="fre")
        assert self.problems(action) == ["action.stream_invalid"]

    @pytest.mark.parametrize("language", ["und", "french", "f", "", "éé"])
    def test_what_names_no_language(self, language: str) -> None:
        action = Action(kind=ActionKind.SET_AUDIO, language=language)
        assert self.problems(action) == ["action.language_invalid"]

    def test_a_sound_without_a_number_nor_a_language(self) -> None:
        assert self.problems(Action(kind=ActionKind.SET_AUDIO)) == ["action.stream_invalid"]
