"""What the Kotlin code of the Android editor asks of the Python core, checked against the core:
the operations and their arguments, the functions of the bridge, the keys of the states and the
lists of choices that it reads; and the texts of the application in each of its languages. The
application is only compiled in the CI: nothing else would notice a name that does not match.
"""

from __future__ import annotations

import dataclasses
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
    AudioStreamInfo,
    Button,
    ImageElement,
    MediaInfo,
    ShapeElement,
    SubtitleStreamInfo,
    TextElement,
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


def function(text: str, name: str) -> str:
    """The function ``name`` of a file, down to the next one."""
    start = text.index(f"fun {name}(")
    following = re.compile(r"^(?:private )?fun ", re.M).search(text, start + 1)
    return text[start : following.start() if following else len(text)]


def inside(text: str, opening: int) -> str:
    """What is between the parenthesis or the brace at ``opening`` and the one that closes it."""
    return " ".join(arguments(text, opening))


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
    assert set(re.findall(r'(?<![\w.])set\("(\w+)"', text["TitlesTab.kt"])) == {"name", "encoding"}
    disc = set(re.findall(r'"(\w+)" to disc\.', text["DiscTab.kt"]))
    disc |= set(re.findall(r'(?<![\w.])set\("(\w+)"', text["DiscTab.kt"]))
    assert disc == set(editor._DISC_FIELDS)


def rows(text: str, piece: str) -> set[str]:
    """The fields that the rows of ``piece`` of Properties.kt set, those of the functions that
    it calls for some of its rows among them.
    """
    fields = {
        field.replace("$state", state)
        for field in re.findall(r'(?<![\w.])set\("([\w.$]+)"', piece)
        for state in ("normal", "selected", "activated")
    }
    for helper in set(re.findall(r"(?<!fun )\b(\w+Properties)\(", piece)):
        fields |= rows(text, function(text, helper))
    return fields


def test_the_rows_of_each_kind_of_element_set_every_field_that_the_editor_takes(
    editor: ModuleType,
) -> None:
    """The other way round, kind by kind: a field without its row is one that the phone cannot
    edit. The name and the two switches are the rows that every kind has; the file of a picture
    is chosen with the files of the phone.
    """
    text = dict(sources())["Properties.kt"]
    shared = {"name", "visible", "locked"}
    assert shared <= rows(text, function(text, "ElementProperties"))
    words = text.index("{", text.index("is ElementContent.Words ->"))
    picture = text.index("{", text.index("is ElementContent.Picture ->"))
    offered = {
        TextElement: rows(text, inside(text, words)),
        ImageElement: rows(text, inside(text, picture)) | {"path"},
        ShapeElement: rows(text, function(text, "ShapeProperties")),
        Button: rows(text, function(text, "ButtonProperties")),
    }
    for kind, fields in editor._ELEMENT_FIELDS.items():
        assert offered[kind] == fields - shared, kind.__name__
    assert '"field" to "path"' in dict(sources())["Editor.kt"]


#: What the properties of the desktop editor offer of each number of an effect.
RANGES = {
    "outline_width": (0, 50),
    "shadow_dx": (-200, 200),
    "shadow_dy": (-200, 200),
    "shadow_blur": (0, 50),
    "opacity": (0, 100),
    "rotation": (0, 359),
    "gradient_angle": (0, 359),
}


def test_the_numbers_of_the_effects_have_the_ranges_of_the_desktop_editor() -> None:
    offered: dict[str, list[tuple[int, int] | None]] = {}
    for file, given in calls(r"(?<!\w)NumberField\("):
        if file != "Properties.kt" or len(given) < 5:
            continue
        field = re.search(r'(?<![\w.])set\("(\w+)"', given[4])  # what the number is given to
        if field is not None and field[1] in RANGES:
            ends = re.fullmatch(r"(-?\d+)\.\.(-?\d+)", given[2])
            offered.setdefault(field[1], []).append((int(ends[1]), int(ends[2])) if ends else None)
    assert offered == {name: [ends] for name, ends in RANGES.items()}  # one row each
    for kind in (TextElement, ImageElement, ShapeElement):  # and the model takes both ends
        for name in RANGES.keys() & {field.name for field in dataclasses.fields(kind)}:
            for end in RANGES[name]:
                assert getattr(kind(**{name: end}), name) == end


