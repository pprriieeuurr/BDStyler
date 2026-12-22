"""The sound and subtitle tracks chosen in the menus, kept by the disc
(:mod:`bdstyler.bdmv.stream_memory`), on the navigation of the real ``bdmvkit``: no video is read
nor written, only PlayLists.

What the movie objects do is found by running their commands (:func:`run`), and what the player
shows and plays by reading the PlayList they play (:func:`shown`, :func:`heard`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.stream_memory import (
    AUDIO_REGISTER,
    SUBTITLE_REGISTER,
    SUBTITLES_OFF,
    remembered_streams,
)
from bdstyler.diagnostics import bdparse

hdmv = pytest.importorskip("bdmvkit.hdmv")
kit_nav = pytest.importorskip("bdmvkit.nav")
kit_program = pytest.importorskip("bdmvkit.program")
kit_playlist = pytest.importorskip("bdmvkit.playlist")

AUDIO_PID = 0x1100
PG_PID = 0x1200


def button(name: str, action: str, **kwargs: Any) -> Any:
    return kit_program.Button(name, action, **kwargs)


def program(
    buttons: list[Any],
    *,
    tracks: tuple[int, ...] = (4, 2, 0),
    own: Mapping[int, int] | None = None,
    stop: bool = False,
    sounds: tuple[int, ...] = (),
) -> Any:
    """Titles with that many subtitle tracks each, then a menu with ``buttons``. ``own``: the
    track each title shows at start (title number -> track); title 1 shows its second one.
    ``stop``: the titles lead nowhere. ``sounds``: the sound tracks of each title (one if not
    given).
    """
    own = {1: 2} if own is None else own
    titles = [
        kit_program.Title(
            str(number),
            "clip.m2ts",
            chapters=[0.0, 5.0],
            audio=[kit_program.Audio(0x81, 2, "eng")] * (sounds[number - 1] if sounds else 1),
            subtitles=[kit_program.Subtitle("fra", own.get(number) == k) for k in range(1, n + 1)],
            end="stop" if stop else f"title:{number + 1}" if number < len(tracks) else "menu:main",
        )
        for number, n in enumerate(tracks, 1)
    ]
    menu = kit_program.Menu("main", "menu.m2ts", buttons)
    return kit_program.Program(titles, [], [menu], first_play="menu:main")


def folder_of(source: Any, root: Path) -> Path:
    """A disc folder holding the PlayLists that ``bdmvkit`` would write for the titles."""
    for folder in ("BDMV/PLAYLIST", "BDMV/BACKUP/PLAYLIST"):
        (root / folder).mkdir(parents=True, exist_ok=True)
        for number, title in enumerate(source.titles, 1):
            pg = ["fra"] * len(title.subtitles)
            audio = [(0x81, 2, "eng")] * len(title.audio)
            item = (f"{number:05d}", 0, 450_000, 6, 4, audio, pg, False, 0)
            data = kit_playlist.mpls([item], [(0, 0), (0, 225_000)])
            (root / folder / f"{number:05d}.mpls").write_bytes(data)
    return root


def written(source: Any) -> tuple[list[list[bytes]], list[list[bytes]]]:
    """The commands of every button, and the movie objects, as the current navigation writes
    them.
    """
    navigation = kit_nav.Navigation(source)
    return [navigation.button(b) for b in source.buttons()], navigation.objects()


@dataclass
class Disc:
    """The disc of a program written with the subtitle memory."""

    root: Path
    buttons: list[list[bytes]]
    objects: list[list[bytes]]
    chapters: dict[tuple[str, int], int]


def completed(source: Any, tmp_path: Path) -> Disc:
    root = folder_of(source, tmp_path / "disc")
    with remembered_streams(root):
        buttons, objects = written(source)
        chapters = kit_nav.Navigation(source).chapter_objects
    return Disc(root, buttons, objects, chapters)


def words(command: bytes) -> bdparse.Command:
    return (
        int.from_bytes(command[0:4], "big"),
        int.from_bytes(command[4:8], "big"),
        int.from_bytes(command[8:12], "big"),
    )


@dataclass
class Played:
    """What running a movie object comes to: the PlayList it plays and the settings it made."""

    playlist: int
    mark: int | None  # None: from the start
    number: int | None  # subtitle track number set, None if none was
    shown: bool | None  # subtitle display set, None if it was not
    registers: dict[int, int]
    sound: int | None = None  # sound track number set, None if none was
    position: int = 0  # of the command that plays


def run(commands: list[bytes], **registers: int) -> Played:
    """Runs ``commands`` up to their ``PLAY_PL``: registers named ``r<number>``."""
    values = {int(name[1:]): value for name, value in registers.items()}
    number: int | None = None
    shown: bool | None = None
    sound: int | None = None
    position = 0
    for _ in range(100):
        command = words(commands[position])
        insn = bdparse.Instruction.decode(command[0])
        if insn.group == 1:  # the two comparisons that the objects make: equal to, at least
            value, wanted = values.get(command[1], 0), command[2]
            holds = {2: value == wanted, 4: value >= wanted}[insn.compare_option]
            position += 1 if holds else 2
        elif insn.name == "GOTO":
            assert command[1] < len(commands), "a jump out of the object"
            position = command[1]
        elif insn.name in ("PLAY_PL", "PLAY_PL_PM"):
            mark = command[2] if insn.name == "PLAY_PL_PM" else None
            return Played(command[1], mark, number, shown, values, sound, position)
        else:
            if insn.name == "MOVE":
                values[command[1]] = command[2]
            setting = bdparse.stream_setting(command)
            if setting is not None:
                sound = setting.audio if setting.audio is not None else sound
                number = setting.subtitle if setting.subtitle is not None else number
                shown = setting.subtitle_shown
            position += 1
    raise AssertionError("no PlayList played")


def order_of(disc: Disc, playlist: int, kind: str = "pg") -> list[int]:
    """The subtitle (``"pg"``) or sound (``"audio"``) tracks that a PlayList lists, as their
    numbers on the disc.
    """
    data = (disc.root / "BDMV" / "PLAYLIST" / f"{playlist:05d}.mpls").read_bytes()
    streams = bdparse.parse_mpls(data)["items"][0]["streams"]
    first = PG_PID if kind == "pg" else AUDIO_PID
    return [stream["pid"] - first + 1 for stream in streams if stream["kind"] == kind]


def shown(disc: Disc, played: Played) -> int | None:
    """The track that shows, ``None`` for none: by the number set, as libbluray takes it, and by
    the first track listed, as a player that ignores the number does. Both must agree.
    """
    if not played.shown:
        return None
    listed = order_of(disc, played.playlist)
    assert played.number is not None
    assert listed[played.number - 1] == listed[0]
    return listed[0]


def heard(disc: Disc, played: Played) -> int:
    """The sound track that plays: by the number set, if one was, and by the first track listed,
    as a player that ignores the number does. Both must agree.
    """
    listed = order_of(disc, played.playlist, "audio")
    if played.sound is not None:
        assert listed[played.sound - 1] == listed[0]
    return listed[0]


def starting(disc: Disc, index: int, **registers: int) -> int | None:
    return shown(disc, run(disc.objects[index], **registers))


def remembered(chosen: int) -> bytes:
    return hdmv.move(SUBTITLE_REGISTER, chosen or SUBTITLES_OFF)


def kept(number: int) -> int:
    """What the register holds for the choice of track ``number`` (0: off)."""
    return number or SUBTITLES_OFF


SETUP = [
    button("french", "menu:main", subtitle=4),
    button("english", "subtitle:2"),
    button("none", "subtitle:off"),
    button("play", "title:1"),
]


class TestButtons:
    def test_a_choice_is_written_into_the_register_before_the_button_leaves(
        self, tmp_path: Path
    ) -> None:
        source = program(SETUP)
        before, _ = written(source)
        after = completed(source, tmp_path).buttons

        # the SET_STREAM first, as before, then the register, then the rest
        assert after[0] == [before[0][0], remembered(4), *before[0][1:]]
        assert after[1] == [*before[1], remembered(2)]
        assert after[2] == [*before[2], remembered(0)]
        assert after[3] == before[3]  # a button without a choice is untouched

    def test_a_button_that_chooses_and_plays(self, tmp_path: Path) -> None:
        source = program([button("vost", "title:1", audio=2, subtitle=1)])
        (commands,) = completed(source, tmp_path).buttons
        assert commands[:2] == [hdmv.set_streams(2, 1), remembered(1)]
        assert commands[-1] == hdmv.jump_title(1)

    def test_an_audio_button_with_a_choice_and_one_without(self, tmp_path: Path) -> None:
        source = program(
            [button("both", "audio:2", subtitle=0), button("audio", "title:1", audio=2)]
        )
        before, _ = written(source)
        after = completed(source, tmp_path).buttons
        assert after[0] == [before[0][0], remembered(0)]
        assert after[1] == before[1]


class TestTitles:
    """Title 1 has four tracks and starts with the second one, title 2 two tracks and none,
    title 3 none at all; the buttons choose the fourth track, the second one and "off".
    """

    @pytest.mark.parametrize(
        ("register", "first", "second"),
        [
            (0, 2, None),  # nothing chosen: each title's own
            (kept(4), 4, None),  # title 2 has no fourth track: its own
            (kept(2), 2, 2),
            (kept(0), None, None),
        ],
        ids=["nothing chosen", "track 4", "track 2", "off"],
    )
    def test_each_title_shows_the_choice_if_it_has_that_track(
        self, tmp_path: Path, register: int, first: int | None, second: int | None
    ) -> None:
        disc = completed(program(SETUP), tmp_path)
        assert starting(disc, 0, r100=register) == first
        assert starting(disc, 1, r100=register) == second

    def test_the_chosen_track_is_the_first_one_listed_by_what_plays(self, tmp_path: Path) -> None:
        """Not a number alone: a set-top player showed the first track listed whatever the number
        asked for (docs/QUALIFICATION.md §5).
        """
        disc = completed(program(SETUP), tmp_path)
        played = run(disc.objects[0], r100=kept(4))
        assert played.number == 1
        assert order_of(disc, played.playlist) == [4, 1, 2, 3]
        assert order_of(disc, run(disc.objects[0], r100=kept(2)).playlist) == [2, 1, 3, 4]
        assert order_of(disc, run(disc.objects[0], r100=kept(0)).playlist) == [1, 2, 3, 4]

    def test_a_title_without_subtitles_and_the_menu_are_as_before(self, tmp_path: Path) -> None:
        source = program(SETUP)
        _, before = written(source)
        after = completed(source, tmp_path).objects
        assert after[2:] == before[2:]  # no subtitles at all, then the menu and the others

    def test_the_title_ends_as_before(self, tmp_path: Path) -> None:
        source = program(SETUP)
        _, before = written(source)
        after = completed(source, tmp_path).objects
        for index in (0, 1):
            ends = before[index][before[index].index(hdmv.play_pl(index + 1)) + 1 :]
            assert after[index][-len(ends) :] == ends

    def test_every_block_plays_and_leads_to_the_end(self, tmp_path: Path) -> None:
        """Whatever the registers hold, one PlayList is played, then the end of the object."""
        disc = completed(program(SETUP), tmp_path)
        commands = disc.objects[0]
        for register in (0, 2, 4, 7, SUBTITLES_OFF):
            played = run(commands, r100=register)
            index = next(i for i, c in enumerate(commands) if c == hdmv.play_pl(played.playlist))
            following = words(commands[index + 1])
            if bdparse.Instruction.decode(following[0]).name == "GOTO":
                assert commands[following[1] :] == [hdmv.jump_title(2)]  # the end of title 1
            else:
                assert commands[index + 1 :] == [hdmv.jump_title(2)]

    def test_a_title_that_leads_nowhere_still_ends_after_its_playlist(self, tmp_path: Path) -> None:
        disc = completed(program(SETUP, stop=True), tmp_path)
        for register in (0, 2, 4, SUBTITLES_OFF):
            run(disc.objects[0], r100=register)  # no jump leaves the object
        assert disc.objects[0][-1] == hdmv.move(SUBTITLE_REGISTER + 1, 0)

    def test_a_chapter_starts_with_the_choice_too(self, tmp_path: Path) -> None:
        disc = completed(program([*SETUP, button("chapter", "chapter:1:2")]), tmp_path)
        index = disc.chapters[("1", 2)]
        for register, track in ((0, 2), (kept(4), 4), (kept(0), None)):
            played = run(disc.objects[index], r100=register)
            assert (shown(disc, played), played.mark) == (track, 1)

    def test_after_a_link_that_chose_the_streams(self, tmp_path: Path) -> None:
        """``bdmvkit`` then leaves the title's own subtitles aside; a choice kept comes first."""
        source = program([button("vost", "title:1", subtitle=2)], tracks=(2,), own={1: 0})
        source.menus[0].buttons.append(button("audio", "title:1", audio=2))
        disc = completed(source, tmp_path)
        streams = kit_nav.STREAMS_REG

        # nothing chosen, the link set streams: no setting here, the PlayList as it is
        played = run(disc.objects[0], **{f"r{streams}": 1})
        assert (played.playlist, played.shown) == (1, None)
        assert played.registers[streams] == 0
        # a choice kept from before comes back, even through such a link
        assert starting(disc, 0, r100=kept(2), **{f"r{streams}": 1}) == 2
        # without a link, the title's own: none
        assert starting(disc, 0) is None

    def test_a_title_that_starts_with_its_second_track_needs_no_button(
        self, tmp_path: Path
    ) -> None:
        disc = completed(program([button("play", "title:1")], tracks=(2,)), tmp_path)
        played = run(disc.objects[0])
        assert (shown(disc, played), played.playlist) == (2, 3)  # after title 1 and the menu


