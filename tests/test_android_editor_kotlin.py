"""What the Kotlin code of the Android editor asks of the Python core, checked against the core:
the operations and their arguments, the functions of the bridge, the keys of the states and the
lists of choices that it reads; and the texts of the application in each of its languages. The
application is only compiled in the CI: nothing else would notice a name that does not match.
"""

from __future__ import annotations

import inspect
import json
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core import media_import
from bdstyler.models import (
    MAX_SUBTITLE_OFFSET_MS,
    AudioStreamInfo,
    MediaInfo,
    SubtitleStreamInfo,
    VideoStreamInfo,
)

ANDROID = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main"
KOTLIN = ANDROID / "kotlin" / "fr" / "pprriieeuurr" / "bdstyler"
RESOURCES = ANDROID / "res"
LANGUAGES = ("values-fr", "values-de", "values-es", "values-it")


def code(text: str) -> str:
    """Kotlin without its comments; the strings and characters are kept."""
    pieces, position = [], 0
    token = re.compile(r"""//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'""", re.S)
    for match in token.finditer(text):
        pieces.append(text[position : match.start()])
        if not match[0].startswith("/"):
            pieces.append(match[0])
        position = match.end()
    pieces.append(text[position:])
    return "".join(pieces)


def sources() -> Iterator[tuple[str, str]]:
    for file in sorted(KOTLIN.glob("*.kt")):
        yield file.name, code(file.read_text(encoding="utf-8"))


