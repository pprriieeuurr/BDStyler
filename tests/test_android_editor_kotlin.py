"""What the Kotlin code of the Android editor asks of the Python core, checked against the core:
the operations and their arguments, the functions of the bridge, the keys of the states and the
lists of choices that it reads; and the texts of the application in each of its languages. The
application is only compiled in the CI: nothing else would notice a name that does not match.

Nothing here runs the application either. So the few lines of it that would compile just as well
when wrong are read too, and what they do is checked, not that a name appears in them: which
value a row of the properties shows and which field it sets, which key each value of a state is
read from, where a picture is drawn (the arithmetic is worked out by Python, :func:`worth`), and
where a picture is looked for before it is asked of the core.
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import inspect
import json
import operator
import re
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core import media_import
from bdstyler.i18n import LOCALE_DIR, SOURCE_LANGUAGE, parse_po
from bdstyler.models import (
    AudioStreamInfo,
    Button,
    ButtonState,
    ImageElement,
    MediaInfo,
    Project,
    Rect,
    ShapeElement,
    SubtitleStreamInfo,
    TextElement,
    VideoStreamInfo,
)
from bdstyler.models.base import BLUR_OFFERED, OUTLINE_OFFERED, SHADOW_OFFSET_OFFERED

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


def closing(text: str, opening: int) -> int:
    """Where the parenthesis or the brace at ``opening`` is closed."""
    depth = 0
    token = re.compile(r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|.""", re.S)
    for match in token.finditer(text, opening):
        if match[0] in "([{":
            depth += 1
        elif match[0] in ")]}":
            depth -= 1
            if depth == 0:
                return match.start()
    raise AssertionError("never closed")


def block(text: str, start: str) -> str:
    """What the braces that follow ``start`` in ``text`` hold: the body of a method, which
    :func:`function` cannot cut (it stops at the functions that are not inside a class).
    """
    opening = text.index("{", text.index(start))
    return text[opening + 1 : closing(text, opening)]


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(ANDROID / "python"))
    from bdstyler_android import editor

    return editor


@pytest.fixture
def preview(editor: ModuleType) -> ModuleType:
    from bdstyler_android import preview

    return preview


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
    "outline_width": (0, OUTLINE_OFFERED),
    "shadow_dx": (-SHADOW_OFFSET_OFFERED, SHADOW_OFFSET_OFFERED),
    "shadow_dy": (-SHADOW_OFFSET_OFFERED, SHADOW_OFFSET_OFFERED),
    "shadow_blur": (0, BLUR_OFFERED),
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


#: The signs that mean the same between two numbers in Kotlin and in Python.
SIGNS: dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Lt: operator.lt,
    ast.Gt: operator.gt,
    ast.LtE: operator.le,
    ast.GtE: operator.ge,
}