SOUNDS = [
    button("french", "menu:main", audio=2),
    button("english", "audio:1"),
    button("third", "audio:3"),
    button("subtitles", "subtitle:4"),
    button("second", "subtitle:2"),
    button("none", "subtitle:off"),
    button("play", "title:1"),
]
#: Sound track heard in each title, per value of the sound register (0: nothing chosen).
HEARD = {0: (1, 1, 1, 1), 1: (1, 1, 1, 1), 2: (2, 2, 1, 2), 3: (3, 1, 1, 1)}


def voiced(buttons: list[Any] = SOUNDS, *, stop: bool = False) -> Any:
    """Titles with 3, 2, 1 and 2 sound tracks, and 4, 2, 0 and 0 subtitle tracks."""
    return program(buttons, tracks=(4, 2, 0, 0), sounds=(3, 2, 1, 2), stop=stop)


def after_playing(commands: list[bytes], position: int) -> int:
    """Where the commands go on after the PLAY command at ``position``, its jumps followed."""
    position += 1
    while position < len(commands):
        command = words(commands[position])
        if bdparse.Instruction.decode(command[0]).name != "GOTO":
            break
        assert command[1] > position, "a jump backwards"
        position = command[1]
    return position


class TestSound:
    """The buttons choose the second sound track, the first one and the third; the subtitle
    choices are those of :data:`SETUP`.
    """

    def test_a_choice_is_written_into_its_register(self, tmp_path: Path) -> None:
        buttons = [button("both", "audio:2", subtitle=0), button("original", "title:1", audio=1)]
        source = program(buttons, tracks=(2,), sounds=(2,))
        before, _ = written(source)
        after = completed(source, tmp_path).buttons
        assert after[0] == [before[0][0], remembered(0), hdmv.move(AUDIO_REGISTER, 2)]
        assert after[1] == [before[1][0], hdmv.move(AUDIO_REGISTER, 1), *before[1][1:]]

    @pytest.mark.parametrize("sound", sorted(HEARD))
    @pytest.mark.parametrize(
        ("subtitle", "first", "second"),
        [(0, 2, None), (kept(2), 2, 2), (kept(4), 4, None), (kept(0), None, None)],
        ids=["nothing chosen", "subtitle 2", "subtitle 4", "off"],
    )
    def test_each_title_plays_the_choices_that_it_has(
        self, tmp_path: Path, sound: int, subtitle: int, first: int | None, second: int | None
    ) -> None:
        """The sound by number and by place; the subtitles still shown, although asking for a
        sound track alone hides them.
        """
        disc = completed(voiced(), tmp_path)
        for index, track in enumerate(HEARD[sound]):
            played = run(disc.objects[index], r100=subtitle, r102=sound)
            assert heard(disc, played) == track
            if index < 2:
                assert shown(disc, played) == (first, second)[index]

    def test_before_any_choice_the_player_keeps_its_own_sound(self, tmp_path: Path) -> None:
        disc = completed(voiced(), tmp_path)
        played = run(disc.objects[3])
        assert (played.playlist, played.sound, played.shown) == (4, None, None)

    def test_the_first_track_chosen_again_is_asked_for(self, tmp_path: Path) -> None:
        disc = completed(voiced(), tmp_path)
        played = run(disc.objects[3], r102=1)
        assert (played.playlist, played.sound) == (4, 1)

    def test_without_a_button_for_it_the_first_track_is_not_asked_for(self, tmp_path: Path) -> None:
        source = program([button("french", "audio:2")], tracks=(0,), sounds=(2,))
        disc = completed(source, tmp_path)
        assert disc.objects[0][0] == hdmv.if_equal(AUDIO_REGISTER, 2)
        assert (run(disc.objects[0], r102=1).sound, run(disc.objects[0], r102=2).sound) == (None, 1)

    def test_a_title_with_nothing_to_choose_is_as_before(self, tmp_path: Path) -> None:
        source = voiced()
        _, before = written(source)
        after = completed(source, tmp_path).objects
        assert after[2] == before[2]  # one sound track, no subtitles
        assert after[4:] == before[4:]  # the menu and the others

    @pytest.mark.parametrize("stop", [False, True], ids=["followed", "stops"])
    def test_every_block_leads_to_the_end_of_the_title(self, tmp_path: Path, stop: bool) -> None:
        source = voiced(stop=stop)
        _, before = written(source)
        disc = completed(source, tmp_path)
        for index in (0, 1, 3):
            commands = disc.objects[index]
            ends = before[index][before[index].index(hdmv.play_pl(index + 1)) + 1 :]
            ends = ends or [hdmv.move(SUBTITLE_REGISTER + 1, 0)]
            assert commands[-len(ends) :] == ends
            for sound in HEARD:
                for subtitle in (0, kept(2), kept(4), kept(0)):
                    played = run(commands, r100=subtitle, r102=sound)
                    assert after_playing(commands, played.position) == len(commands) - len(ends)

    def test_a_chapter_plays_the_choice_too(self, tmp_path: Path) -> None:
        disc = completed(voiced([*SOUNDS, button("chapter", "chapter:4:2")]), tmp_path)
        index = disc.chapters[("4", 2)]
        for register, track in ((0, 1), (2, 2)):
            played = run(disc.objects[index], r102=register)
            assert (heard(disc, played), played.mark) == (track, 1)
        # one copy for the same order, from the start or from the chapter
        assert run(disc.objects[index], r102=2).playlist == run(disc.objects[3], r102=2).playlist

    def test_after_a_link_that_chose_the_sound(self, tmp_path: Path) -> None:
        source = program(
            [button("french", "title:1", audio=2)], tracks=(2,), own={1: 1}, sounds=(2,)
        )
        disc = completed(source, tmp_path)
        streams = kit_nav.STREAMS_REG
        played = run(disc.objects[0], r102=2, **{f"r{streams}": 1})
        assert heard(disc, played) == 2
        assert played.registers[streams] == 0
        # the link asked for the sound alone, which hides the subtitles: left as they are
        assert played.shown is False
        # started another way, the title shows its own
        assert shown(disc, run(disc.objects[0], r102=2)) == 1

    def test_a_copy_lists_the_chosen_tracks_first(self, tmp_path: Path) -> None:
        disc = completed(voiced(), tmp_path)
        playlists = disc.root / "BDMV" / "PLAYLIST"
        original = (playlists / "00001.mpls").read_bytes()
        copy = run(disc.objects[0], r102=3).playlist
        assert order_of(disc, copy, "audio") == [3, 1, 2]
        assert order_of(disc, copy) == [2, 1, 3, 4]  # its own subtitles, the second, first
        data = (playlists / f"{copy:05d}.mpls").read_bytes()
        assert len(data) == len(original) and data != original
        before, after = bdparse.parse_mpls(original), bdparse.parse_mpls(data)
        assert after["marks"] == before["marks"]
        (old,), (new,) = before["items"], after["items"]
        assert {k: v for k, v in new.items() if k != "streams"} == {
            k: v for k, v in old.items() if k != "streams"
        }
        assert new["streams"][0] == old["streams"][0]  # the video
        assert sorted(new["streams"], key=lambda s: s["pid"]) == sorted(
            old["streams"], key=lambda s: s["pid"]
        )
        backup = disc.root / "BDMV" / "BACKUP" / "PLAYLIST" / f"{copy:05d}.mpls"
        assert backup.read_bytes() == data
        assert (playlists / "00001.mpls").read_bytes() == original  # untouched

    def test_a_disc_whose_buttons_choose_no_sound_after_the_first(self, tmp_path: Path) -> None:
        """Nothing to keep: the first track, or one that no title has."""
        buttons = [button("original", "audio:1"), button("fifth", "audio:5")]
        buttons.append(button("play", "title:1", audio=1))
        source = program(buttons, tracks=(0, 0), sounds=(2, 2))
        before = written(source)
        disc = completed(source, tmp_path)
        assert (disc.buttons, disc.objects) == before
        assert len(list((disc.root / "BDMV" / "PLAYLIST").glob("*.mpls"))) == 2

    #: Movies of 3, 2, 1 and 2 sound tracks, the last one alone with subtitles.
    FIRST_AND_THIRD = (button("original", "menu:main", audio=1), button("third", "audio:3"))

    @pytest.mark.parametrize("chosen", [0, 1, 3], ids=["nothing", "the first", "the third"])
    def test_the_first_track_is_asked_for_once_chosen_over_a_movie(
        self, tmp_path: Path, chosen: int
    ) -> None:
        """A pop-up menu asks for a track by its place in the PlayList that plays, where the first
        one may be the second: the player keeps that number, and a movie that has none of the other
        tracks chosen would play its second one. It would also be left with the number of a track
        that it does not have, where the checks promise its first one.
        """
        source = program([], tracks=(0, 0, 0, 2), own={4: 2}, sounds=(3, 2, 1, 2))
        source.titles[0].popup_buttons = list(self.FIRST_AND_THIRD)
        _, before = written(source)
        disc = completed(source, tmp_path)
        for index in (1, 3):
            played = run(disc.objects[index], r102=chosen)
            assert played.sound == (1 if chosen else None)
            assert played.playlist == index + 1 or index == 3
        assert run(disc.objects[0], r102=chosen).sound == (1 if chosen else None)  # by its place
        # asking for a sound hides the subtitles: the movie sets its own after it
        assert starting(disc, 3, r102=chosen) == 2
        assert disc.objects[2] == before[2]  # one track only: nothing to ask for

    def test_a_track_that_the_next_movie_does_not_have_without_a_choice_of_the_first(
        self, tmp_path: Path
    ) -> None:
        """The buttons of the bar may offer the second and the third sounds alone."""
        source = program([], tracks=(0, 0, 0), sounds=(3, 2, 3))
        source.titles[0].popup_buttons = [button("b", "audio:2"), button("c", "audio:3")]
        disc = completed(source, tmp_path)
        for chosen, listed in ((0, None), (2, "copy"), (3, "itself")):
            played = run(disc.objects[1], r102=chosen)
            assert played.sound == (1 if chosen else None)
            assert (played.playlist == 2) == (listed != "copy")
        # a movie that has them all is as on any disc: nothing more to ask for
        assert disc.objects[2].count(hdmv.set_streams(audio=1)) == 2

    def test_the_same_buttons_in_a_menu_of_the_disc(self, tmp_path: Path) -> None:
        """No movie plays then: the first track is asked for by its own number."""
        source = program(list(self.FIRST_AND_THIRD), tracks=(0, 0), sounds=(3, 2))
        _, before = written(source)
        disc = completed(source, tmp_path)
        assert disc.objects[0] != before[0]
        assert disc.objects[1:] == before[1:]


