"""The option ``--popup``, checklist W of ``docs/QUALIFICATION.md`` against the menu that the disc
has, the other places of the document that speak of it, and the parts of
``tools/qualification_popup.py`` that need no ffmpeg.

The project and the plan are in ``test_qualification_popup.py``; the disc is really made, and read
by the judges, in ``tests/integration/test_qualification_popup.py``. The checklist tells which keys
of the remote to press: they are followed here in the menu of the plan, arrow by arrow, so that
nobody is sent to the wrong button in front of a player. What a player does is only said as a
sentence: one player went through it, its chapter buttons since they were corrected.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.plan import ButtonPlan, DestinationKind, DiscPlan, MenuPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.diagnostics.popup import check_carried, check_page
from bdstyler.diagnostics.semantics import Check as Judged
from bdstyler.models import FPS_23_976, TextElement

from ..diagnostics.popup_support import menu_clip, play_popup
from ..integration.qualification_tools_support import loaded_tool
from .qualification_support import load_tool, make_sources, media

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
JUDGES = ROOT / "src" / "bdstyler" / "diagnostics"
FLAGS = ("copy", "music", "interlaced", "fields", "keep-audio", "loudness", "bitmap-subtitles",
         "subtitle-formats", "image-buttons", "thumbnails", "chapter-menus")  # fmt: skip
ROWS = 20


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_popup.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_popup.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


@pytest.fixture
def plan(sources: q.QualificationSources) -> DiscPlan:
    return compile_project(q.build_project(sources, **media(sources, FPS_23_976), popup=True))


# --------------------------------------------------------------------------- #
# The option
# --------------------------------------------------------------------------- #
def parsed(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options that ``--popup`` meets, as the main script declares them."""
    parser = argparse.ArgumentParser()
    for name in FLAGS:
        parser.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--cadence", choices=["25", "29.97"])
    parser.add_argument("--subtitle-look", choices=["low", "high"])
    parser.add_argument("--video-format", choices=["1080", "720"], default="1080")
    tool.add_arguments(parser)
    return parser.parse_args(arguments)