def worth(expression: str, **names: Any) -> Any:
    """What a Kotlin expression of numbers and of booleans is worth, worked out by Python. A
    whole number of Kotlin (``Int``) is an ``int`` here, another one (``Float``) a ``float``.

    Only what means the same in both languages is taken, and all the rest is refused. ``mod`` is
    the ``%`` of Python, whose result has the sign of the divisor; the ``%`` of Kotlin has the
    sign of the dividend (-15 % 360 is -15 there), so it is refused. A quotient is taken when
    one of its two numbers is not whole: Kotlin cuts the quotient of two whole numbers, Python
    does not. ``100f`` is the number 100, not whole.
    """
    python = re.sub(r"\brange\.(first|last)\b", r"\1", " ".join(expression.split()))
    called = re.compile(r"\(([^()]*)\)\.(mod|coerceIn)\(([^()]*)\)")
    while called.search(python):
        python = called.sub(r"\2(\1, \3)", python)
    python = python.replace("&&", " and ").replace("||", " or ")
    python = re.sub(r"\b(\d+)f\b", r"\1.0", python)
    assert re.fullmatch(r"[\w\s+\-*/<>=(),.]+", python), f"not understood: {expression}"

    def of(node: ast.expr) -> Any:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name) and node.id in names:
            return names[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -of(node.operand)
        if isinstance(node, ast.BoolOp):
            every = isinstance(node.op, ast.And)
            for each in node.values:  # as in Kotlin, what follows the answer is not looked at
                value = of(each)
                assert isinstance(value, bool), f"neither true nor false: {expression}"
                if value is not every:
                    return value
            return every
        if isinstance(node, ast.BinOp):
            left, right = of(node.left), of(node.right)
            if isinstance(node.op, ast.Div):
                whole = isinstance(left, int) and isinstance(right, int)
                assert not whole, f"Kotlin cuts the quotient of two whole numbers: {expression}"
                return left / right
            if type(node.op) in SIGNS:
                return SIGNS[type(node.op)](left, right)
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in SIGNS:
            return SIGNS[type(node.ops[0])](of(node.left), of(node.comparators[0]))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            given = [of(each) for each in node.args]
            if node.func.id == "mod" and len(given) == 2:
                return given[0] % given[1]
            if node.func.id == "coerceIn" and len(given) == 3:
                return min(max(given[0], given[1]), given[2])
            if node.func.id == "maxOf" and len(given) == 2:
                return max(given)
        raise AssertionError(f"not understood: {expression}")

    try:
        read = ast.parse(python.strip(), mode="eval")
    except SyntaxError:
        raise AssertionError(f"not understood: {expression}") from None
    return of(read.body)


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


def size_fields() -> dict[str, dict[str, str]]:
    """The fields of the width and of the height of an element, by the side that each shows."""
    found: dict[str, dict[str, str]] = {}
    for field in number_fields():
        side = re.fullmatch(r"stringResource\(R\.string\.property_(width|height)\)", field["label"])
        if side is not None:
            assert side[1] not in found, side[1]
            found[side[1]] = field
    assert sorted(found) == ["height", "width"]
    return found


@pytest.mark.parametrize(
    ("element", "shown"),
    [
        (ShapeElement(id="b", rect=Rect(100, 100, 300, 200)), (100, 100, 300, 200)),
        (ShapeElement(id="b", rect=Rect(10, 850, 1920, 220), rotation=90), (860, 0, 220, 1920)),
        (ShapeElement(id="b", rect=Rect(0, 400, 2400, 200)), (0, 400, 2400, 200)),
    ],
    ids=[
        "inside the menu",
        "a band that stands taller than the menu",
        "a band wider than the menu",
    ],
)
def test_a_field_of_the_size_admits_the_length_that_it_shows_even_beyond_the_menu(
    editor: ModuleType, element: ShapeElement, shown: tuple[int, int, int, int]
) -> None:
    """A band turned a quarter turn may stand taller than the menu, and a band may be wider than
    it: the field of that side shows its length, and admits it, as the field of the computer
    does. Judged by the menu alone, a band 1920 high showed its height as an error, and a number
    typed above 1080 was left aside. The range of a field is what the menu holds, or
    the length shown when it is longer; + stops at its end. A number that the field gives, typed
    or stepped, reaches the editor, which cuts a side that it changes to the menu, as it always
    did: one press of − gives 1910 for a band 1920 high, which the editor makes 1080.
    """
    session, where = alone(editor, element)
    [menu] = session.state()["menus"]
    names = ("x", "y", "width", "height")

    def box() -> dict[str, int]:
        [state] = session.state()["menus"][0]["elements"]
        return {name: state[name] for name in names}

    was = dict(zip(names, shown, strict=True))
    assert box() == was
    known = {
        f"{owner}_{side}": of[side]
        for owner, of in (("menu", menu), ("element", was))
        for side in ("width", "height")
    }
    body = function(dict(sources())["Fields.kt"], "NumberField")
    stepped = re.search(r"val next = if \(wraps\) \{(.+?)\} else \{(.+?)\}", body, re.S)
    assert stepped is not None
    buttons = [arguments(body, match.end() - 1) for match in re.finditer(r"SymbolButton\(", body)]
    [less, more] = [
        argument.partition(" = ")[2]
        for button in buttons
        for argument in button
        if argument.startswith("enabled = ")
    ]
    for side, field in size_fields().items():
        assert field["value"] == f"element.{side}" and field["wraps"] == "false", side
        assert field["commit"] == f"{{ place({side} = it) }}", side
        value, held = was[side], menu[side]
        first, last = (
            worth(re.sub(r"\b(menu|element)\.(width|height)\b", r"\1_\2", end), **known)
            for end in field["range"].split("..")
        )
        assert (first, last) == (1, max(held, value)), side
        offered = {"value": value, "wraps": False, "enabled": True, "first": first, "last": last}
        assert worth(less, **offered) is True, side
        assert worth(more, **offered) is (value < held), side
        step = int(field["step"])
        given = [worth(stepped[2], value=value, by=-step, first=first, last=last)]
        given.append(value + step if value < held else held + 1)  # stepped up, or typed
        assert given[0] == value - step and all(first <= number <= last for number in given)
        for number in given:
            session.apply("set_rect", {**where, **was, side: number})
            assert box() == {**was, side: min(number, held)}, (side, number)
            session.undo()
            assert box() == was


#: Each row of an effect in the properties, by the field that it sets: the name of its label, the
#: value that it shows and, for a number, what starts the key under which its steps are undone
#: as one (a switch and a color have none: each change of theirs is a step).
EFFECT_ROWS = {
    "outline_color": ("property_outline", "content.outlineColor", None),
    "outline_width": ("property_outline_width", "content.outlineWidth", "outline-"),
    "shadow": ("property_shadow", "shadow.shown", None),
    "shadow_color": ("property_shadow_color", "shadow.color", None),
    "shadow_dx": ("property_shadow_dx", "shadow.dx", "shadow-dx-"),
    "shadow_dy": ("property_shadow_dy", "shadow.dy", "shadow-dy-"),
    "shadow_blur": ("property_blur", "shadow.blur", "shadow-blur-"),
    "opacity": ("property_opacity", "content.opacity", "opacity-"),
    "rotation": ("property_rotation", "shape.rotation", "rotation-"),
    "gradient": ("property_gradient", "shape.gradient", None),
    "gradient_color": ("property_gradient_color", "shape.gradientColor", None),
    "gradient_angle": ("property_gradient_angle", "shape.gradientAngle", "gradient-angle-"),
}


def rows_that_set() -> dict[str, list[tuple[str, str, list[str]]]]:
    """The numbers, the switches and the colors of Properties.kt that set a field of an element,
    by that field: for each such row its label, the value that it shows, and what it gives
    ``set`` after the name of the field (the new value, then the merge key if it has one).
    """
    text = dict(sources())["Properties.kt"]
    found: dict[str, list[tuple[str, str, list[str]]]] = {}
    for match in re.finditer(r"(?<!\w)(?:NumberField|SwitchRow|ColorField)\(", text):
        opening = match.end() - 1
        given = arguments(text, opening)
        after = re.compile(r"\s*\{").match(text, closing(text, opening) + 1)
        if after is not None:  # what the row does, written after its parenthesis
            given.append(inside(text, after.end() - 1))
        for change in given[2:]:
            call = re.search(r'(?<![\w.])set\((?=")', change)
            if call is not None:
                field, *rest = arguments(change, call.end() - 1)
                found.setdefault(field.strip('"'), []).append((given[0], given[1], rest))
    return found


def test_each_row_of_an_effect_shows_the_value_of_the_field_that_it_sets() -> None:
    """A row that shows the value of another field than the one it sets, or whose steps are
    undone with those of another row, compiles all the same: the offset down showing the offset
    to the right, the thickness of an outline showing the size of the letters. One row each,
    under the name that the desktop gives it.
    """
    found = rows_that_set()
    assert {label for label, _, _ in EFFECT_ROWS.values()} == set(LABELS)
    for field, (label, shown, merge) in EFFECT_ROWS.items():
        assert len(found.get(field, [])) == 1, f"{field}: {found.get(field)}"
        [(named, value, given)] = found[field]
        assert named == f"stringResource(R.string.{label})", field
        assert value == shown, field
        assert given[0] == "it" and len(given) <= 2, f"{field}: {given}"
        key = given[1].removeprefix("merge = ") if len(given) == 2 else '""'
        key = key.replace("${element.id}", "$elementId")
        assert key == (f'"{merge}$elementId"' if merge else '""'), field


def test_the_details_of_a_shadow_and_of_a_gradient_are_shown_under_their_switch() -> None:
    """The color, the offsets and the blur of a shadow are rows of an element that has one, the
    end color and the angle of a gradient those of a shape that has one: each under the value
    that its switch shows, and the switch outside, or it could never be turned on.
    """
    text = dict(sources())["Properties.kt"]
    for owner, switch, details in (
        ("ShadowProperties", "shadow", {"shadow_color", "shadow_dx", "shadow_dy", "shadow_blur"}),
        ("ShapeProperties", "gradient", {"gradient_color", "gradient_angle"}),
    ):
        body = function(text, owner)
        shown = EFFECT_ROWS[switch][1]
        under = [found for found in re.finditer(r"\bif \((.*?)\) \{", body) if found[1] == shown]
        assert len(under) == 1, f"{owner}: no rows shown under {shown}"
        opening = under[0].end() - 1
        end = closing(body, opening)
        assert rows(text, body[opening : end + 1]) == details, owner
        elsewhere = rows(text, body[: under[0].start()] + body[end + 1 :])
        assert switch in elsewhere and not details & elsewhere, owner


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


def declared(text: str, name: str) -> list[str]:
    """The names of the values of the data class ``name``, in their order."""
    opening = text.index(f"data class {name}(") + len(f"data class {name}")
    values = [re.match(r"val (\w+):", value) for value in arguments(text, opening)]
    assert all(values), name
    return [value[1] for value in values if value]


def made(text: str, piece: str, name: str) -> list[dict[str, str]]:
    """Each ``name(...)`` made in ``piece``: what it is given, under the names of the values of
    the data class (those given without their name are taken in its order).
    """
    names = declared(text, name.rpartition(".")[2])
    found = []
    for match in re.finditer(rf"(?<![\w.]){re.escape(name)}\(", piece):
        values = {}
        for position, argument in enumerate(arguments(piece, match.end() - 1)):
            named = re.fullmatch(r"(\w+) = (.+)", argument, re.S)
            values.update([named.groups()] if named else [(names[position], argument)])
        found.append(values)
    return found


def test_each_value_of_the_state_of_an_element_is_read_from_the_key_of_its_name() -> None:
    """The values of an element are given to its state in the order of the class, without their
    names: two keys of the same kind read in each other's place (the two offsets of a shadow,
    the two angles of a shape) compile, and each field then shows and sets the other.
    """
    state = dict(sources())["EditorState.kt"]
    [shadow] = made(state, function(state, "parseShadow"), "ShadowState")
    assert shadow == {
        "shown": 'element.getBoolean("shadow")',
        "color": 'element.getString("shadow_color")',
        "dx": 'element.getInt("shadow_dx")',
        "dy": 'element.getInt("shadow_dy")',
        "blur": 'element.getInt("shadow_blur")',
    }
    parsed = function(state, "parseElement")
    helpers = {"font": "parseFont(element)", "shadow": "parseShadow(element)"}
    for kind, count in (("Words", 7), ("Picture", 4), ("Shape", 10)):
        [content] = made(state, parsed, f"ElementContent.{kind}")
        assert len(content) == count, kind
        for name, read in content.items():
            key = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).lower()  # outlineWidth: outline_width
            if name in helpers:
                assert read == helpers[name], f"{kind}.{name}"
            else:
                assert re.fullmatch(rf'element\.\w+\("{key}"\)', read), f"{kind}.{name}: {read}"