class TestAsBefore:
    """A disc that only shows the first track of its titles is written as it was."""

    def test_a_disc_whose_buttons_choose_no_subtitle(self, tmp_path: Path) -> None:
        buttons = [button("play", "title:1"), button("audio", "audio:2")]
        source = program(buttons, own={1: 1})
        before = written(source)
        disc = completed(source, tmp_path)
        assert (disc.buttons, disc.objects) == before
        assert len(list((disc.root / "BDMV" / "PLAYLIST").glob("*.mpls"))) == 3

    def test_choices_of_the_first_track_and_none(self, tmp_path: Path) -> None:
        """The number is enough: the choices follow the title's own setting, as in 0.16.0."""
        source = program(
            [button("first", "subtitle:1"), button("none", "subtitle:off")], own={1: 1}
        )
        _, before = written(source)
        disc = completed(source, tmp_path)
        assert disc.objects[0] == [
            before[0][0],
            hdmv.if_equal(SUBTITLE_REGISTER, SUBTITLES_OFF),
            hdmv.set_subtitles(0),
            hdmv.if_equal(SUBTITLE_REGISTER, 1),
            hdmv.set_subtitles(1),
            *before[0][1:],
        ]
        assert len(list((disc.root / "BDMV" / "PLAYLIST").glob("*.mpls"))) == 3

    def test_bdmvkit_is_restored_even_after_an_error(self, tmp_path: Path) -> None:
        link, objects = kit_nav.Navigation.link, kit_nav.Navigation.objects
        with remembered_streams(tmp_path):
            assert kit_nav.Navigation.link is not link
        assert (kit_nav.Navigation.link, kit_nav.Navigation.objects) == (link, objects)
        with pytest.raises(RuntimeError), remembered_streams(tmp_path):
            written(program(SETUP))  # its copies would go into a folder without PlayLists
            raise RuntimeError("write failed")
        assert (kit_nav.Navigation.link, kit_nav.Navigation.objects) == (link, objects)
        assert list(tmp_path.iterdir()) == []

    def test_the_registers_are_not_ones_that_bdmvkit_uses(self) -> None:
        registers = {name: getattr(kit_nav, name) for name in dir(kit_nav) if name.endswith("_REG")}
        assert registers  # the names have not changed
        # the one after SUBTITLE_REGISTER takes the MOVE that changes nothing
        assert max(registers.values()) < SUBTITLE_REGISTER < SUBTITLE_REGISTER + 1 < AUDIO_REGISTER
        assert AUDIO_REGISTER < 4096

    def test_disc_writes_its_navigation_with_the_completed_class(self) -> None:
        """``bdmvkit.disc`` imports the class by name: the same class, completed in place."""
        disc = pytest.importorskip("bdmvkit.disc")
        assert disc.Navigation is kit_nav.Navigation