class TestOptions:
    def test_the_default_is_the_disc_that_it_always_was(self, tool: ModuleType) -> None:
        args = parsed(tool)
        assert tool.selected(args) is False and tool.refusal(args) is None

    @pytest.mark.parametrize("size", ["1080", "720"])
    def test_the_option_asks_for_the_disc_and_goes_with_both_sizes(
        self, tool: ModuleType, size: str
    ) -> None:
        args = parsed(tool, "--popup", "--video-format", size)
        assert tool.selected(args) is True and tool.refusal(args) is None

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        args = parsed(tool, "--copy", "--music", "--loudness", "--cadence", "25")
        assert tool.refusal(args) is None

    @pytest.mark.parametrize(
        ("other", "named"),
        [
            *(([f"--{name}"], f"--{name}") for name in FLAGS),
            (["--cadence", "25"], "--cadence"),
            (["--cadence", "29.97"], "--cadence"),
            (["--subtitle-look", "low"], "--subtitle-look"),
            (["--subtitle-look", "high"], "--subtitle-look"),
        ],
    )
    def test_each_option_it_does_not_go_with_is_named(
        self, tool: ModuleType, other: list[str], named: str
    ) -> None:
        why = tool.refusal(parsed(tool, "--popup", *other))
        assert why is not None and why.startswith(f"--popup does not go with {named}: ")
        assert "must be tried alone" in why and "--video-format 720" in why

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        why = tool.refusal(parsed(tool, "--popup", "--loudness", "--copy"))
        assert why is not None and "does not go with --copy:" in why

    def test_the_720p_disc_does_not_refuse_it(self) -> None:
        for hd720 in loaded_tool("qualification_720.py"):
            args = argparse.Namespace(popup=True, video_format="720", cadence=None)
            args.copy = args.music = args.interlaced = args.fields = False
            assert hd720.refusal(args) is None

    def test_the_help_says_what_it_is_and_how_little_was_tried(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for wanted in (
            "--popup",
            "pop-up menu",
            "Pop-up key",
            "experimental",
            "tried on one player",
            "the bonus has none",
            "--video-format 720",
        ):
            assert wanted in text, wanted


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
class TestAnnounced:
    def test_the_disc_announces_the_menu_of_the_movie_once(
        self, tool: ModuleType, plan: DiscPlan
    ) -> None:
        check = tool.check_announced(plan)
        assert check.ok and check.detail == "popup.experimental (Film d'essai)"

    def test_a_disc_made_without_the_option_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        check = tool.check_announced(
            compile_project(q.build_project(sources, **media(sources, FPS_23_976)))
        )
        assert not check.ok and check.detail == "no warning"

    def test_a_menu_on_the_bonus_or_none_on_the_movie_fails(
        self, tool: ModuleType, plan: DiscPlan
    ) -> None:
        film, bonus = plan.titles
        assert not tool.check_announced(
            replace(plan, titles=(film, replace(bonus, popup=film.popup)))
        ).ok
        assert not tool.check_announced(replace(plan, titles=(replace(film, popup=None), bonus))).ok

    @pytest.mark.parametrize(
        "code",
        [
            "popup.experimental",  # twice
            "popup.no_buttons",
            "popup.audio_out_of_range",
            "popup.subtitle_out_of_range",
            "popup.background_ignored",
            "popup.video_size",
        ],
    )
    def test_any_other_word_of_the_plan_about_the_menu_fails_and_is_named(
        self, tool: ModuleType, plan: DiscPlan, code: str
    ) -> None:
        source = (ROOT / "src" / "bdstyler" / "bdmv" / "plan.py").read_text(encoding="utf-8")
        assert f'"{code}"' in source  # a code that the plan has
        note = next(w for w in plan.warnings if w.code == tool.ANNOUNCED)
        extra = replace(note, code=code)
        check = tool.check_announced(replace(plan, warnings=[*plan.warnings, extra]))
        assert not check.ok and f"{code} (Film d'essai)" in check.detail

    def test_the_other_warnings_of_the_disc_say_nothing_of_the_menu(
        self, tool: ModuleType, plan: DiscPlan
    ) -> None:
        others = [w for w in plan.warnings if w.code != tool.ANNOUNCED]
        assert others and not [w for w in others if w.code.startswith(tool.CODES)]


def playlist(clip: str | None = None) -> dict[str, Any]:
    """What ``bdparse`` reads of a PlayList that matters here: its sub-path, if it has one."""
    paths = [] if clip is None else [{"type": 3, "items": [{"clip": clip}]}]
    return {"subpaths": paths}


#: A disc whose movie has two PlayLists and a menu in each; the bonus and a menu have none.
READ = {
    "playlists": {
        "00001": playlist("00006"),
        "00002": playlist(),
        "00003": playlist(),
        "00006": playlist("00007"),
    }
}
JUDGED = [
    Judged(True, "title 1: PlayList 00001: lets the pop-up key work"),
    Judged(
        True, "title 1: clip 00006: 33 pictures on the screen, one button each, none on another"
    ),
    Judged(True, "title 1: clip 00006: 37 buttons, no number and no number key given twice"),
    Judged(True, "title 1: clip 00006: each arrow leads to a button of another group, or nowhere"),
    Judged(True, "title 1: clip 00006: 4 relays, each behind its button, that no key reaches"),
    Judged(True, "title 1: the menu of clip 00007 looks like that of clip 00006"),
    Judged(True, "title 2: no pop-up menu"),
    Judged(True, "clip 00006: a menu alone, read whole (no EP table)"),
    Judged(True, "main menu: 6 buttons (expected 6)"),  # a menu of the disc: not of the line
]


class TestJudged:
    def test_the_line_counts_the_checks_of_the_menu_and_says_where_it_is(
        self, tool: ModuleType
    ) -> None:
        check = tool.check_judged(JUDGED, READ)
        assert check.ok
        assert check.detail == (
            "8 checks out of 8; PlayLists 00001, 00006, their menus in clips 00006 to 00007"
        )

    def test_a_check_of_the_menu_that_fails_fails_the_line_and_is_quoted(
        self, tool: ModuleType
    ) -> None:
        wrong = [*JUDGED, Judged(False, "pop-up menu of title 1 / 'English': plays sound track 2")]
        check = tool.check_judged(wrong, READ)
        assert not check.ok
        assert check.detail.startswith("8 checks out of 9; ")
        assert check.detail.endswith("; pop-up menu of title 1 / 'English': plays sound track 2")

    def test_a_check_of_something_else_that_fails_is_not_of_this_line(
        self, tool: ModuleType
    ) -> None:
        wrong = [*JUDGED, Judged(False, "title 1: 4 chapters (expected 4)")]
        assert tool.check_judged(wrong, READ).ok  # another line of the sheet says it

    def test_a_disc_whose_playlists_have_no_menu_fails(self, tool: ModuleType) -> None:
        nowhere = {"playlists": {"00001": playlist(), "00002": playlist()}}
        for judged in ([], [Judged(True, "title 1: no pop-up menu")]):
            check = tool.check_judged(judged, nowhere)
            assert not check.ok and "no PlayList has a pop-up menu" in check.detail

    def test_the_words_that_the_line_looks_for_are_those_of_the_judge(
        self, tool: ModuleType
    ) -> None:
        text = "".join(
            (JUDGES / name).read_text(encoding="utf-8") for name in ("semantics.py", "popup.py")
        )
        assert [words for words in tool.JUDGED if words not in text] == []

    def test_whatever_the_judge_says_of_the_menu_and_its_clip_is_of_the_line(
        self, tool: ModuleType
    ) -> None:
        """A check that none of the words finds would fail without the line saying it."""
        info, stream = menu_clip([[], []], {1: []})
        read = play_popup({"items": [{"streams": []}]}, "00006")
        disc = {"clips": {"00006": info}, "streams": {"00006": stream}}
        said = [
            *check_carried("00001", read, disc),
            *check_page("00006", stream, (1920, 1080)),
        ]
        assert len(said) == 12
        lost = [text for _, text in said if not any(words in text for words in tool.JUDGED)]
        assert lost == []

    @pytest.mark.parametrize(
        ("numbers", "said"),
        [
            ([], ""),
            (["00001"], "00001"),
            (["00006", "00001"], "00001, 00006"),
            (["00010", "00009", "00008"], "00008 to 00010"),
            (["00001", "00006", "00007", "00007", "00012"], "00001, 00006 to 00007, 00012"),
        ],
    )
    def test_the_names_of_the_files(self, tool: ModuleType, numbers: list[str], said: str) -> None:
        assert tool.names_of(numbers) == said


class TestConstants:
    def test_the_markers_of_the_sheet_are_those_of_the_grid(self, tool: ModuleType) -> None:
        assert (tool.START, tool.END) == ("<!-- popup -->", "<!-- /popup -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    def test_the_banner_of_the_sheet(self, tool: ModuleType) -> None:
        banner = tool.banner()
        text = " ".join(banner)
        for wanted in ("`--popup`", "since 2.4.0", "experimental", "tried on one player",
                       "Pop-up key", "The bonus has none", "checklist W"):  # fmt: skip
            assert wanted in text, wanted
        assert banner[-1] == ""  # a blank line before what follows


# --------------------------------------------------------------------------- #
# The sheet, in the main script
# --------------------------------------------------------------------------- #
@pytest.fixture
def main(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "make_qualification_disc.py")


def sheet_of(
    main: ModuleType, folder: Path, monkeypatch: pytest.MonkeyPatch, **options: bool
) -> str:
    monkeypatch.setattr(main, "run", lambda command, **options: "ffmpeg version test\n")
    monkeypatch.setattr(main, "tool", lambda name: name)
    sheet = main.write_sheet(
        folder,
        None,
        [main.Check("a check", True, "ok")],
        q.QUICK,
        draft=False,
        elapsed=3.0,
        made=datetime(2026, 12, 22, 14, 0),
        stamp="marque",
        **options,
    )
    text: str = sheet.read_text(encoding="utf-8")
    return text


def sections(sheet: str) -> list[str]:
    return re.findall(r"^### ([A-Z])\. ", sheet, flags=re.MULTILINE)


class TestTheMainScript:
    def test_the_sheet_of_the_disc_has_its_banner_and_checklist_w_after_the_grid(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch, popup=True)
        assert "**Pop-up menu over the movie** (`--popup`" in text
        assert sections(text) == ["A", "B", "C", "D", "E", "F", "W"]
        assert text.index("**Pop-up menu over the movie**") < text.index("| Item | Value |")
        rows = [line.split(" | ")[0] for line in text.splitlines() if re.match(r"\| W\d", line)]
        assert rows == [f"| W{k}" for k in range(1, ROWS + 1)]
        assert "| Button | Keys, from the bar just opened |" in text  # the keys are in the sheet

    def test_a_720p_disc_with_the_menu_has_both_banners_and_both_checklists(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch, popup=True, video720=True)
        assert "`--video-format 720`, experimental" in text and "(`--popup`, since 2.4.0" in text
        assert sections(text) == ["A", "B", "C", "D", "E", "F", "L", "W"]

    def test_the_usual_sheet_has_none_of_it(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch)
        assert sections(text) == ["A", "B", "C", "D", "E", "F"]
        assert "--popup" not in text.split("## Player")[0]

    def test_the_usage_of_the_script_says_what_goes_together(self, main: ModuleType) -> None:
        text = " ".join((main.__doc__ or "").split())
        assert "| --popup [--video-format 720] |" in text
        assert "``--popup``: the movie has the pop-up menu" in text and "checklist W)" in text


# --------------------------------------------------------------------------- #
# The checklist W
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- popup -->") : text.index("<!-- /popup -->")]


def rows() -> dict[str, list[str]]:
    """The cells of each row of the checklist, by its number."""
    found = {}
    for line in block().splitlines():
        if re.match(r"\| W\d+ \|", line):
            cells = [cell.strip() for cell in line.split("|")[1:-1]]
            found[cells[0]] = cells
    return found


def popup_of(plan: DiscPlan) -> MenuPlan:
    popup = plan.titles[0].popup
    assert popup is not None
    return popup


def walk(popup: MenuPlan, keys: str) -> list[ButtonPlan]:
    """The buttons that the arrows of ``keys`` select, one after the other, from the menu just
    opened. An arrow that leads nowhere is an error here: no row asks for one."""
    buttons = {button.id: button for button in popup.buttons}
    here, passed = buttons[popup.default_button], []
    for key in keys.replace(" ", ""):
        around = here.neighbors
        to = {"→": around.right, "←": around.left, "↓": around.down, "↑": around.up}[key]
        assert to is not None and to != here.id, f"{key} leads nowhere from {here.label!r}"
        here = buttons[to]
        passed.append(here)
    return passed


def selected(popup: MenuPlan, keys: str) -> ButtonPlan:
    """The button that ``keys`` lead to; without any, the one selected as the menu opens."""
    passed = walk(popup, keys)
    if passed:
        return passed[-1]
    return next(button for button in popup.buttons if button.id == popup.default_button)


def subject(button: ButtonPlan) -> str:
    """What the table of the checklist says of a button, between its brackets."""
    if button.audio is not None:
        return "sound"
    if button.subtitle is not None:
        return "subtitles" if button.subtitle else "no subtitles"
    if button.jump is None:
        return "close"
    if button.jump.kind is DestinationKind.TITLE:
        return "from the start" if button.jump.number == 1 else "video"
    return "main menu" if button.jump.kind is DestinationKind.MENU else "chapter"


class TestTheKeys:
    """The keys that the checklist says to press, followed in the menu that the disc has."""

    def test_the_table_leads_to_every_button_of_the_menu_in_its_order(self, plan: DiscPlan) -> None:
        popup = popup_of(plan)
        table = re.findall(r'^\| "([^"]+)" \(([^)]+)\) \| ([^|]+) \|', block(), flags=re.MULTILINE)
        assert [(name, about) for name, about, _ in table] == [
            (button.label, subject(button)) for button in popup.buttons
        ]
        for (name, _, keys), button in zip(table, popup.buttons, strict=True):
            assert selected(popup, keys.replace("none", "")).id == button.id, name

    def test_each_button_that_a_row_says_to_press_is_where_its_keys_lead(
        self, plan: DiscPlan
    ) -> None:
        popup, found = popup_of(plan), 0
        for number, (_, do, *_) in rows().items():
            for name, keys in re.findall(r'"([^"]+)" \(([→←↓↑ ]*)OK\)', do):
                assert selected(popup, keys).label == name, (number, name, keys)
                found += 1
        assert found >= 20  # the pattern reads the rows: each asks for a few buttons

    def test_the_rows_say_the_keys_of_the_right_line_when_a_name_is_on_two(
        self, plan: DiscPlan
    ) -> None:
        """The names "Français" and "English" are on the line of the sounds and on that of the
        subtitles."""
        popup = popup_of(plan)
        kinds = {
            "W5": ["sound"], "W6": ["sound"], "W7": ["subtitles"] * 2,
            "W8": ["sound", "no subtitles"], "W9": ["subtitles", *["chapter"] * 3],
            "W12": ["main menu", "sound", "sound", *["subtitles"] * 3, "chapter"],
        }  # fmt: skip
        for number, wanted in kinds.items():
            keys = re.findall(r'"[^"]+" \(([→←↓↑ ]*)OK\)', rows()[number][1])
            assert [subject(selected(popup, each)) for each in keys] == wanted, number

    def test_the_round_of_every_button_goes_through_the_names_that_the_row_expects(
        self, plan: DiscPlan
    ) -> None:
        _, do, expected, *_ = rows()["W2"]
        popup = popup_of(plan)
        passed = walk(popup, "".join(re.findall("[→←↓↑]", do)))
        assert [button.label for button in passed] == re.findall('"([^"]+)"', expected)
        assert {button.id for button in passed} == {button.id for button in popup.buttons}
        lines = sorted({button.rect.y for button in popup.buttons})
        assert (passed[-2].rect.y, passed[-1].rect.y) == (lines[0], lines[-1])  # the wrap

    def test_the_menu_is_what_the_section_says(self, sources: q.QualificationSources) -> None:
        project = q.build_project(sources, **media(sources, FPS_23_976), popup=True)
        menu = project.titles[0].popup
        assert menu is not None
        text = " ".join(block().split())
        captions = [each.text for each in menu.elements if isinstance(each, TextElement)]
        for name in captions:
            assert f'"{name}" (' in text, name
        assert len({button.rect.y for button in menu.buttons()}) == 5 and "five lines" in text
        assert len(menu.buttons()) == 14 and "fourteen buttons" in text
        assert menu.buttons()[0].style.selected.border_color == "#FFFFFFFF"
        assert "(blue, with a white frame)" in text

    def test_a_remote_with_one_key_for_both_menus_reaches_the_main_menu_as_the_landmarks_say(
        self, plan: DiscPlan
    ) -> None:
        landmarks = " ".join(
            GRID.read_text(encoding="utf-8").split("### A. Recognition")[0].split()
        )
        said = 'press it, then ↑ and OK ("Menu principal")'
        assert "If the remote has one key for both menus" in landmarks and said in landmarks
        assert selected(popup_of(plan), "↑").label == "Menu principal"


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- popup -->"), text.index("<!-- /popup -->")
        assert text.index("### R. ") < start < end < text.index("## 4. After the trials")
        assert "### W. " in text[start:end]

    def test_every_row_says_what_was_tried_on_a_player(self) -> None:
        """One player did W1 to W18, the chapters with the buttons corrected since its first play;
        the last two rows, of buttons that the menu has had since, nobody has tried."""
        lines = [line for line in block().splitlines() if re.match(r"\| W\d+ \|", line)]
        assert list(rows()) == [f"W{k}" for k in range(1, ROWS + 1)] and len(lines) == ROWS
        for line, cells in zip(lines, rows().values(), strict=True):
            assert line.count("|") == 7, line  # six cells, like the other tables
            untried = int(cells[0][1:]) > 18
            said = "Not tried on any player yet" if untried else "Tried on one player (§5)"
            assert cells[3].endswith(said), line
            assert cells[4:] == ["", ""], line
        # the rows that press a chapter, those of the buttons that were corrected (§5)
        pressed = [
            number
            for number, (_, do, *_) in rows().items()
            if re.search(r'chapter "\d" \([→←↓↑ ]+OK\)', do)
        ]
        assert pressed == ["W9", "W12", "W15"]
        assert "**tried on one player**" in block() and "**experimental**" in block()

    def test_the_rows_go_through_what_the_menu_must_do(self) -> None:
        for number, words in {
            "W1": ("The movie goes on", "440 Hz", "Nothing flickers", "no time-out"),
            "W2": ("Do not press OK",),
            "W3": ("The Pop-up key again", "The movie never stops"),
            "W4": ("Nothing else changes", "shows the bar again"),
            "W5": ("880 Hz", "does not start again", "without subtitles"),
            "W6": ("440 Hz again", "If W5 failed", "**Audio** key"),
            "W7": ("EN #k", "DE Nr. k", "FR n° k", "No subtitle at all"),
            "W8": ("the subtitles still there", "no subtitles any more"),
            "W9": (
                "CHAPITRE 3 / 4",
                "0:02:00",
                "The bar closes each time",
                "The tracks stay",
                "if W5 to W8 failed",
                "the bar that stays",
            ),
            "W10": ("The main menu",),
            "W11": ("Lire le film", "880 Hz", "DE Nr. k", "even if W5 to W9 gave", "registers"),
            "W12": ("Film en VO sous-titrée", "440 Hz", "whatever the button", "copy"),
            "W13": ("as soon as the picture", "⏭", "at the first press"),
            "W14": ("Pause", "Note", "Play"),
            "W15": ("At 4:00", "nothing of the bar stays"),
            "W16": ("Bonus", "No bar", "660 Hz"),
            "W17": ("the name of the key", "Disc Menu", "the bar open"),
            "W18": ("firmware",),
        }.items():
            row = " ".join(rows()[number])
            for wanted in words:
                assert wanted in row, (number, wanted)

    def test_the_tracks_and_the_times_are_those_of_the_disc(self, plan: DiscPlan) -> None:
        """The times are those of the real disc (``FULL``), not of a quick one."""
        text = block()
        table = re.findall(r'^\| "(\d)" \(chapter\) \|.*?(\d+):(\d\d)', text, flags=re.MULTILINE)
        said = [(int(name), 60 * int(minutes) + int(seconds)) for name, minutes, seconds in table]
        assert said == [(k + 1, second) for k, second in enumerate(plan.titles[0].chapters)]
        assert q.FULL.film_seconds == 240 and "At 4:00" in text
        for cues, head in (
            (q.film_subtitles_fr(), "FR n° "),
            (q.film_subtitles_en(), "EN #"),
            (q.film_subtitles_de(), "DE Nr. "),
        ):
            assert f"{head}k" in text and f"{head}1 " in cues, head

    def test_the_three_answers_of_a_player_are_told_apart(self) -> None:
        text = " ".join(block().split())
        assert "Three answers to tell apart" in text
        assert "W5 to W8 are made to tell the three answers apart" in text
        for answer in ("the right track", "the wrong one", "nothing"):
            assert f"**{answer}**" in text, answer
        assert "LG BD350" in text and "is not known" in text
        after = GRID.read_text(encoding="utf-8").split(f"* **W1 to W{ROWS}**")[1]
        meanings = " ".join(after.split("* **I1, I2**")[0].split())
        for answer in ("*the right track*:", "*The wrong track*", "*Nothing*:"):
            assert answer in meanings, answer

    def test_the_movie_must_not_end_among_the_rows_that_tell_them_apart(self) -> None:
        """Played again, it starts with the tracks that the buttons asked for, on a copy of the
        PlayList that lists them first: a player that ignores the buttons seems to obey them."""
        text = " ".join(block().split())
        assert q.FULL.film_seconds == 240
        assert "**The movie lasts 4 minutes: do W1 to W8 in one play of it.**" in text
        assert "eject and reinsert the disc, play the movie again and start again at W5" in text


class TestTheOtherPartsOfTheDocument:
    def test_the_introduction_says_how_to_make_the_disc_and_what_it_goes_with(
        self, tool: ModuleType
    ) -> None:
        text = " ".join(GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0].split())
        paragraph = text.split("`--popup` makes")[1].split("## 2. Burning")[0]
        for wanted in ("tried on one player", "experimental", "The bonus has none",
                       "popup.experimental", "checklist W", "without `--draft`",
                       "out\\qualification-popup", "`--popup` goes with `--video-format 720`",
                       "both checklists, L and W", "not what a player shows"):  # fmt: skip
            assert wanted in paragraph, wanted
        refused = paragraph.split("and with no other option:")[1].split("are refused")[0]
        assert re.findall(r"`--([a-z-]+)`", refused) == [
            name.replace("_", "-") for name in tool.NOT_WITH
        ]

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        assert (
            "G to Q and S to U, and W (a 720p disc with a pop-up menu holds two, L and W)" in before
        )
        assert "**W** the one of a disc whose movie has a pop-up menu (`--popup`" in before
        landmarks = " ".join(text.split("### A. Recognition")[0].split())
        assert "made with `--popup`" in landmarks and "(section W)" in landmarks

    def test_the_part_after_the_trials_says_what_to_look_at_first(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert f"* **W1 to W{ROWS}** (`--popup` disc)" in text
        assert text.index("* **U1 to U7") < text.index("* **W1 to W") < text.index("* **I1, I2**")
        paragraph = " ".join(text.split("* **W1 to W")[1].split("* **I1, I2**")[0].split())
        rows_named = [f"**W{k}" for k in (1, 2, 9, 11, 12, 13)]
        said = ["every menu key of the remote", "the size of the movie's picture", "PSR 2"]
        for wanted in (*said, "right all the same", "stays experimental", *rows_named):
            assert wanted in paragraph, wanted
        for file in ("bdmv/popup.py", "bdmv/popup_clip.py", "bdmv/popup_stream.py",
                     "bdmv/stream_memory.py", "core/standard_popup.py",
                     "diagnostics/popup.py", "diagnostics/semantics.py"):  # fmt: skip
            assert f"`{file}`" in paragraph and (ROOT / "src" / "bdstyler" / file).is_file(), file
        for name in ("parts_around", "_streams", "_LINK_MARK", "Program", "_place"):
            assert f"`{name}`" in paragraph, name

    def test_the_names_of_the_code_that_it_points_at_are_there(self) -> None:
        folder = ROOT / "src" / "bdstyler" / "bdmv"
        popup = (folder / "popup.py").read_text(encoding="utf-8")
        for name in ("def _streams(", "_LINK_MARK = ", "def _place("):
            assert name in popup, name
        stream = (folder / "popup_stream.py").read_text(encoding="utf-8")
        for name in ("def parts_around(", "class Program:"):
            assert name in stream, name

    def test_the_guide_sends_whoever_has_a_player_to_this_checklist(self) -> None:
        path = ROOT / "docs" / "advanced-guide" / "10-compatibility-and-limits.md"
        guide = " ".join(path.read_text(encoding="utf-8").split())
        assert "`--popup`" in guide and "checklist W" in guide

    def test_the_architecture_names_the_files_of_the_disc(self) -> None:
        text = " ".join((ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8").split())
        assert "tools/qualification_popup.py its `--popup` variant" in text
        assert "qualification_popup.py ✅ the pop-up menu of the `--popup` disc" in text

    def test_the_results_say_what_one_player_did_and_wait_for_the_other(self) -> None:
        results = GRID.read_text(encoding="utf-8").split("### Discs with a pop-up menu")[1]
        (tried,) = re.findall(r"^\| Panasonic DP-UB150 \|.*$", results, flags=re.MULTILINE)
        assert "**KO** on 2026-12-23: the bar closes, the chapter does not" in tried
        assert "**OK** on 2026-12-25, corrected buttons" in tried
        assert "| LG BD350 | not tried yet |" in results
        # why the chapters failed, and that the player has passed them since
        for wanted in (
            "`POPUP_OFF`, then `LINK_MK`",
            "**Fix**",
            "**Judge**",
            "**Played since**",
        ):
            assert wanted in results, wanted