def refreshing() -> str:
    """The body of ``refreshPictures`` of Editor.kt, which asks the core for the pictures of the
    menu shown.
    """
    return block(dict(sources())["Editor.kt"], "fun refreshPictures()")


def test_each_number_of_a_picture_is_read_from_its_key() -> None:
    """A picture comes with its size, its place from the box of its element and the size of that
    box: six whole numbers, any two of which can be given for each other and compile.
    """
    text = dict(sources())["Editor.kt"]
    assert declared(text, "ElementPicture")[:2] == ["image", "error"]
    values = inside(
        text, text.index("data class ElementPicture(") + len("data class ElementPicture")
    )
    numbers = set(re.findall(r"val (\w+): Int", values))
    assert numbers == {"left", "top", "width", "height", "boxWidth", "boxHeight"}
    body = refreshing()
    read = dict(re.findall(r'val (\w+) = (picture\.\w+\("\w+"\))', body))
    built = [
        {name: read.get(value, value) for name, value in picture.items()}
        for picture in made(text, body, "ElementPicture")
    ]
    assert built == [
        {"image": "null", "error": 'picture.getString("error")'},
        {
            "image": "image",
            "key": 'picture.getString("key")',
            "left": 'picture.getInt("left")',
            "top": 'picture.getInt("top")',
            "width": 'picture.getInt("width")',
            "height": 'picture.getInt("height")',
            "boxWidth": 'picture.getInt("box_width")',
            "boxHeight": 'picture.getInt("box_height")',
        },
    ]


def lookups() -> list[str]:
    """Where ``refreshPictures`` looks for the bitmap of a picture, in the order in which it
    does: each is tried when those before it have nothing (``?:``).
    """
    chain = re.search(r"val image = (.+?)\n\s*found\[id\] = ", refreshing(), re.S)
    assert chain is not None
    return [" ".join(each.split()) for each in chain[1].split("?:")]


SHOWN, KEPT, FETCHED = (
    "shown[key]",
    "drawn.get(key)",
    "bitmap(key, width, height)?.also { drawn.put(key, it) }",
)


def test_a_picture_that_the_menu_shows_is_not_asked_of_the_core_again() -> None:
    """The bitmaps kept are counted in bytes, and the pictures of one menu may weigh more than
    is kept: each one fetched then pushes out the one that is asked for next. So a picture is
    first looked for among those that the menu shows, by the key that each keeps, then among
    the bitmaps kept, and only then asked of the core.
    """
    text = dict(sources())["Editor.kt"]
    values = arguments(
        text, text.index("data class ElementPicture(") + len("data class ElementPicture")
    )
    assert "val key: String? = null" in values  # null: an error, which has no picture
    body = refreshing()
    assert lookups() == [SHOWN, KEPT, FETCHED]
    shown = re.search(r"val shown = (.+?)\n\s*val found = ", body, re.S)
    assert shown is not None
    assert " ".join(shown[1].split()) == (
        "_pictures.value.values"
        " .filter { it.key != null && it.image != null }"
        " .associate { it.key to it.image }"
    )
    assert body.index("val shown = ") < body.index("for (id in answer.keys())")
    assert body.index("for (id in answer.keys())") < body.index("_pictures.value = found")
    [_, picture] = made(text, body, "ElementPicture")
    assert (picture["image"], picture["key"]) == ("image", "key")
    assert 'val key = picture.getString("key")' in body