class TestCopies:
    def test_each_order_once_numbered_after_the_playlists_of_bdmvkit(self, tmp_path: Path) -> None:
        disc = completed(program([*SETUP, button("chapter", "chapter:1:2")]), tmp_path)
        names = sorted(p.name for p in (disc.root / "BDMV" / "PLAYLIST").glob("*.mpls"))
        # titles 1 to 3 (the third PlayList is title 3's here), the menu is 4: copies from 5
        assert names == [f"{n:05d}.mpls" for n in (1, 2, 3, 5, 6, 7)]
        assert order_of(disc, 5) != order_of(disc, 6)

    def test_a_copy_is_the_playlist_with_its_subtitle_tracks_in_another_order(
        self, tmp_path: Path
    ) -> None:
        disc = completed(program(SETUP), tmp_path)
        playlists = disc.root / "BDMV" / "PLAYLIST"
        original = (playlists / "00001.mpls").read_bytes()
        copy = run(disc.objects[0], r100=kept(4)).playlist
        data = (playlists / f"{copy:05d}.mpls").read_bytes()
        assert len(data) == len(original) and data != original
        before, after = bdparse.parse_mpls(original), bdparse.parse_mpls(data)
        assert after["marks"] == before["marks"]
        (old,), (new,) = before["items"], after["items"]
        assert {k: v for k, v in new.items() if k != "streams"} == {
            k: v for k, v in old.items() if k != "streams"
        }
        assert new["streams"][:2] == old["streams"][:2]  # video and audio
        assert sorted(new["streams"], key=lambda s: s["pid"]) == old["streams"]
        backup = disc.root / "BDMV" / "BACKUP" / "PLAYLIST" / f"{copy:05d}.mpls"
        assert backup.read_bytes() == data
        assert (playlists / "00001.mpls").read_bytes() == original  # untouched

    def test_what_they_list_is_told_once_the_objects_are_written(self, tmp_path: Path) -> None:
        """The buttons of a pop-up menu ask for a track by its place in the PlayList that plays:
        they are written with it, before the files of the copies are there."""
        source = voiced([*SOUNDS, button("chapter", "chapter:1:2")])
        root = folder_of(source, tmp_path / "disc")
        playlists = root / "BDMV" / "PLAYLIST"
        with remembered_streams(root) as relisted:
            navigation = kit_nav.Navigation(source)
            for each in source.buttons():
                navigation.button(each)
            assert relisted == {}
            navigation.objects()
            told = dict(relisted)
            kit_nav.Navigation(source).objects()  # another navigation of the same disc
            assert relisted == told
            assert len(list(playlists.iterdir())) == 4  # those of the titles, as yet
        assert relisted == told
        assert {f"{number:05d}.mpls" for number in told} == {
            path.name for path in playlists.iterdir()
        } - {f"{number:05d}.mpls" for number in (1, 2, 3, 4)}
        disc = Disc(root, [], [], {})
        for number, (playlist, sound, subtitle) in told.items():
            assert sound or subtitle  # or it would be the PlayList that it copies
            assert order_of(disc, number, "audio") == list(
                sound or order_of(disc, playlist, "audio")
            )
            assert order_of(disc, number) == list(subtitle or order_of(disc, playlist))

    def test_a_disc_without_a_copy_tells_of_none(self, tmp_path: Path) -> None:
        source = program([button("first", "subtitle:1")], own={1: 1})
        root = folder_of(source, tmp_path / "disc")
        with remembered_streams(root) as relisted:
            written(source)
        assert relisted == {}

    def test_an_order_that_is_not_one_of_the_tracks_is_refused(self, tmp_path: Path) -> None:
        source = program(SETUP)
        root = folder_of(source, tmp_path / "disc")
        with pytest.raises(ValueError, match="subtitle tracks"), remembered_streams(root):
            written(source)
            for folder in ("BDMV/PLAYLIST", "BDMV/BACKUP/PLAYLIST"):
                (root / folder / "00001.mpls").write_bytes(
                    (root / folder / "00003.mpls").read_bytes()  # no subtitles
                )


def test_off_is_no_track_number_and_has_no_byte_of_ones() -> None:
    """The buttons write it into the IG stream of their menu, which ffmpeg does not know: with
    0xFFFF it took the stream for MPEG audio, and found a sound track that is not there (the
    qualification disc with music, whose check then read it).
    """
    assert SUBTITLES_OFF > 255
    assert 0xFF not in SUBTITLES_OFF.to_bytes(4, "big")