def number_fields() -> list[dict[str, str]]:
    """Each number field of the application: its arguments under the names of the parameters of
    NumberField, those that it leaves out being what the declaration makes of them.
    """
    text = dict(sources())["Fields.kt"]
    declared = "fun NumberField"
    parameters = arguments(text, text.index(f"{declared}(") + len(declared))
    names = [parameter.partition(":")[0].strip() for parameter in parameters]
    defaults = {
        name: parameter.rpartition(" = ")[2]
        for name, parameter in zip(names, parameters, strict=True)
        if " = " in parameter
    }
    fields = []
    for _, given in calls(r"(?<!\w)NumberField\("):
        field = dict(defaults)
        for position, argument in enumerate(given):
            named = re.match(r"(\w+) = (.*)", argument, re.S)
            if named and named[1] in names:
                field[named[1]] = named[2]
            else:
                field[names[position]] = argument
        fields.append(field)
    return fields


def set_by(field: dict[str, str]) -> str:
    """What a number field sets of an element or, when it sets nothing of one, what it does."""
    found = re.search(r'(?<![\w.])set\("([\w.$]+)"', field["commit"])
    return found[1] if found else field["commit"]


def worth(expression: str, **names: Any) -> Any:
    """What a Kotlin expression of whole numbers and of booleans is worth, worked out by Python.

    Only what means the same in both languages is taken. ``mod`` is the ``%`` of Python, whose
    result has the sign of the divisor; the ``%`` of Kotlin has the sign of the dividend (-15 % 360
    is -15 there), so it is refused, with every other sign that is not listed here.
    """
    python = re.sub(r"\brange\.(first|last)\b", r"\1", " ".join(expression.split()))
    called = re.compile(r"\(([^()]*)\)\.(mod|coerceIn)\(([^()]*)\)")
    while called.search(python):
        python = called.sub(r"\2(\1, \3)", python)
    python = python.replace("&&", " and ").replace("||", " or ")
    assert re.fullmatch(r"[\w\s+\-<>(),]+", python), f"not understood: {expression}"
    functions = {
        "mod": lambda number, size: number % size,
        "coerceIn": lambda number, low, high: min(max(number, low), high),
    }
    return eval(python, {"__builtins__": {}}, {**functions, **names})


def test_the_steps_of_an_angle_go_round_its_range_and_those_of_no_other_number() -> None:
    """As on the desktop, where only the two angles wrap. What is typed is another matter: it is
    taken once it is a whole number of the range (a minus sign alone is none yet), whether the
    steps go round or not.
    """
    fields = number_fields()
    assert len(fields) > 15
    assert {field["wraps"] for field in fields} == {"true", "false"}  # written out, each time
    around = [(set_by(field), field["range"]) for field in fields if field["wraps"] == "true"]
    assert sorted(around) == [("gradient_angle", "0..359"), ("rotation", "0..359")]
    text = dict(sources())["Fields.kt"]
    body = function(text, "NumberField")
    box = arguments(body, body.index("OutlinedTextField(") + len("OutlinedTextField"))
    typed = {name: " ".join(value.split()) for name, _, value in (a.partition(" = ") for a in box)}
    assert "toIntOrNull()?.takeIf { it in range }?.let(commit)" in typed["onValueChange"]
    assert typed["isError"] == "text.trim().toIntOrNull()?.let { it !in range } ?: true"
    assert "wraps" not in typed["onValueChange"] + typed["isError"]


def walked(value: int, by: int, first: int, last: int) -> int:
    """Where as many steps of one as ``by`` counts lead from ``value``, in a range whose two ends
    are neighbors.
    """
    for _ in range(abs(by)):
        value += 1 if by > 0 else -1
        value = first if value > last else last if value < first else value
    return value