class Kept:
    """``android.util.LruCache`` counted in bytes, as far as the editor uses it: what it holds,
    from the one asked for or put longest ago, and the eldest let go of while all of them weigh
    more than ``room``.
    """

    def __init__(self, room: int) -> None:
        self.room = room
        self.sizes: OrderedDict[str, int] = OrderedDict()

    def get(self, key: str) -> int | None:
        if key in self.sizes:
            self.sizes.move_to_end(key)
        return self.sizes.get(key)

    def put(self, key: str, size: int) -> None:
        self.sizes[key] = size
        self.sizes.move_to_end(key)
        while sum(self.sizes.values()) > self.room:
            self.sizes.popitem(last=False)


def fetched(order: list[str], weights: dict[str, int], room: int, times: int) -> list[int]:
    """How many pictures are asked of the core at each of ``times`` refreshes of a menu whose
    pictures weigh ``weights``, a bitmap being looked for in ``order`` and ``room`` bytes of
    bitmaps being kept. A bitmap is told here by its weight.
    """
    kept = Kept(room)
    shown: dict[str, int] = {}
    counts = []
    for _ in range(times):
        found: dict[str, int] = {}
        count = 0
        for key, weight in weights.items():
            image = None
            for lookup in order:
                if lookup == SHOWN:
                    image = shown.get(key)
                elif lookup == KEPT:
                    image = kept.get(key)
                else:
                    assert lookup == FETCHED, lookup
                    count += 1
                    image = weight
                    kept.put(key, weight)
                if image is not None:
                    break
            assert image == weight
            found[key] = weight
        shown = found
        counts.append(count)
    return counts


def test_the_pictures_of_a_menu_heavier_than_what_is_kept_are_fetched_once() -> None:
    """Three full-screen shapes turned by 45°, each with a wide shadow, have pictures of 2373
    pixels by 2373: 22.5 MB each, 67.6 MB together, against 67.1 MB (64 MiB) of bitmaps kept.
    Looked for as ``refreshPictures`` does, they are fetched once; looked for among the bitmaps
    kept only, as they were, all three are fetched again at every change.
    """
    text = dict(sources())["Editor.kt"]
    kept = re.search(
        r"private val drawn = object : LruCache<String, ImageBitmap>\((.+?)\) \{", text
    )
    assert kept is not None
    room = worth(kept[1])
    assert room == 64 * 1024 * 1024
    weighed = block(text, "private val drawn = object")
    assert "sizeOf(key: String, value: ImageBitmap) = value.width * value.height * 4" in weighed
    weight = 2373 * 2373 * 4
    three = dict.fromkeys("abc", weight)
    assert 2 * weight <= room < 3 * weight
    assert fetched(lookups(), three, room, 4) == [3, 0, 0, 0]
    assert fetched([KEPT, FETCHED], three, room, 4) == [3, 3, 3, 3]
    two = dict.fromkeys("ab", weight)  # they fit: fetched once either way
    assert fetched(lookups(), two, room, 4) == [2, 0, 0, 0]
    assert fetched([KEPT, FETCHED], two, room, 4) == [2, 0, 0, 0]


def drawing() -> tuple[str, str]:
    """Of the function of MenuCanvas.kt that draws the menu: what it draws inside ``clipRect``,
    which cuts at the edges of the menu, and all the rest of it.
    """
    body = function(dict(sources())["MenuCanvas.kt"], "MenuCanvas")
    cut = re.search(r"\bclipRect \{", body)
    assert cut is not None, "nothing cuts what is drawn beyond the menu"
    end = closing(body, cut.end() - 1)
    return body[cut.end() : end], body[: cut.start()] + body[end + 1 :]


def test_each_element_is_drawn_inside_the_menu_its_picture_where_it_is_placed() -> None:
    """A shadow or a turned shape goes beyond its box, and may go beyond the menu, where the
    disc cuts it: every element is drawn where the canvas cuts. A picture is drawn at the place
    and at the size that ``placed`` says for the box of its element on the screen; drawn in that
    box, a shadow would be squeezed into it. A picture that the core could not draw is crossed
    out in that box, the one that the picture would have been placed from: crossed out over
    the whole screen, one element that fails would hide the menu.
    """
    cut, rest = drawing()
    assert "for (element in ordered) {" in cut
    assert not re.search(r"\bdraw(?:Image|Hatched)\(", rest)
    assert re.findall(r"\bdrawFitted\((.*?)\)", rest) == ["it, screen, background.fit"]
    assert "val scale = size.width / menu.width" in rest
    assert "return Rect(rect.topLeft * scale, rect.size * scale)" in function(rest, "place")
    for line in (
        "val target = place(element)",
        "val picture = pictures[element.id] ?: continue",
        "val image = picture.image",
        "val shown = picture.placed(target, scale)",
    ):
        assert line in cut, line
    assert len(re.findall(r"\bval target = ", cut)) == 1
    drawn = [arguments(cut, found.end() - 1) for found in re.finditer(r"\bdrawImage\(", cut)]
    assert drawn == [
        ["image", "dstOffset = shown.topLeft.rounded()", "dstSize = shown.size.rounded()"]
    ]
    of_a_picture = cut[cut.index("val picture = pictures[element.id] ?: continue") :]
    failed = re.search(
        r"if \(image != null\) \{.+?\} else if \((.+?)\) \{(.+?)\}", of_a_picture, re.S
    )
    assert failed is not None
    assert failed[1] == "picture.error != null"
    assert failed[2].split() == ["drawHatched(target)"]
    assert re.findall(r"\bdrawHatched\((.*?)\)", cut) == ["target", "target"]