def arguments(text: str, opening: int) -> list[str]:
    """The arguments of the call whose parenthesis is at ``opening``."""
    found, current, depth = [], "", 0
    token = re.compile(r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|.""", re.S)
    for match in token.finditer(text, opening):
        piece = match[0]
        if piece in "([{":
            depth += 1
            if depth == 1:
                continue
        elif piece in ")]}":
            depth -= 1
            if depth == 0:
                break
        elif piece == "," and depth == 1:
            found.append(current)
            current = ""
            continue
        current += piece
    found.append(current)
    return [each.strip() for each in found if each.strip()]


def calls(pattern: str) -> Iterator[tuple[str, list[str]]]:
    """The calls that ``pattern`` finds (up to their parenthesis), with their arguments."""
    for name, text in sources():
        for match in re.finditer(pattern, text):
            if not text[: match.start()].rstrip().endswith("fun"):
                yield name, arguments(text, match.end() - 1)


def literal(argument: str) -> str | None:
    match = re.fullmatch(r'"([\w.$]+)"', argument)
    return match[1] if match else None


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(ANDROID / "python"))
    from bdstyler_android import editor

    return editor


@pytest.fixture
def bridge(editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    from bdstyler_android import bridge

    monkeypatch.setattr(bridge, "_files_dir", tmp_path / "files")
    monkeypatch.setattr(bridge, "_editor", None)
    monkeypatch.setattr(bridge, "_pictures", None)
    return bridge


def edits() -> list[tuple[str, str, dict[str, str]]]:
    """Each change asked by the application: the file, the operation and its arguments."""
    found = []
    for file, given in calls(r"(?<![\w])edit\("):
        operation = literal(given[0])
        assert operation is not None, f"{file}: the operation of {given} is not written out"
        values = {}
        for argument in given[1:]:
            pair = re.match(r'"(\w+)"\s+to\s+(.*)', argument, re.S)
            if pair:
                values[pair[1]] = pair[2]
            else:
                assert re.match(r"(merge|slow|then)\s*=", argument), f"{file}: {argument}"
        found.append((file, operation, values))
    return found


def test_each_change_is_an_operation_of_the_editor_with_its_arguments(
    editor: ModuleType,
) -> None:
    asked = edits()
    assert len(asked) > 40
    for file, operation, values in asked:
        method = getattr(editor.Editor, f"op_{operation}", None)
        assert method is not None, f"{file}: no operation {operation}"
        parameters = [p for p in inspect.signature(method).parameters.values() if p.name != "self"]
        names = {p.name for p in parameters}
        required = {p.name for p in parameters if p.default is p.empty}
        assert set(values) <= names, f"{file}: {operation} takes {names}, given {set(values)}"
        assert required <= set(values), f"{file}: {operation} also needs {required - set(values)}"


def test_the_application_offers_every_operation(editor: ModuleType) -> None:
    offered = {operation for _, operation, _ in edits()}
    existing = {name[3:] for name in dir(editor.Editor) if name.startswith("op_")}
    assert offered == existing


def test_each_field_set_is_a_field_that_the_editor_takes(editor: ModuleType) -> None:
    text = dict(sources())
    fields = {name for names in editor._ELEMENT_FIELDS.values() for name in names}
    written = set(re.findall(r'(?<![\w.])set\("([\w.$]+)"', text["Properties.kt"]))
    assert len(written) > 20
    for field in written:
        expanded = [field.replace("$state", state) for state in ("normal", "selected", "activated")]
        for each in expanded:
            assert each in fields | editor._MENU_FIELDS, each
    for field in re.findall(r'"(background\.\w+)"', text["Editor.kt"]):
        assert field in editor._MENU_FIELDS, field
    assert set(re.findall(r'(?<![\w.])set\("(\w+)"', text["TitlesTab.kt"])) == {
        "name",
        "encoding",
        "deinterlace",
    }
    disc = set(re.findall(r'"(\w+)" to disc\.', text["DiscTab.kt"]))
    disc |= set(re.findall(r'(?<![\w.])set\("(\w+)"', text["DiscTab.kt"]))
    assert disc == set(editor._DISC_FIELDS)


def bridge_calls() -> Iterator[tuple[str, str, int]]:
    for file, given in calls(r"Core\.call\("):
        if (name := literal(given[1])) is not None:
            yield file, name, len(given) - 2
    for pattern in (r"(?<![\w.])call\(", r"\.callAttr\("):
        for file, given in calls(pattern):
            if (name := literal(given[0])) is not None:
                yield file, name, len(given) - 1


def test_each_function_called_is_a_function_of_the_bridge(bridge: ModuleType) -> None:
    asked = list(bridge_calls())
    assert {name for _, name, _ in asked} >= {"compile_project", "editor_edit", "editor_picture"}
    for file, name, count in asked:
        function = getattr(bridge, name, None)
        assert function is not None, f"{file}: no function {name}"
        parameters = inspect.signature(function).parameters.values()
        required = sum(1 for p in parameters if p.default is p.empty)
        assert required <= count <= len(parameters), f"{file}: {name} with {count} arguments"


# --------------------------------------------------------------------------- #
# The states and choices
# --------------------------------------------------------------------------- #
def probe(path: Path) -> MediaInfo:
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=6, language="fre")],
        subtitles=[SubtitleStreamInfo(index=2, codec="subrip", language="fre")],
    )


def rich_answers(bridge: ModuleType, folder: Path) -> dict[str, Any]:
    """Answers of the bridge holding everything that the application reads."""

    def edit(operation: str, **values: Any) -> dict[str, Any]:
        response = json.loads(bridge.editor_edit(operation, json.dumps(values), ""))
        assert response["error"] is None, response["error"]
        return response

    bridge.editor_new("movie", "")
    state = json.loads(bridge.editor_state())["state"]
    menu = state["menus"][0]["id"]
    video = folder / "film.mkv"
    video.write_bytes(b"x")
    edit("add_videos", paths=[str(video)])
    for kind in ("text", "shape", "button"):
        edit("add_element", menu_id=menu, kind=kind)
    edit("add_element", menu_id=menu, kind="image", path=str(folder / "lost.png"))
    title = json.loads(bridge.editor_state())["state"]["titles"][0]["id"]
    edit("add_chapter", title_id=title, time="00:01:00.000")
    response = edit("set_name", name="Contract")
    pictures = json.loads(bridge.editor_pictures(menu, "normal"))
    check = json.loads(bridge.editor_check(str(folder / "work")))
    [recovery] = json.loads(bridge.editor_recoverable())
    written = json.loads(bridge.editor_write_copy(str(folder / "work")))
    return {
        "response": {**response, **written},
        "state": response["state"],
        "picture": next(iter(pictures.values())),
        "check": check,
        "recovery": recovery,
        "choices": json.loads(bridge.editor_choices()),
    }


def merged(dicts: list[dict[str, Any]]) -> set[str]:
    assert dicts, "nothing to compare with"
    return {key for each in dicts for key in each}


def test_each_key_read_is_a_key_that_the_core_writes(
    bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(media_import, "probe_media", probe)
    answers = rich_answers(bridge, tmp_path)
    state, choices = answers["state"], answers["choices"]
    elements = [element for menu in state["menus"] for element in menu["elements"]]
    buttons = [element for element in elements if element["kind"] == "button"]
    titles = state["titles"]
    lists = [value for value in choices.values() for value in value]
    items = merged(
        [
            *state["missing"],
            *state["issues"],
            *state["palette"],
            *state["variants"],
            *[chapter for title in titles for chapter in title["chapters"]],
            *[track for title in titles for track in title["audio"]],
            *[track for title in titles for track in title["subtitles"]],
            *lists,
            answers["recovery"],
        ]
    )
    known = {
        "state": set(state),
        "disc": set(state["disc"]),
        "action": set(state["first_play"]),
        "menu": merged(state["menus"]),
        "background": merged([menu["background"] for menu in state["menus"]]),
        "element": merged(elements),
        "font": merged([element["font"] for element in elements if "font" in element]),
        "style": merged([button["style"] for button in buttons]),
        "look": merged([button["style"]["normal"] for button in buttons]),
        "navigation": merged([button["navigation"] for button in buttons]),
        "title": merged(titles),
        "it": items,
        "choices": set(choices),
        "check": set(answers["check"]),
        "room": set(answers["check"]["room"]),
        "response": set(answers["response"]),
        "picture": set(answers["picture"]) | {"error"},
    }
    reads = re.compile(
        r"\b(\w+)\??\.(?:getString|getInt|getBoolean|getLong|getJSONObject|getJSONArray|"
        r'optJSONObject|optJSONArray|stringOrNull|intOrNull|isNull|has|list)\("(\w+)"'
    )
    found = 0
    for file, text in sources():
        if file not in ("EditorState.kt", "Editor.kt"):
            continue
        for receiver, key in reads.findall(text):
            found += 1
            assert receiver in known, f"{file}: {receiver}.{key}: what is {receiver}?"
            assert key in known[receiver], f"{file}: {receiver} has no {key}"
    assert found > 80


def test_each_list_of_choices_asked_exists(editor: ModuleType) -> None:
    reads = re.compile(r'choices\.list\("(\w+)"\)')
    asked = {name for _, text in sources() for name in reads.findall(text)}
    asked |= set(re.findall(r'Triple\(R\.string\.\w+, "(\w+)"', dict(sources())["DiscTab.kt"]))
    asked.discard("templates")  # parsed apart, with their descriptions
    asked.discard("languages")
    assert len(asked) > 10
    assert asked <= set(editor.choices())


def test_the_disc_screen_offers_the_video_format_and_the_rates_of_that_format(
    editor: ModuleType,
) -> None:
    """EXPERIMENTAL 720p: the rate list that the screen shows is the one of the format it shows."""
    text = dict(sources())
    assert '"video_format" to disc.videoFormat' in text["DiscTab.kt"]
    assert 'disc.getString("video_format")' in text["EditorState.kt"]
    # the rate row reads the list named after the format, not the 1080 list that it always was
    assert re.search(
        r'Triple\(R\.string\.disc_rate, "frame_rates_\$\{disc\.videoFormat\}", "frame_rate" to ',
        text["DiscTab.kt"],
    )
    assert 'Triple(R.string.disc_rate, "frame_rates"' not in text["DiscTab.kt"]
    offered = editor.choices()
    assert [each["key"] for each in offered["video_formats"]] == ["1080", "720"]
    for each in offered["video_formats"]:
        assert offered[f"frame_rates_{each['key']}"], (
            each
        )  # a list for every format that is offered
    # the screen reads the format of the disc from the state, in the same order as the settings
    assert editor.Editor.new("movie").state()["disc"]["video_format"] == "1080"


def test_the_disc_screen_offers_the_loudness_switch_and_says_what_it_does(
    editor: ModuleType,
) -> None:
    """The volume of the disc (#11): a row of the settings, read from the state under the key that
    the core writes, whose two choices are those of the core, with a note under the settings (a
    phone has no tooltip).
    """
    text = dict(sources())
    assert re.search(
        r'Triple\(R\.string\.disc_normalize_loudness, "normalize_loudness_options", '
        r'"normalize_loudness" to disc\.normalizeLoudness\)',
        text["DiscTab.kt"],
    )
    assert 'disc.getString("normalize_loudness")' in text["EditorState.kt"]
    assert "stringResource(R.string.disc_normalize_loudness_hint)" in text["DiscTab.kt"]
    assert [each["key"] for each in editor.choices()["normalize_loudness_options"]] == ["off", "on"]
    assert editor.Editor.new("movie").state()["disc"]["normalize_loudness"] == "off"


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_loudness_texts_say_the_level_of_the_core_and_that_it_is_not_tried_on_a_player(
    folder: str,
) -> None:
    from bdstyler.bdmv import loudness

    level = f"{loudness.TARGET_I:g} LUFS"
    [label] = texts(folder)["disc_normalize_loudness"]
    [hint] = texts(folder)["disc_normalize_loudness_hint"]
    assert label.endswith(f"({level})")
    assert level in hint and "EBU R128" in hint and "1 LU" in hint
    assert "{" not in label + hint and "EXPERIMENTAL" not in hint.upper()
    if folder != "values-fr":  # no French left in a language that is not French
        assert not re.search(r"[çâêîôûëïÿœæ]| :", label + hint)
    needle = {
        "values": "not tried on a player",
        "values-fr": "pas encore essayé sur une platine",
        "values-de": "noch nicht auf einem Player ausprobiert",
        "values-es": "aún no probado en un reproductor",
        "values-it": "non ancora provato su un lettore",
    }[folder]
    assert needle in hint


def test_the_disc_screen_offers_the_box_behind_the_subtitles_and_says_it_is_experimental(
    editor: ModuleType,
) -> None:
    """The box (#10): a row of the settings, read from the state under the key that the core
    writes, whose two choices are those of the core, with its note right under the row (a phone has
    no tooltip), and the note says that it is experimental.
    """
    text = dict(sources())
    assert re.search(
        r'Triple\(R\.string\.disc_subtitle_box, "subtitle_box_options", '
        r'"subtitle_box" to disc\.subtitleBox\)',
        text["DiscTab.kt"],
    )
    assert 'disc.getString("subtitle_box")' in text["EditorState.kt"]
    assert re.search(
        r'"subtitle_box" -> \{\s+Text\(stringResource\(R\.string\.disc_subtitle_box_hint\)',
        text["DiscTab.kt"],
    )
    # the loudness keeps its note, under its own row now
    assert re.search(
        r'"normalize_loudness" -> Text\(stringResource\(R\.string\.disc_normalize_loudness_hint\)',
        text["DiscTab.kt"],
    )
    assert [each["key"] for each in editor.choices()["subtitle_box_options"]] == ["off", "on"]
    assert editor.Editor.new("movie").state()["disc"]["subtitle_box"] == "off"


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_box_texts_say_experimental_and_that_no_player_was_tried(folder: str) -> None:
    [label] = texts(folder)["disc_subtitle_box"]
    [hint] = texts(folder)["disc_subtitle_box_hint"]
    said = {
        "values": "experimental",
        "values-fr": "expérimental",
        "values-de": "experimentell",
        "values-es": "experimental",
        "values-it": "sperimentale",
    }[folder]
    tried = {
        "values": "never tried on a player",
        "values-fr": "jamais essayé sur une platine",
        "values-de": "noch nie auf einem Player ausprobiert",
        "values-es": "nunca probado en un reproductor",
        "values-it": "mai provato su un lettore",
    }[folder]
    assert said in label.lower() and said in hint.lower()
    assert tried in hint
    assert "60 %" in hint  # the opacity of the renderers
    assert "{" not in label + hint
    if folder != "values-fr":  # no French left in a language that is not French
        assert not re.search(r"[çâêîôûëïÿœæ]| :", label + hint)


def test_the_disc_screen_says_the_font_it_keeps_and_does_not_offer_to_change_it(
    editor: ModuleType,
) -> None:
    """The font of the subtitles (#10): the state carries it, the screen says that the phone keeps
    it and draws with Liberation Sans, and no row lets the user change it (the phone has no list
    of fonts: ``set_disc`` refuses the field).
    """
    text = dict(sources())
    assert 'subtitleFont = disc.getString("subtitle_font")' in text["EditorState.kt"]
    assert re.search(
        r"if \(disc\.subtitleFont\.isNotEmpty\(\)\) \{\s+Text\("
        r"stringResource\(R\.string\.disc_subtitle_font_kept, disc\.subtitleFont\)",
        text["DiscTab.kt"],
    )
    assert '"subtitle_font"' not in text["DiscTab.kt"]  # no row, no list, no set_disc for it
    assert editor.Editor.new("movie").state()["disc"]["subtitle_font"] == ""
    with pytest.raises(editor.EditError, match="unknown setting"):
        editor.Editor.new("movie").apply("set_disc", {"field": "subtitle_font", "value": "Arial"})


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_font_note_says_what_the_phone_draws_with_and_names_the_font(folder: str) -> None:
    [note] = texts(folder)["disc_subtitle_font_kept"]
    assert placeholders(note) == ["%1$s"]  # the family that the project names
    assert "Liberation Sans" in note
    assert "{" not in note
    if folder != "values-fr":  # no French left in a language that is not French
        assert not re.search(r"[çâêîôûëïÿœæ]| :", note)


def test_the_audio_row_offers_the_sound_of_the_track(
    editor: ModuleType, bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EXPERIMENTAL original sound (#7): the row of an audio track asks for the choice of the
    sound with the keys that the core lists, shows what the track becomes and why the original
    cannot be kept, and the choice is not offered for a track that is not burned.
    """
    row = dict(sources())["TitlesTab.kt"]
    assert 'editor.choices.list("audio_modes")' in row
    asks = r'"set_audio",[^\n]*"stream_index" to track\.streamIndex, "audio_mode" to it'
    assert re.search(asks, row)
    assert "enabled = track.enabled" in row  # a track that is not burned has no sound to choose
    assert "stringResource(R.string.track_sound_on_disc, track.becomes)" in row  # what it becomes
    assert "Text(track.why," in row  # and why the original sound is not kept
    # the screen shows the note of the experiment for the value that the core calls "keep"
    assert 'track.mode == "keep"' in row
    keys = [each["key"] for each in editor.choices()["audio_modes"]]
    assert keys == ["auto", "keep"]
    # and the state that it reads says it for each track, whatever the language
    monkeypatch.setattr(media_import, "probe_media", probe)
    video = tmp_path / "film.mkv"
    video.write_bytes(b"x")
    bridge.editor_new("movie", "")
    done = json.loads(bridge.editor_edit("add_videos", json.dumps({"paths": [str(video)]}), ""))
    [title] = [each for each in done["state"]["titles"] if each["audio"]]
    [track] = title["audio"]
    assert (track["mode"], track["why"]) == ("auto", "")
    assert track["becomes"]  # AC-3 sound of the film, copied
    edited = json.dumps(
        {"title_id": title["id"], "stream_index": track["stream_index"], "audio_mode": "keep"}
    )
    done = json.loads(bridge.editor_edit("set_audio", edited, ""))
    assert done["error"] is None
    [kept] = next(each for each in done["state"]["titles"] if each["id"] == title["id"])["audio"]
    assert kept["mode"] == "keep"


def test_the_subtitle_row_offers_the_color_and_the_size_of_the_track(
    editor: ModuleType, bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The look of one subtitle track (#10): the row of a track asks for the color and the size
    with the lists that the core offers, sends them to the operation of the editor with the keys
    of those lists (the empty one is the disc's), offers them only for a track that is drawn from
    a text, and says why the others do not have them.
    """
    row = dict(sources())["TitlesTab.kt"]
    for field, choices in (("color", "subtitle_track_colors"), ("size", "subtitle_track_sizes")):
        assert f'editor.choices.list("{choices}")' in row
        asks = rf'"set_subtitle",[^\n]*"position" to position, "{field}" to it'
        assert re.search(asks, row), field
    assert row.count("enabled = track.enabled && track.drawn") == 2  # a copied track has no look
    assert "if (track.enabled && !track.drawn)" in row
    assert "stringResource(R.string.subtitle_track_not_drawn)" in row
    offered = editor.choices()
    assert offered["subtitle_track_colors"][0]["key"] == ""
    assert offered["subtitle_track_sizes"][0]["key"] == ""
    # the state that the row reads says the look of each track, and whether it can have one
    monkeypatch.setattr(media_import, "probe_media", probe)
    video = tmp_path / "film.mkv"
    video.write_bytes(b"x")
    bridge.editor_new("movie", "")
    done = json.loads(bridge.editor_edit("add_videos", json.dumps({"paths": [str(video)]}), ""))
    [title] = [each for each in done["state"]["titles"] if each["subtitles"]]
    [track] = title["subtitles"]
    assert (track["color"], track["size"], track["drawn"]) == ("", "", True)
    edited = json.dumps({"title_id": title["id"], "position": 0, "color": "yellow"})
    done = json.loads(bridge.editor_edit("set_subtitle", edited, ""))
    assert done["error"] is None
    [looked] = next(each for each in done["state"]["titles"] if each["id"] == title["id"])[
        "subtitles"
    ]
    assert (looked["color"], looked["size"]) == ("yellow", "")


def test_the_subtitle_row_offers_the_offset_of_the_track(
    editor: ModuleType, bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The time offset of one subtitle track (#9): the row of a track has a number with the
    bounds and the step of the core, sends it to the operation of the editor under the name that
    it takes (one undo step for a run of changes of the same track), enables it for a track that
    goes to the disc (a copied one too), and reads the keys that the state writes.
    """
    row = dict(sources())["TitlesTab.kt"]
    assert re.search(
        r'"set_subtitle",.{0,200}?"position" to position,\s*"offset_ms" to it', row, re.S
    )
    assert 'merge = "subtitle-offset-${title.id}-$position"' in row
    assert "stringResource(R.string.subtitle_track_offset)" in row
    assert "stringResource(R.string.subtitle_track_offset_hint)" in row
    assert "enabled = track.enabled && track.onDisc" in row  # not only a track that is drawn
    bound = re.search(r"private const val MAX_SUBTITLE_OFFSET_MS = ([\d_]+)", row)
    assert bound and int(bound[1].replace("_", "")) == MAX_SUBTITLE_OFFSET_MS
    assert "-MAX_SUBTITLE_OFFSET_MS..MAX_SUBTITLE_OFFSET_MS" in row
    step = re.search(r"private const val SUBTITLE_OFFSET_STEP_MS = (\d+)", row)
    assert step and int(step[1]) == 100
    # the state that the row reads says the offset of each track, and whether it can be shifted
    monkeypatch.setattr(media_import, "probe_media", probe)
    video = tmp_path / "film.mkv"
    video.write_bytes(b"x")
    bridge.editor_new("movie", "")
    done = json.loads(bridge.editor_edit("add_videos", json.dumps({"paths": [str(video)]}), ""))
    [title] = [each for each in done["state"]["titles"] if each["subtitles"]]
    [track] = title["subtitles"]
    assert (track["offset_ms"], track["on_disc"]) == (0, True)
    edited = json.dumps({"title_id": title["id"], "position": 0, "offset_ms": -1500})
    done = json.loads(bridge.editor_edit("set_subtitle", edited, "subtitle-offset-x"))
    assert done["error"] is None
    [shifted] = next(each for each in done["state"]["titles"] if each["id"] == title["id"])[
        "subtitles"
    ]
    assert shifted["offset_ms"] == -1500
    refused = json.dumps({"title_id": title["id"], "position": 0, "offset_ms": 3_600_001})
    done = json.loads(bridge.editor_edit("set_subtitle", refused, ""))
    assert "unknown subtitle offset" in done["error"]


def test_the_subtitle_row_offers_the_forced_flag_of_the_track(
    editor: ModuleType, bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The forced flag of one subtitle track (#9, EXPERIMENTAL): the row of a track has a switch
    that sends the flag to the operation of the editor under the name that it takes, enabled for
    the tracks that BDStyler writes (not a copied one), with its sentence, and reads the keys that
    the state writes.
    """
    row = dict(sources())["TitlesTab.kt"]
    assert '"set_subtitle", "title_id" to title.id, "position" to position, "forced" to it' in row
    assert "stringResource(R.string.subtitle_track_forced)" in row
    assert "stringResource(R.string.subtitle_track_forced_hint)" in row
    assert "enabled = track.enabled && track.forceable" in row  # not a copied PGS track
    state = dict(sources())["EditorState.kt"]
    assert 'it.getBoolean("forced")' in state and 'it.getBoolean("forceable")' in state
    # the state that the row reads says the flag of each track, and whether it can be forced
    monkeypatch.setattr(media_import, "probe_media", probe)
    video = tmp_path / "film.mkv"
    video.write_bytes(b"x")
    bridge.editor_new("movie", "")
    done = json.loads(bridge.editor_edit("add_videos", json.dumps({"paths": [str(video)]}), ""))
    [title] = [each for each in done["state"]["titles"] if each["subtitles"]]
    [track] = title["subtitles"]
    assert (track["forced"], track["forceable"]) == (False, True)
    edited = json.dumps({"title_id": title["id"], "position": 0, "forced": True})
    done = json.loads(bridge.editor_edit("set_subtitle", edited, ""))
    assert done["error"] is None
    [flagged] = next(each for each in done["state"]["titles"] if each["id"] == title["id"])[
        "subtitles"
    ]
    assert flagged["forced"] is True
    refused = json.dumps({"title_id": title["id"], "position": 0, "forced": "yes"})
    done = json.loads(bridge.editor_edit("set_subtitle", refused, ""))
    assert "unknown subtitle forced flag" in done["error"]


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_texts_of_the_forced_flag_are_there_in_every_language(folder: str) -> None:
    found = texts(folder)
    for name in ("subtitle_track_forced", "subtitle_track_forced_hint"):
        [text] = found[name]
        assert text and placeholders(text) == []
    # the label says that it is experimental and the hint that it was never tried on a player
    assert found["subtitle_track_forced"][0] != found["subtitle_track_offset"][0]
    if folder != "values-fr":  # no French left in a language that is not French
        for name in ("subtitle_track_forced", "subtitle_track_forced_hint"):
            assert not re.search(r"[çâêîôûëïÿœæ]| :", found[name][0])


def test_the_subtitle_row_offers_keeping_the_styles_of_an_ass_track(
    editor: ModuleType, bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keeping the colors and the places of an ASS or SSA track (#9, EXPERIMENTAL): the row of a
    track has a switch that sends the choice to the operation of the editor under the name that it
    takes, enabled for the tracks that have styles, with its sentence, and reads the keys that the
    state writes.
    """
    row = dict(sources())["TitlesTab.kt"]
    assert (
        '"set_subtitle", "title_id" to title.id, "position" to position, "keep_styles" to it' in row
    )
    assert "stringResource(R.string.subtitle_track_keep_styles)" in row
    assert "stringResource(R.string.subtitle_track_keep_styles_hint)" in row
    assert "enabled = track.enabled && track.styled" in row  # only an ASS or SSA track
    state = dict(sources())["EditorState.kt"]
    assert 'it.getBoolean("keep_styles")' in state and 'it.getBoolean("styled")' in state

    # the state that the row reads says the choice of each track, and whether it has styles
    def with_ass(path: Path) -> MediaInfo:
        info = probe(path)
        info.subtitles.append(SubtitleStreamInfo(index=9, codec="ass", language="jpn"))
        return info

    monkeypatch.setattr(media_import, "probe_media", with_ass)
    video = tmp_path / "film.mkv"
    video.write_bytes(b"x")
    bridge.editor_new("movie", "")
    done = json.loads(bridge.editor_edit("add_videos", json.dumps({"paths": [str(video)]}), ""))
    [title] = [each for each in done["state"]["titles"] if each["subtitles"]]
    ass = title["subtitles"][-1]
    assert (ass["keep_styles"], ass["styled"]) == (False, True)
    position = len(title["subtitles"]) - 1
    edited = json.dumps({"title_id": title["id"], "position": position, "keep_styles": True})
    done = json.loads(bridge.editor_edit("set_subtitle", edited, ""))
    assert done["error"] is None
    kept = next(each for each in done["state"]["titles"] if each["id"] == title["id"])
    assert kept["subtitles"][position]["keep_styles"] is True
    refused = json.dumps({"title_id": title["id"], "position": position, "keep_styles": "yes"})
    done = json.loads(bridge.editor_edit("set_subtitle", refused, ""))
    assert "unknown subtitle keep styles flag" in done["error"]


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_texts_of_keeping_the_styles_are_there_in_every_language(folder: str) -> None:
    found = texts(folder)
    for name in ("subtitle_track_keep_styles", "subtitle_track_keep_styles_hint"):
        [text] = found[name]
        assert text and placeholders(text) == []
    assert found["subtitle_track_keep_styles"][0] != found["subtitle_track_forced"][0]
    if folder != "values-fr":  # no French left in a language that is not French
        for name in ("subtitle_track_keep_styles", "subtitle_track_keep_styles_hint"):
            assert not re.search(r"[çâêîôûëïÿœæ]| :", found[name][0])
    # the hint says ASS and SSA (the formats have no other name), that it was never tried on a
    # player, and where the colors come from
    hint = found["subtitle_track_keep_styles_hint"][0]
    assert "ASS" in hint and "SSA" in hint


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_texts_of_the_offset_are_there_in_every_language(folder: str) -> None:
    found = texts(folder)
    for name in ("subtitle_track_offset", "subtitle_track_offset_hint"):
        [text] = found[name]
        assert text and placeholders(text) == []
    # the hint says how a negative number is reached: the number keyboard has no minus sign
    assert "100" in found["subtitle_track_offset_hint"][0]
    if folder != "values-fr":  # no French left in a language that is not French
        for name in ("subtitle_track_offset", "subtitle_track_offset_hint"):
            assert not re.search(r"[çâêîôûëïÿœæ]| :", found[name][0])


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_texts_of_the_subtitle_row_are_there_in_every_language(folder: str) -> None:
    found = texts(folder)
    for name in ("subtitle_track_color", "subtitle_track_size", "subtitle_track_not_drawn"):
        [text] = found[name]
        assert text and placeholders(text) == []
    if folder != "values-fr":  # no French left in a language that is not French
        for name in ("subtitle_track_color", "subtitle_track_size", "subtitle_track_not_drawn"):
            assert not re.search(r"[çâêîôûëïÿœæ]| :", found[name][0])


# --------------------------------------------------------------------------- #
# The texts
# --------------------------------------------------------------------------- #
def texts(folder: str) -> dict[str, list[str]]:
    """The texts of the resources of a language: for each name, its string or its plurals."""
    content = (RESOURCES / folder / "strings.xml").read_text(encoding="utf-8")
    found: dict[str, list[str]] = {}
    for match in re.finditer(r'<(string|plurals) name="(\w+)"[^>]*>(.*?)</\1>', content, re.S):
        kind, name, body = match.groups()
        assert name not in found, f"{folder}: {name} twice"
        found[name] = re.findall(r"<item[^>]*>(.*?)</item>", body) if kind == "plurals" else [body]
    return found


def placeholders(text: str) -> list[str]:
    return sorted(re.findall(r"%(?:\d\$)?[ds]", text))


@pytest.mark.parametrize("language", LANGUAGES)
def test_each_language_has_every_text_with_the_same_values(language: str) -> None:
    english = texts("values")
    translated = texts(language)
    assert set(translated) == set(english) - {"app_name"}  # a name, not translated
    for name, values in translated.items():
        for value in values:
            assert placeholders(value) == placeholders(english[name][-1]), f"{language}: {name}"


def test_every_text_asked_exists() -> None:
    names = set(texts("values"))
    reads = re.compile(r"R\.(?:string|plurals)\.(\w+)")
    asked = {name for _, text in sources() for name in reads.findall(text)}
    assert asked <= names, asked - names


def test_the_settings_of_a_subtitle_track_have_the_whole_width_under_its_row() -> None:
    """Beside the checkbox and the buttons of the track the settings had a column of 62 to 176 dp
    on a phone: too little for a list or for a number with its two buttons. They stand under the
    row of the track (its checkbox, its name, its buttons), in a column of the whole width.
    """
    body = dict(sources())["TitlesTab.kt"]
    body = body[body.index("private fun Subtitles(") :]
    track = body[body.index("title.subtitles.forEachIndexed") :]
    whole = track.index("Column(Modifier.fillMaxWidth()) {")
    row = track.index("Row(verticalAlignment = Alignment.CenterVertically) {", whole)
    settings = track.index("Column(Modifier.padding(start = 16.dp)) {", row)
    # the name takes the room that the buttons leave, the buttons follow it in the row
    name = track.index("Modifier.weight(1f),", row)
    assert name < track.index('SymbolButton("↑"', row) < settings
    # and each setting is under it, none beside the buttons
    for setting in (
        "LanguageField(",
        "subtitle_track_color",
        "subtitle_track_offset)",
        "keep_styles",
    ):
        assert track.index(setting, row) > settings, setting
    assert track.count("Modifier.weight(1f)") == 1  # nothing else is left to share the width