@pytest.mark.parametrize(
    ("first", "last", "step"),
    [(0, 359, 15), (0, 359, 1), (-200, 200, 7), (3, 9, 2)],
    ids=["an angle", "one degree", "from below zero", "from above zero"],
)
def test_a_step_that_goes_round_a_range_lands_where_steps_of_one_would(
    first: int, last: int, step: int
) -> None:
    """The arithmetic of the two buttons of a number field, from every value of the range: with
    ``wraps``, past an end is the other end and what is left of the step, and neither button is
    ever taken away; without, the step stops at the end, where its button is taken away.
    """
    body = function(dict(sources())["Fields.kt"], "NumberField")
    stepped = re.search(r"val next = if \(wraps\) \{(.+?)\} else \{(.+?)\}", body, re.S)
    assert stepped is not None
    round_the_range, held_at_the_ends = stepped[1], stepped[2]
    buttons = [arguments(body, match.end() - 1) for match in re.finditer(r"SymbolButton\(", body)]
    [less, more] = [
        argument.partition(" = ")[2]
        for button in buttons
        for argument in button
        if argument.startswith("enabled = ")
    ]
    ends = {"first": first, "last": last}
    for value in range(first, last + 1):
        for by in (step, -step):
            there = worth(round_the_range, value=value, by=by, **ends)
            assert there == walked(value, by, first, last), (value, by)
            held = worth(held_at_the_ends, value=value, by=by, **ends)
            assert held == min(max(value + by, first), last), (value, by)
        for wraps in (True, False):
            offered = {"value": value, "wraps": wraps, "enabled": True, **ends}
            assert worth(less, **offered) is (wraps or value > first), (value, wraps)
            assert worth(more, **offered) is (wraps or value < last), (value, wraps)
            assert worth(less, **{**offered, "enabled": False}) is False
            assert worth(more, **{**offered, "enabled": False}) is False
    if (first, last, step) == (0, 359, 15):
        angle = {"by": 15, **ends}
        assert worth(round_the_range, value=345, **angle) == 0
        assert worth(round_the_range, value=359, **angle) == 14
        assert worth(round_the_range, value=0, **{**angle, "by": -15}) == 345
        assert worth(held_at_the_ends, value=345, **angle) == 359


def test_a_number_that_may_be_negative_is_typed_on_a_keyboard_that_has_a_minus_sign() -> None:
    """The keyboard of the numbers does not promise a minus sign, and Compose has none for signed
    numbers: that of the texts is the one that surely has it, asked without the corrections and
    the capitals of a text. Every other number keeps the keyboard of the numbers.
    """
    text = dict(sources())["Fields.kt"]
    chosen = re.search(
        r"if \((.+?)\) \{(.+?)\} else \{(.+?)\}", function(text, "keyboardFor"), re.S
    )
    assert chosen is not None
    made = "KeyboardOptions"
    signed, unsigned = (
        arguments(keyboard, keyboard.index(f"{made}(") + len(made))
        for keyboard in chosen.group(2, 3)
    )
    assert sorted(signed) == [
        "autoCorrectEnabled = false",
        "capitalization = KeyboardCapitalization.None",
        "keyboardType = KeyboardType.Text",
    ]
    assert unsigned == ["keyboardType = KeyboardType.Number"]
    body = function(text, "NumberField")
    box = arguments(body, body.index("OutlinedTextField(") + len("OutlinedTextField"))
    assert "keyboardOptions = keyboardFor(range)" in box
    with_a_sign = set()
    for field in number_fields():
        ends = re.fullmatch(r"(-?\d+)\.\.(.+)", field["range"])
        assert ends is not None, field["range"]
        negative = worth(chosen[1], first=int(ends[1]))
        assert negative is (int(ends[1]) < 0), field["range"]
        if negative:
            with_a_sign.add(set_by(field))
    assert with_a_sign == {"shadow_dx", "shadow_dy"}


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


def keys_read(text: str, piece: str) -> set[str]:
    """The keys of an element that ``piece`` of EditorState.kt reads, those read by the
    functions that it gives the element to among them.
    """
    keys = set(re.findall(r'\belement\.\w+\("(\w+)"', piece))
    for helper in set(re.findall(r"\b(parse\w+)\(element\)", piece)):
        keys |= keys_read(text, function(text, helper))
    return keys