def test_an_image_is_drawn_at_its_opacity_and_a_missing_one_is_crossed_out() -> None:
    """The opacity of an image is a percentage, and what draws it takes a number from 0 to 1. A
    file that is missing is crossed out before the opacity is looked at: at 0 as well. The
    background of the menu, drawn by the same function, is wholly opaque.
    """
    cut, _ = drawing()
    branch = re.search(
        r"val image = fileImages\[element\.id\]\s+"
        r"val opacity = element\.content\.opacity\s+"
        r"if \(image == null\) \{\s*drawHatched\(target\)\s*\}"
        r" else if \((.+?)\) \{\s*drawFitted\((.+?)\)\s*\}",
        cut,
    )
    assert branch is not None
    given = arguments(f"({branch[2]})", 0)
    assert given[:3] == ["image", "target", "element.content.fit"] and len(given) == 4
    for opacity in range(101):
        assert worth(branch[1], opacity=opacity) is (opacity > 0), opacity
        assert worth(given[3], opacity=opacity) == opacity / 100, opacity
    fitted = function(dict(sources())["MenuCanvas.kt"], "DrawScope.drawFitted")
    assert arguments(fitted, fitted.index("("))[3] == "alpha: Float = 1f"
    [drawn] = [
        arguments(fitted, found.end() - 1) for found in re.finditer(r"\bdrawImage\(", fitted)
    ]
    assert "alpha = alpha" in drawn


Box = tuple[float, float, float, float]


def placed(picture: Mapping[str, Any], box: Box, scale: float) -> Box:
    """Where MenuCanvas.kt draws a picture (``picture``: what the core says of it) when the box
    of its element is ``box`` on the screen, a pixel of the menu being ``scale`` pixels there:
    left, top, width and height. ``ElementPicture.placed``, what it works out of the picture as
    a whole before anything else (whether it covers its box) and ``along``, which it calls for
    each axis, are read in the Kotlin, and their arithmetic is worked out by :func:`worth`.
    """
    canvas = dict(sources())["MenuCanvas.kt"]
    body = function(canvas, "ElementPicture.placed")
    assert body.startswith("fun ElementPicture.placed(box: Rect, scale: Float): Rect {")
    values: dict[str, Any] = {
        "left": picture["left"],
        "top": picture["top"],
        "width": picture["width"],
        "height": picture["height"],
        "boxWidth": picture["box_width"],
        "boxHeight": picture["box_height"],
        "scale": float(scale),
    }
    on_the_screen = ("box_left", "box_top", "box_width", "box_height")
    values.update(zip(on_the_screen, map(float, box), strict=True))
    for name, expression in re.findall(r"^ *val (\w+) = (.+)$", body, re.M):
        values[name] = worth(re.sub(r"\bbox\.(\w+)", r"box_\1", expression), **values)
    rule = function(canvas, "along")
    names = [each.partition(":")[0].strip() for each in arguments(rule, rule.index("("))]
    chosen = re.search(
        r"return if \((.+?)\) \{\s*Pair\((.+?)\)\s*\} else \{\s*Pair\((.+?)\)\s*\}", rule, re.S
    )
    assert chosen is not None
    axes = re.findall(r"val \((\w+), (\w+)\) = along\(([^()]*)\)", body)
    assert len(axes) == 2
    for start, length, given in axes:
        own = [re.sub(r"\bbox\.(\w+)", r"box_\1", each) for each in arguments(f"({given})", 0)]
        along = {name: worth(each, **values) for name, each in zip(names, own, strict=True)}
        for name, expression in re.findall(r"^ *val (\w+) = (.+)$", rule, re.M):
            along[name] = worth(expression, **along)
        first = worth(chosen[1], **along)
        assert isinstance(first, bool)
        pair = arguments(f"({chosen[2 if first else 3]})", 0)
        values[start], values[length] = (worth(each, **along) for each in pair)
    result = re.search(r"return Rect\(Offset\((\w+), (\w+)\), Size\((\w+), (\w+)\)\)", body)
    assert result is not None
    x, y, across, down = (values[name] for name in result.groups())
    return x, y, across, down


def handled(session: Any, pictures: Any) -> tuple[tuple[int, int, int, int], dict[str, Any]]:
    """The box by which the phone handles the only element of the project of ``session``, and
    what the core says of its picture.
    """
    [menu] = session.state()["menus"]
    [element] = menu["elements"]
    [picture] = pictures.of_menu(session.project.menus[0], ButtonState.NORMAL).values()
    return (element["x"], element["y"], element["width"], element["height"]), picture


def on_screen(box: tuple[int, int, int, int], scale: float) -> Box:
    x, y, width, height = (each * scale for each in box)
    return x, y, width, height


def asked(box: tuple[int, int, int, int]) -> dict[str, int]:
    """``box`` as ``set_rect`` takes it."""
    return dict(zip(("x", "y", "width", "height"), box, strict=True))


def alone(editor: ModuleType, element: TextElement | ShapeElement) -> tuple[Any, dict[str, str]]:
    """A project whose menu holds ``element`` alone, edited as on the phone, and what names the
    element in a change.
    """
    project = Project.new("Picture")
    project.menus[0].elements = [copy.deepcopy(element)]  # the editor changes it in place
    return editor.Editor(project), {"menu_id": project.menus[0].id, "element_id": element.id}


@pytest.mark.parametrize("scale", [1.0, 0.5])
@pytest.mark.parametrize(
    ("element", "box", "there"),
    [
        (
            ShapeElement(rect=Rect(600, 500, 600, 6), shadow=True),
            (600, 500, 600, 60),
            (597, 497, 614, 74),
        ),
        (
            ShapeElement(rect=Rect(600, 500, 600, 6), shadow=True),
            (600, 500, 100, 10),
            (597, 497, 114, 24),
        ),
        (
            ShapeElement(
                rect=Rect(600, 500, 600, 6), shadow=True, shadow_dx=0, shadow_dy=40, shadow_blur=0
            ),
            (600, 500, 600, 60),
            (599, 500, 602, 101),
        ),
        (
            TextElement(
                text="Été à Noël", rect=Rect(100, 200, 700, 120), outline_width=4, shadow=True
            ),
            (100, 200, 1400, 120),
            (77, 177, 1450, 170),
        ),
        (
            TextElement(text="Été à Noël", rect=Rect(100, 200, 700, 120), outline_width=4),
            (100, 200, 200, 120),
            (83, 183, 234, 154),
        ),
        (
            ShapeElement(rect=Rect(600, 500, 600, 60), rotation=90, shadow=True),
            (870, 230, 60, 300),
            (867, 227, 74, 314),
        ),
        (
            ShapeElement(rect=Rect(600, 500, 600, 60), rotation=90),
            (870, 230, 200, 600),
            (870, 230, 200, 600),
        ),
        (
            ShapeElement(rect=Rect(600, 400, 400, 125)),
            (600, 400, 800, 250),
            (600, 400, 800, 250),
        ),
    ],
    ids=[
        "line with a shadow, made higher",
        "line with a shadow, made shorter",
        "line with a sharp shadow below it",
        "title with an outline and a shadow, made wider",
        "title with an outline, made narrower",
        "band turned a quarter turn, with a shadow",
        "band turned a quarter turn",
        "shape without an effect",
    ],
)
def test_a_picture_whose_box_is_resized_keeps_at_its_size_what_it_draws_around_it(
    editor: ModuleType,
    preview: ModuleType,
    element: TextElement | ShapeElement,
    box: tuple[int, int, int, int],
    there: tuple[int, int, int, int],
    scale: float,
) -> None:
    """While the corner of an element is dragged, its picture is still the one drawn for the
    box that it had. A picture that covers its box (a shadow, an outline, a quarter turn) is
    stretched by what the box gains, and no more: it goes where the picture drawn for the new
    box then goes, at the same size. Stretched as its box is, the picture of a line 6 pixels
    high with a shadow, made 60 high, would be 200 pixels high, from 30 pixels above the line.
    """
    session, where = alone(editor, element)
    pictures = preview.Pictures()
    _, before = handled(session, pictures)
    session.apply("set_rect", {**where, **asked(box)})
    now, after = handled(session, pictures)
    assert now == box and after["key"] != before["key"]
    redrawn = (box[0] + after["left"], box[1] + after["top"], after["width"], after["height"])
    assert redrawn == there
    assert placed(before, on_screen(box, scale), scale) == on_screen(there, scale)


@pytest.mark.parametrize(
    ("rect", "offset", "drawn", "there"),
    [
        (Rect(300, 300, 400, 10), None, (24, -100, 352, 210), (129, 200, 352, 210)),
        (Rect(300, 300, 400, 10), (100, 0), (24, -101, 453, 212), (129, 199, 453, 212)),
        (Rect(300, 300, 400, 10), (-100, 0), (-77, -101, 453, 212), (28, 199, 453, 212)),
        (Rect(300, 300, 10, 400), None, (-100, 24, 210, 352), (200, 129, 210, 352)),
        (Rect(300, 300, 10, 400), (0, 100), (-101, 24, 212, 453), (199, 129, 212, 453)),
        (Rect(300, 300, 10, 400), (0, -100), (-101, -77, 212, 453), (199, 28, 212, 453)),
    ],
    ids=[
        "inside its box",
        "beyond the right of its box only",
        "beyond the left of its box only",
        "inside its box above and below",
        "beyond the bottom of its box only",
        "beyond the top of its box only",
    ],
)
def test_a_picture_that_does_not_reach_both_sides_of_its_box_keeps_its_size_about_the_middle(
    editor: ModuleType,
    preview: ModuleType,
    rect: Rect,
    offset: tuple[int, int] | None,
    drawn: tuple[int, int, int, int],
    there: tuple[int, int, int, int],
) -> None:
    """A band 400 wide turned by 30° has a picture 352 wide, 24 pixels inside its box on each
    side. Its box made 10 wide, the picture keeps its width, its middle in the middle of the box:
    with what is around the box kept, as for a shadow, it would be 38 pixels wide the wrong way
    round, and stretched as its box is, 9 pixels wide. With a sharp shadow 100 pixels to one
    side, the picture goes beyond that side of the box and not the other: it does not cover the
    box either, and its middle stays as far from the middle of the box as it was. The same band
    standing, 400 high, has the same picture turned: 24 pixels inside its box above and below,
    and beyond the bottom or the top of it only with a shadow 100 pixels down or up. Made 10
    high, it keeps its height.
    """
    dx, dy = offset or (0, 0)
    band = ShapeElement(
        rect=rect, rotation=30, shadow=offset is not None, shadow_dx=dx, shadow_dy=dy, shadow_blur=0
    )
    session, where = alone(editor, band)
    pictures = preview.Pictures()
    was, before = handled(session, pictures)
    assert was == dataclasses.astuple(rect) and drawn_at(before) == drawn
    assert (before["box_width"], before["box_height"]) == was[2:]
    assert not all(covered(drawn, was))
    session.apply("set_rect", {**where, **asked((300, 300, 10, 10))})
    box, _ = handled(session, pictures)
    assert box == (300, 300, 10, 10)
    assert there[2:] == drawn[2:]
    from_the_middle = off_the_middle(drawn, (0, 0, *was[2:]))  # when the picture was drawn
    assert off_the_middle(there, box) == from_the_middle
    for scale in (1.0, 0.5):
        x, y, across, down = placed(before, on_screen(box, scale), scale)
        assert (x, y, across, down) == on_screen(there, scale)
        assert across > 0 and down > 0
        shown = off_the_middle((x, y, across, down), on_screen(box, scale))
        assert shown == (from_the_middle[0] * scale, from_the_middle[1] * scale)


def drawn_at(picture: Mapping[str, Any]) -> tuple[int, int, int, int]:
    """Where a picture is from the corner of the box that it was drawn for, and its size."""
    return picture["left"], picture["top"], picture["width"], picture["height"]


def off_the_middle(
    drawn: tuple[float, float, float, float], box: tuple[float, float, float, float]
) -> tuple[float, float]:
    """How far the middle of a picture is from the middle of a box, across and down: ``drawn``
    is where the picture is and its size, ``box`` where the box is and its size.
    """
    return (
        drawn[0] + drawn[2] / 2 - (box[0] + box[2] / 2),
        drawn[1] + drawn[3] / 2 - (box[1] + box[3] / 2),
    )