def test_each_key_of_an_element_and_of_its_picture_is_read(
    bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other way round: a key that the core writes and that the application does not read
    is an effect that the phone neither shows nor keeps in its fields. A text, an image and a
    shape are each made of all that the core says of them.
    """
    monkeypatch.setattr(media_import, "probe_media", probe)
    answers = rich_answers(bridge, tmp_path)
    elements = [element for menu in answers["state"]["menus"] for element in menu["elements"]]
    text = dict(sources())
    state = text["EditorState.kt"]
    assert keys_read(state, function(state, "parseElement")) == merged(elements)
    placed = {"id", "kind", "name", "summary", "x", "y", "width", "height", "visible", "locked"}
    for kind, content in (("text", "Words"), ("image", "Picture"), ("shape", "Shape")):
        made = f"ElementContent.{content}"
        given = inside(state, state.index(f"{made}(") + len(made))
        written = merged([element for element in elements if element["kind"] == kind])
        assert keys_read(state, given) == written - placed, kind
    drawn = set(re.findall(r'\bpicture\.\w+\("(\w+)"', text["Editor.kt"]))
    assert drawn == set(answers["picture"]) | {"error"}


def test_the_menu_is_drawn_with_all_that_is_read_of_a_picture_and_of_an_image() -> None:
    """Nothing here runs the application. At least, where the menu is drawn, a picture is placed
    with every number that comes with it (drawn at the corner of its box, a shadow would be
    shifted and a turned shape squeezed), and an image is drawn at its opacity.
    """
    text = dict(sources())
    declared = "data class ElementPicture"
    values = inside(text["Editor.kt"], text["Editor.kt"].index(f"{declared}(") + len(declared))
    numbers = set(re.findall(r"val (\w+): Int", values))
    assert numbers == {"left", "top", "width", "height", "boxWidth", "boxHeight"}
    canvas = text["MenuCanvas.kt"]
    placed = function(canvas, "ElementPicture.placed")
    own = {name for name in numbers if re.search(rf"(?<![\w.]){name}\b", placed)}  # not the box's
    assert own == numbers
    assert ".placed(" in canvas.replace(placed, "")
    fitted = [given for _, given in calls(r"(?<!DrawScope\.)\bdrawFitted\(")]
    assert any(len(given) > 3 and "opacity" in given[3] for given in fitted)
    assert any(len(given) == 3 for given in fitted)  # the background: wholly opaque


def test_each_list_of_choices_asked_exists(editor: ModuleType) -> None:
    reads = re.compile(r'choices\.list\("(\w+)"\)')
    asked = {name for _, text in sources() for name in reads.findall(text)}
    asked |= set(re.findall(r'Triple\(R\.string\.\w+, "(\w+)"', dict(sources())["DiscTab.kt"]))
    asked.discard("templates")  # parsed apart, with their descriptions
    asked.discard("languages")
    assert len(asked) > 10
    assert asked <= set(editor.choices())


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


#: The words of the effects, those of the desktop application and of the user guide: in
#: English, French, German, Spanish and Italian.
LABELS = {
    "property_outline": ("Outline", "Contour", "Kontur", "Contorno", "Contorno"),
    "property_outline_width": (
        "Outline thickness",
        "Épaisseur du contour",
        "Konturstärke",
        "Grosor del contorno",
        "Spessore del contorno",
    ),
    "property_shadow": ("Shadow", "Ombre", "Schatten", "Sombra", "Ombra"),
    "property_shadow_color": (
        "Shadow color",
        "Couleur de l’ombre",
        "Schattenfarbe",
        "Color de la sombra",
        "Colore dell’ombra",
    ),
    "property_shadow_dx": (
        "Horizontal offset",
        "Décalage horizontal",
        "Horizontaler Versatz",
        "Desplazamiento horizontal",
        "Scostamento orizzontale",
    ),
    "property_shadow_dy": (
        "Vertical offset",
        "Décalage vertical",
        "Vertikaler Versatz",
        "Desplazamiento vertical",
        "Scostamento verticale",
    ),
    "property_blur": ("Blur", "Flou", "Unschärfe", "Desenfoque", "Sfocatura"),
    "property_opacity": ("Opacity", "Opacité", "Deckkraft", "Opacidad", "Opacità"),
    "property_rotation": ("Rotation", "Rotation", "Drehung", "Rotación", "Rotazione"),
    "property_gradient": ("Gradient", "Dégradé", "Farbverlauf", "Degradado", "Sfumatura"),
    "property_gradient_color": (
        "End color",
        "Couleur de fin",
        "Endfarbe",
        "Color final",
        "Colore finale",
    ),
    "property_gradient_angle": (
        "Gradient angle",
        "Angle du dégradé",
        "Verlaufswinkel",
        "Ángulo del degradado",
        "Angolo della sfumatura",
    ),
}


def test_the_effects_have_the_names_that_the_desktop_application_gives_them() -> None:
    """The apostrophes are those of the texts of the application (’), and each name is that of
    a row of the properties.
    """
    english = [name for name in texts("values") if name != "app_name"]
    for position, folder in enumerate(("values", *LANGUAGES)):
        found = texts(folder)
        for name, words in LABELS.items():
            assert found[name] == [words[position]], f"{folder}: {name}"
        if position:
            assert list(found) == english, f"{folder}: not in the order of the English texts"
    properties = dict(sources())["Properties.kt"]
    for name in LABELS:
        assert f"stringResource(R.string.{name})" in properties, name


def test_every_text_asked_exists() -> None:
    names = set(texts("values"))
    reads = re.compile(r"R\.(?:string|plurals)\.(\w+)")
    asked = {name for _, text in sources() for name in reads.findall(text)}
    assert asked <= names, asked - names