def covered(drawn: tuple[int, int, int, int], box: tuple[int, int, int, int]) -> tuple[bool, bool]:
    """Whether a picture reaches both sides of the box that it was drawn for, across and down."""
    left, top, width, height = drawn
    return left <= 0 and left + width >= box[2], top <= 0 and top + height >= box[3]


@pytest.mark.parametrize(
    ("band", "box", "drawn", "there"),
    [
        (
            ShapeElement(rect=Rect(300, 300, 400, 10), rotation=30),
            (300, 300, 400, 110),
            (24, -100, 352, 210),
            (324, 250, 352, 210),
        ),
        (
            ShapeElement(rect=Rect(300, 300, 10, 400), rotation=60),
            (300, 300, 110, 400),
            (-171, 95, 352, 210),
            (179, 395, 352, 210),
        ),
    ],
    ids=["beyond its box above and below only", "beyond its box on the left and right only"],
)
def test_a_picture_that_covers_its_box_one_way_only_keeps_its_size_both_ways(
    editor: ModuleType,
    preview: ModuleType,
    band: ShapeElement,
    box: tuple[int, int, int, int],
    drawn: tuple[int, int, int, int],
    there: tuple[int, int, int, int],
) -> None:
    """A band 400 long and 10 thick, turned by 30°, has a picture 352 wide and 210 high: 100
    pixels beyond its box above and below, 24 pixels short of it on each side. It does not
    cover its box, and one rule places the whole of a picture: the band made 110 thick, its
    picture keeps its size about the middle of the box, at (324, 250), until the one of the new
    box is drawn, 402 by 296. Each way on its own, it would take down what the box gains there
    and be 310 high from (324, 200): neither its size nor the one to come.
    """
    session, where = alone(editor, band)
    pictures = preview.Pictures()
    was, before = handled(session, pictures)
    assert drawn_at(before) == drawn
    assert sorted(covered(drawn, was)) == [False, True]
    session.apply("set_rect", {**where, **asked(box)})
    now, after = handled(session, pictures)
    assert now == box and after["key"] != before["key"]
    assert there[2:] == drawn[2:]
    assert off_the_middle(there, box) == off_the_middle(drawn, (0, 0, *was[2:]))
    for scale in (1.0, 0.5):
        assert placed(before, on_screen(box, scale), scale) == on_screen(there, scale)


@pytest.mark.parametrize("scale", [1.0, 0.5])
@pytest.mark.parametrize(
    ("drawn", "there"),
    [
        ((-6, -6, 412, 112), (294, 294, 512, 162)),
        ((0, -6, 406, 112), (300, 294, 506, 162)),
        ((1, -6, 405, 112), (351, 319, 405, 112)),
        ((-6, -6, 406, 112), (294, 294, 506, 162)),
        ((-6, -6, 405, 112), (344, 319, 405, 112)),
        ((-6, 0, 412, 106), (294, 300, 512, 156)),
        ((-6, 1, 412, 105), (344, 326, 412, 105)),
        ((-6, -6, 412, 106), (294, 294, 512, 156)),
        ((-6, -6, 412, 105), (344, 319, 412, 105)),
    ],
    ids=[
        "beyond each side",
        "from the left side",
        "a pixel short of the left side",
        "up to the right side",
        "a pixel short of the right side",
        "from the top side",
        "a pixel short of the top side",
        "down to the bottom side",
        "a pixel short of the bottom side",
    ],
)
def test_a_picture_covers_its_box_from_its_very_sides_and_not_from_a_pixel_short_of_one(
    drawn: tuple[int, int, int, int], there: tuple[int, int, int, int], scale: float
) -> None:
    """The edges of covering, on the numbers of a picture rather than on a shape: a picture
    drawn for a box 400 by 100, 6 pixels beyond it on three sides, and on the fourth beyond it
    too, from that very side, or a pixel short of it. Its box made 100 wider and 50 higher, at
    (300, 300), a picture that covers takes what the box gains; one that falls a pixel short of
    any side keeps its size, its middle 50 to the right and 25 down from where it was.
    """
    picture = dict(zip(("left", "top", "width", "height"), drawn, strict=True))
    picture.update(box_width=400, box_height=100)
    box = (300, 300, 500, 150)
    if there[2:] == drawn[2:]:
        assert off_the_middle(there, box) == off_the_middle(drawn, (0, 0, 400, 100))
    assert placed(picture, on_screen(box, scale), scale) == on_screen(there, scale)


@pytest.mark.parametrize(
    ("band", "quarter", "turned", "drawn", "there"),
    [
        (
            ShapeElement(rect=Rect(600, 500, 600, 60), rotation=75),
            90,
            (870, 230, 60, 600),
            (193, -268, 214, 596),
            (793, 232, 214, 596),
        ),
        (
            ShapeElement(rect=Rect(600, 500, 600, 60), rotation=105),
            90,
            (870, 230, 60, 600),
            (193, -268, 214, 596),
            (793, 232, 214, 596),
        ),
        (
            ShapeElement(rect=Rect(600, 500, 600, 60), rotation=255),
            270,
            (870, 230, 60, 600),
            (193, -268, 214, 596),
            (793, 232, 214, 596),
        ),
        (
            ShapeElement(rect=Rect(600, 500, 600, 60), rotation=75, shadow=True),
            90,
            (870, 230, 60, 600),
            (190, -271, 228, 610),
            (790, 229, 228, 610),
        ),
        (
            ShapeElement(rect=Rect(600, 200, 60, 600), rotation=75),
            90,
            (330, 470, 600, 60),
            (-268, 193, 596, 214),
            (332, 393, 596, 214),
        ),
    ],
    ids=[
        "from 75 to 90 degrees",
        "from 105 to 90 degrees",
        "from 255 to 270 degrees",
        "with a shadow",
        "a box that is higher than wide",
    ],
)
def test_the_picture_of_a_shape_turned_to_a_quarter_turn_keeps_its_size_meanwhile(
    editor: ModuleType,
    preview: ModuleType,
    band: ShapeElement,
    quarter: int,
    turned: tuple[int, int, int, int],
    drawn: tuple[int, int, int, int],
    there: tuple[int, int, int, int],
) -> None:
    """A step of its rotation brings a band from 75° to 90°: the box by which the phone handles
    it becomes the one that it fills standing, 60 wide and 600 high, about the same middle, and
    the picture of 75° is shown until that of 90° is drawn. It was 214 wide and 596 high, beyond
    its box above and below and short of its sides: it does not cover its box, and keeps its
    size about the middle of the new one, at (793, 232). Each way on its own, it would take
    down what the box gains there, 540 pixels, and be 1136 high from 38 pixels above the menu;
    stretched as its box is, 21 wide and 5960 high.
    """
    session, where = alone(editor, band)
    pictures = preview.Pictures()
    was, before = handled(session, pictures)
    assert was == dataclasses.astuple(band.rect)
    assert drawn_at(before) == drawn
    assert sorted(covered(drawn, was)) == [False, True]
    session.apply("set_element", {**where, "field": "rotation", "value": quarter})
    now, after = handled(session, pictures)
    assert now == turned and after["key"] != before["key"]
    assert there[2:] == drawn[2:]
    assert off_the_middle(there, turned) == off_the_middle(drawn, (0, 0, *was[2:]))
    for scale in (1.0, 0.5):
        assert placed(before, on_screen(turned, scale), scale) == on_screen(there, scale)


def test_the_picture_of_a_shape_turned_away_from_a_quarter_turn_fills_its_new_box_meanwhile(
    editor: ModuleType, preview: ModuleType
) -> None:
    """What no rule on the numbers of a picture helps: at a quarter turn the picture of a band
    is exactly its box, as that of a shape that is not turned. A step of its rotation from 90°
    to 105° gives the band back the box of its rectangle, and the picture of 90°, which covers
    its box, is stretched into it until that of 105° is drawn, as for a resize.
    """
    session, where = alone(editor, ShapeElement(rect=Rect(600, 500, 600, 60), rotation=90))
    pictures = preview.Pictures()
    standing, before = handled(session, pictures)
    assert standing == (870, 230, 60, 600) and drawn_at(before) == (0, 0, 60, 600)
    session.apply("set_element", {**where, "field": "rotation", "value": 105})
    lying, after = handled(session, pictures)
    assert lying == (600, 500, 600, 60) and drawn_at(after) == (193, -268, 214, 596)
    assert placed(before, on_screen(lying, 1.0), 1.0) == (600, 500, 600, 60)


@pytest.mark.parametrize("scale", [1.0, 0.5625, 1.5])
@pytest.mark.parametrize(
    "element",
    [
        ShapeElement(rect=Rect(600, 400, 400, 125)),
        ShapeElement(rect=Rect(600, 500, 600, 6), shadow=True),
        ShapeElement(rect=Rect(40, 40, 360, 220), shadow=True, shadow_dx=-60, shadow_dy=-60),
        TextElement(text="Été à Noël", rect=Rect(100, 200, 700, 120), outline_width=4),
        ShapeElement(rect=Rect(900, 300, 301, 200), rotation=270, shadow=True, shadow_dx=-20),
        ShapeElement(rect=Rect(300, 300, 400, 10), rotation=30),
        ShapeElement(rect=Rect(300, 300, 10, 400), rotation=60),
        ShapeElement(rect=Rect(300, 300, 40, 20), rotation=30, shadow=True),
    ],
    ids=[
        "no effect",
        "shadow",
        "shadow up and to the left",
        "outline",
        "quarter turn and shadow",
        "free angle, inside its box across",
        "free angle, inside its box down",
        "free angle and shadow",
    ],
)
def test_a_picture_whose_box_has_the_size_drawn_is_at_its_place_and_at_its_size(
    editor: ModuleType, preview: ModuleType, element: TextElement | ShapeElement, scale: float
) -> None:
    """An element that is only shown, or moved, has the box that its picture was drawn for: the
    picture is at its place from the corner of that box, at its own size, on a screen of any
    size. A place before the box is one before it on the screen, and one after it one after it.
    """
    session, where = alone(editor, element)
    pictures = preview.Pictures()
    (x, y, width, height), picture = handled(session, pictures)
    for moved in ((x, y), (x + 130, y - 20)):
        box = (*moved, width, height)
        session.apply("set_rect", {**where, **asked(box)})
        assert handled(session, pictures) == (box, picture)  # moved: the same picture
        at_its_place = (box[0] + picture["left"], box[1] + picture["top"])
        own = (picture["width"], picture["height"])
        assert placed(picture, on_screen(box, scale), scale) == on_screen(
            (*at_its_place, *own), scale
        )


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
        "Desplazamiento X",
        "Scostamento X",
    ),
    "property_shadow_dy": (
        "Vertical offset",
        "Décalage vertical",
        "Vertikaler Versatz",
        "Desplazamiento Y",
        "Scostamento Y",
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


#: The two offsets of a shadow, by the text that the desktop application has translated.
OFFSETS = {"property_shadow_dx": "Décalage horizontal", "property_shadow_dy": "Décalage vertical"}


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_offsets_of_a_shadow_have_the_names_of_the_catalogs_of_the_desktop(
    folder: str,
) -> None:
    """The table above repeats the words of the desktop application, and would not notice that
    a catalog changes without the phone, or the phone without it. The names of the two offsets
    were shortened in Spanish and in Italian for the properties panel of the desktop to hold
    them: they are read here from the catalogs themselves, and in French from the source texts.
    """
    language = folder.partition("-")[2] or "en"
    found = texts(folder)
    if language == SOURCE_LANGUAGE:
        translated = {french: french for french in OFFSETS.values()}
    else:
        catalog = parse_po((LOCALE_DIR / f"{language}.po").read_text(encoding="utf-8"))
        translated = {
            message.msgid: message.translations[0]
            for message in catalog
            if message.msgctxt is None and not message.obsolete
        }
    for name, french in OFFSETS.items():
        assert translated[french], f"{language}: {french} is not translated"
        assert found[name] == [translated[french]], f"{folder}: {name}"


def test_every_text_asked_exists() -> None:
    names = set(texts("values"))
    reads = re.compile(r"R\.(?:string|plurals)\.(\w+)")
    asked = {name for _, text in sources() for name in reads.findall(text)}
    assert asked <= names, asked - names
