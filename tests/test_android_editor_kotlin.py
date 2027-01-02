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
    MAX_SUBTITLE_OFFSET_MS,
    AudioStreamInfo,
    Button,
    ButtonState,
    ImageElement,
    MediaInfo,
    MenuResolution,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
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
    following = re.compile(r"^(?:private |internal )?fun ", re.M).search(text, start + 1)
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
        # An `edit()` with no argument is the editor of the preferences (UiSettings.kt), not of
        # the project.
        if not given:
            continue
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


def rows(text: str, piece: str, seen: frozenset[str] = frozenset(), under: str = "") -> set[str]:
    """The fields that the rows of ``piece`` of Properties.kt set, those of the functions of that
    file that it calls for some of its rows among them (the phone and the tablet call the same).
    ``under``: what the setter that it was given puts before the name of each field.
    """
    fields = {
        under + field.replace("$state", state)
        for field in re.findall(r'(?<![\w.])set\("([\w.$]+)"', piece)
        for state in ("normal", "selected", "activated")
    }
    for call in re.finditer(r"(?<!fun )\b([A-Z]\w+)\(", piece):
        helper = call[1]
        if helper in seen or not re.search(rf"^(?:private |internal )?fun {helper}\(", text, re.M):
            continue
        given = arguments(piece, call.end() - 1)
        prefix = label_effects(text) if "ofLabel(set)" in given else under
        fields |= rows(text, function(text, helper), seen | {helper}, prefix)
    return fields


def label_effects(text: str) -> str:
    """What the setter of the rows of the label of a button (``ofLabel``) puts before each field
    of Properties.kt.
    """
    assert "set(LABEL_EFFECTS + field, value, merge)" in function(text, "ofLabel")
    found = re.search(r'\bconst val LABEL_EFFECTS = "([\w.]+)"', text)
    assert found is not None
    return found[1]


def branch(text: str, kind: str, owner: str = "ElementProperties") -> str:
    """What the properties of an element do for one kind of content: the lines of its branch of
    the ``when`` of ``owner`` (the column of the phone, or a tab of the tablet), from its arrow to
    the next branch or to the end.
    """
    body = function(text, owner)
    opening = body.index("{", body.index("when (val content = element.content)"))
    inner = body[opening + 1 : closing(body, opening)]
    start = inner.index(f"is ElementContent.{kind} ->")
    following = re.compile(r"is ElementContent\.\w+ ->").search(inner, start + 1)
    return inner[start : following.start() if following else len(inner)]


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
    offered = {
        TextElement: rows(text, branch(text, "Words")),
        ImageElement: rows(text, branch(text, "Picture")) | {"path"},
        ShapeElement: rows(text, branch(text, "Shape")),
        Button: rows(text, branch(text, "Push")),
    }
    for kind, fields in editor._ELEMENT_FIELDS.items():
        assert offered[kind] == fields - shared, kind.__name__
    assert '"field" to "path"' in dict(sources())["Editor.kt"]


def test_the_tabs_of_the_tablet_offer_every_field_that_the_column_of_the_phone_offers(
    editor: ModuleType,
) -> None:
    """The window of the tablet shows the properties of an element on two tabs, **Properties** and
    **Style**, where the phone has one column: between them, each kind of element has the rows
    that the column of the phone has, the effects included, and the rows that every kind has
    (the name and the two switches) come with the tab of the properties, outside the ``when``.
    """
    sources_by_file = dict(sources())
    properties, tabs = sources_by_file["Properties.kt"], sources_by_file["InspectorTabs.kt"]
    shared = {"name", "visible", "locked"}
    assert shared <= rows(properties, function(tabs, "ElementPropertiesTab"))
    kinds = {TextElement: "Words", ImageElement: "Picture", ShapeElement: "Shape", Button: "Push"}
    for kind, content in kinds.items():
        offered: set[str] = {"path"} if kind is ImageElement else set()
        for tab in ("ElementPropertiesTab", "StyleTab"):
            offered |= rows(properties, branch(tabs, content, tab))
        assert offered == editor._ELEMENT_FIELDS[kind] - shared, kind.__name__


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
    """What a number field sets of an element or, when it sets nothing of one, what it does (the
    offset of a subtitle track sets a number of a track: ``offset_ms``)."""
    found = re.search(r'(?<![\w.])set\("([\w.$]+)"', field["commit"])
    if found:
        return found[1]
    sent = re.search(r'"(\w+)" to it\b', field["commit"])
    return sent[1] if sent else field["commit"]


def kotlin_constants() -> dict[str, int]:
    """The numbers that the Kotlin sources name (``private const val MAX_SUBTITLE_OFFSET_MS =
    3_600_000``), under their names."""
    found: dict[str, int] = {}
    for _, text in sources():
        for name, number in re.findall(r"\bconst val (\w+) = (-?[\d_]+)\b", text):
            found[name] = int(number.replace("_", ""))
    return found


def written_out(expression: str) -> str:
    """An expression of numbers with the constants of the Kotlin sources replaced by their
    numbers."""
    constants = kotlin_constants()

    def number(name: re.Match[str]) -> str:
        return str(constants.get(name[0], name[0]))

    return re.sub(r"\b[A-Z][A-Z0-9_]+\b", number, expression)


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
    The ends of what a number field admits (``range.first`` or ``admitted.first``, and ``last``)
    are the names ``first`` and ``last``.

    Only what means the same in both languages is taken, and all the rest is refused. ``mod`` is
    the ``%`` of Python, whose result has the sign of the divisor; the ``%`` of Kotlin has the
    sign of the dividend (-15 % 360 is -15 there), so it is refused. A quotient is taken when
    one of its two numbers is not whole: Kotlin cuts the quotient of two whole numbers, Python
    does not. ``100f`` is the number 100, not whole. ``!`` is taken before a name alone
    (``!locked``): in front of anything else it binds tighter in Kotlin than ``not`` does in
    Python. ``true`` and ``false`` are the two booleans.
    """
    python = re.sub(r"\b(?:range|admitted)\.(first|last)\b", r"\1", " ".join(expression.split()))
    called = re.compile(r"\(([^()]*)\)\.(mod|coerceIn)\(([^()]*)\)")
    while called.search(python):
        python = called.sub(r"\2(\1, \3)", python)
    python = python.replace("&&", " and ").replace("||", " or ")
    python = re.sub(r"!(?!=)(\w+(?:\.\w+)*)", r"(not \1)", python)
    python = re.sub(r"\b(true|false)\b", lambda match: match[1].capitalize(), python)
    python = re.sub(r"\b(\d+)f\b", r"\1.0", python)
    assert re.fullmatch(r"[\w\s+\-*/<>=(),.]+", python), f"not understood: {expression}"

    def of(node: ast.expr) -> Any:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float, bool):
            return node.value
        if isinstance(node, ast.Name) and node.id in names:
            return names[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -of(node.operand)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            value = of(node.operand)
            assert isinstance(value, bool), f"neither true nor false: {expression}"
            return not value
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
            if node.func.id == "minOf" and len(given) == 2:
                return min(given)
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
    assert "toIntOrNull()?.takeIf { it in admitted }?.let(commit)" in typed["onValueChange"]
    assert typed["isError"] == "text.trim().toIntOrNull()?.let { it !in admitted } ?: true"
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
    the capitals of a text. X and Y have it while the element starts before the menu, where their
    range starts below zero. Every other number keeps the keyboard of the numbers.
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
    assert "keyboardOptions = keyboardFor(admitted)" in box
    menu = {"width": 1920, "height": 1080}
    starts = (-420, 0, 100)  # an element that starts before the menu, at its edge, inside it
    with_a_sign: dict[str, set[int]] = {}
    for field in number_fields():
        for start in starts:
            element = {"x": start, "y": start, "width": 300, "height": 200}
            first = end_of(field["range"].partition("..")[0], menu, element)
            negative = worth(chosen[1], first=first)
            assert negative is (first < 0), field["range"]
            if negative:
                with_a_sign.setdefault(set_by(field), set()).add(start)
    assert with_a_sign == {
        "shadow_dx": set(starts),
        "shadow_dy": set(starts),
        "offset_ms": set(starts),  # the offset of a subtitle track, from -1 h to +1 h
        place_commit("x"): {-420},  # only while the element starts before the menu
        place_commit("y"): {-420},
    }


def end_of(expression: str, menu: Mapping[str, int], element: Mapping[str, int]) -> Any:
    """What an end of the range of a number field is worth, for a menu of that width and height
    and an element of that box (``x``, ``y``, ``width``, ``height``).
    """
    known = {f"menu_{name}": menu[name] for name in ("width", "height")}
    known |= {f"element_{name}": number for name, number in element.items()}
    known |= kotlin_constants()
    return worth(re.sub(r"\b(menu|element)\.(\w+)\b", r"\1_\2", expression), **known)


#: What labels the field of each number of the box of an element (Properties.kt).
PLACE_LABELS = {
    '"X"': "x",
    '"Y"': "y",
    "stringResource(R.string.property_width)": "width",
    "stringResource(R.string.property_height)": "height",
}


def place_calls() -> dict[str, list[str]]:
    """The call of NumberField that makes the field of each number of the box of an element
    (Properties.kt), by that number, with every argument that it gives pinned, as :func:`rect_key`
    pins the call that sends the numbers: the label, the number shown, the range, the key that
    makes the field again when the project changes, what it commits, whether it is enabled (not
    for a locked element) and its step. No other argument is given, so ``wraps`` is its default.
    The tests that work a field out read its range and its step as they stand; the rest is held
    here, so that a field cannot be made editable on a locked element, nor step by another number
    than the others, nor be made again by another key, without a test failing.
    """
    ranges = {
        "x": "minOf(0, element.x)..maxOf(menu.width, element.x)",
        "y": "minOf(0, element.y)..maxOf(menu.height, element.y)",
        "width": "1..maxOf(menu.width, element.width)",
        "height": "1..maxOf(menu.height, element.height)",
    }
    found: dict[str, list[str]] = {}
    for file, given in calls(r"(?<!\w)NumberField\("):
        side = PLACE_LABELS.get(given[0])
        if side is not None:
            assert file == "Properties.kt" and side not in found, (file, side)
            found[side] = given
    assert sorted(found) == sorted(BOX)
    for side, given in found.items():
        assert given == [
            next(label for label, number in PLACE_LABELS.items() if number == side),
            f"element.{side}",
            ranges[side],
            "sync",  # the key of the project and of the element, as the other fields have it
            place_commit(side),
            "!element.locked",
            "10",
        ], side
    return found


def place_fields() -> dict[str, dict[str, str]]:
    """The fields of the place and of the size of an element, by the number of its box that each
    shows.
    """
    place_calls()
    found: dict[str, dict[str, str]] = {}
    for field in number_fields():
        name = PLACE_LABELS.get(field["label"])
        if name is not None:
            assert name not in found, name
            found[name] = field
    assert sorted(found) == ["height", "width", "x", "y"]
    return found


def steps() -> tuple[str, str, str]:
    """What gives the − and the + of a number field that does not go round its range: when each
    is offered, and where its step leads (Kotlin expressions of ``NumberField``).
    """
    body = function(dict(sources())["Fields.kt"], "NumberField")
    stepped = re.search(r"val next = if \(wraps\) \{(.+?)\} else \{(.+?)\}", body, re.S)
    assert stepped is not None
    assert " ".join(block(body, "fun stepped(").split()).endswith(STEPPED)  # shown, committed
    buttons = [arguments(body, match.end() - 1) for match in re.finditer(r"SymbolButton\(", body)]
    [less, more] = [
        argument.partition(" = ")[2]
        for button in buttons
        for argument in button
        if argument.startswith("enabled = ")
    ]
    return less, more, stepped[2]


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
    typed above 1080 was left aside. The range of a field is what the menu holds, or the length
    shown when it is longer; + stops at its end. A number that the field gives, typed or
    stepped, reaches the editor, which keeps it, as the computer does: one press of − gives 1910
    for a band 1920 high, which stays 1910 high, where the editor once made it 1080. A side that
    is not longer than the menu never grows beyond it: + stops at the menu, and the editor cuts
    a number beyond the end of the field to that end.
    """
    session, where = alone(editor, element)
    [menu] = session.state()["menus"]
    names = ("x", "y", "width", "height")

    def box() -> dict[str, int]:
        [state] = session.state()["menus"][0]["elements"]
        return {name: state[name] for name in names}

    was = dict(zip(names, shown, strict=True))
    assert box() == was
    less, more, stepped = steps()
    for side in ("width", "height"):
        field = place_fields()[side]
        assert field["value"] == f"element.{side}" and field["wraps"] == "false", side
        assert field["commit"] == place_commit(side), side
        value, held = was[side], menu[side]
        first, last = (end_of(end, menu, was) for end in field["range"].split(".."))
        assert (first, last) == (1, max(held, value)), side
        offered = {"value": value, "wraps": False, "enabled": True, "first": first, "last": last}
        assert worth(less, **offered) is True, side
        assert worth(more, **offered) is (value < held), side
        step = int(field["step"])
        given = [worth(stepped, value=value, by=-step, first=first, last=last)]
        given.append(value + step if value < held else held + 1)  # stepped up, or typed
        assert given[0] == value - step and all(first <= number <= last for number in given)
        for number in given:
            session.apply("set_rect", {**where, **was, side: number})
            assert box() == {**was, side: number}, (side, number)
            session.undo()
            assert box() == was
        session.apply("set_rect", {**where, **was, side: last + 1})  # not let through by the field
        assert box()[side] == last, side
        session.undo()
        assert box() == was


@pytest.mark.parametrize(
    ("element", "shown"),
    [
        (ShapeElement(id="b", rect=Rect(100, 100, 300, 200)), (100, 100, 300, 200)),
        (ShapeElement(id="b", rect=Rect(0, 430, 1920, 220), rotation=90), (850, -420, 220, 1920)),
        (
            ShapeElement(id="b", shape=ShapeKind.ARROW, rect=Rect(10, 100, 100, 301), rotation=90),
            (-91, 200, 301, 100),
        ),
        (
            ShapeElement(
                id="b", shape=ShapeKind.ARROW, rect=Rect(1830, 400, 301, 100), rotation=90
            ),
            (1930, 299, 100, 301),
        ),
        (
            ShapeElement(
                id="b", shape=ShapeKind.ARROW, rect=Rect(500, 1000, 100, 301), rotation=90
            ),
            (399, 1100, 301, 100),
        ),
    ],
    ids=[
        "inside the menu",
        "a band that stands from above the menu",
        "an arrow that lies from before the menu",
        "an arrow that stands beyond the right edge of the menu",
        "an arrow that lies below the bottom edge of the menu",
    ],
)
def test_a_field_of_the_place_admits_the_start_that_it_shows_even_before_the_menu(
    editor: ModuleType, element: ShapeElement, shown: tuple[int, int, int, int]
) -> None:
    """A shape turned a quarter turn where it lies may start above the menu, before its left
    edge, beyond its right one or below its bottom one: the field of that start shows it, and
    admits it, as the field of the computer does. Judged by the menu alone, the band that stands
    from 420 pixels above the menu showed its Y as an error, with − taken away, and one press of
    + gave 0: the band went 420 pixels down. The range of a field is what the menu holds, and
    goes on to the start shown when that is beyond; − or + stops there. A number that the field
    lets through, stepped or typed before the menu, gives the box shown with that start, as on
    the computer: one press of + takes the band 10 pixels down.
    """
    session, where = alone(editor, element)
    [menu] = session.state()["menus"]
    names = ("x", "y", "width", "height")

    def box() -> dict[str, int]:
        [state] = session.state()["menus"][0]["elements"]
        return {name: state[name] for name in names}

    was = dict(zip(names, shown, strict=True))
    assert box() == was
    less, more, stepped = steps()
    for start, side in (("x", "width"), ("y", "height")):
        field = place_fields()[start]
        assert field["value"] == f"element.{start}" and field["wraps"] == "false", start
        assert field["commit"] == place_commit(start), start
        value, held = was[start], menu[side]
        first, last = (end_of(end, menu, was) for end in field["range"].split(".."))
        assert (first, last) == (min(0, value), max(held, value)), start
        offered = {"value": value, "wraps": False, "enabled": True, "first": first, "last": last}
        assert worth(less, **offered) is (value > 0), start
        assert worth(more, **offered) is (value < held), start
        step = int(field["step"])
        given = []
        for by, button in ((step, more), (-step, less)):
            if worth(button, **offered):
                given.append(worth(stepped, value=value, by=by, first=first, last=last))
                assert given[-1] == value + by, (start, by)
        given += [number for number in (value + 1, -1) if value < number < 0]  # typed
        assert given and all(first <= number <= last for number in given)
        for number in given:
            session.apply("set_rect", {**where, **was, start: number})
            assert box() == {**was, start: number}, (start, number)
            session.undo()
            assert box() == was


#: What a number field does when the focus comes or goes (the handler of ``onFocusChanged``).
FOCUSING = "if (it.isFocused && !focused) held = range focused = it.isFocused"
#: What a step of a number field does once it has the number that it leads to.
STEPPED = "if (next != value) { text = next.toString() commit(next) }"
#: What a number field does with each text typed: it is shown, and committed when, without its
#: spaces, it is a whole number that the field admits.
TYPED = (
    "{ typed -> text = typed typed.trim().toIntOrNull()?.takeIf { it in admitted }?.let(commit) }"
)
BOX = ("x", "y", "width", "height")
#: A band across the middle of the menu, turned a quarter turn where it lies: it stands from 420
#: pixels above the menu to 420 pixels below it.
TURNED = ShapeElement(id="b", rect=Rect(0, 430, 1920, 220), rotation=90)


def place_commit(side: str) -> str:
    """What the field of ``side`` of the place or of the size commits (Properties.kt)."""
    return f'{{ place("{side}", it) }}'


def rect_key(side: str, element_id: str) -> str:
    """The key under which the field of ``side`` sends its numbers to the editor, read from the
    function of Properties.kt that sends them: a run, and a step of Undo, for each field of an
    element.
    """
    body = block(dict(sources())["Properties.kt"], "fun place(")
    lines = [" ".join(line.split()) for line in body.splitlines()]
    # the box that the element shows, with the number of the field in the place of its own
    assert "fun box(name: String, shown: Int) = if (name == field) number else shown" in lines
    sent = arguments(body, body.index("model.edit(") + len("model.edit"))
    key = "rect-$field-${element.id}"
    assert sent == [  # the element that is named, each number from its own field, one key a field
        '"set_rect"',
        '"menu_id" to menu.id',
        '"element_id" to element.id',
        *(f'"{name}" to box("{name}", element.{name})' for name in BOX),
        f'merge = "{key}"',
    ]
    return key.replace("${element.id}", element_id).replace("$field", side)


def held_range() -> tuple[tuple[str, str], str]:
    """What a number field admits, the two ends of ``admitted`` (Kotlin expressions of ``held``
    and ``range``, ``held.first`` written ``held_first``), and what it does when the focus comes
    or goes. The range that it has had is kept, whether it has the focus or not: ``held`` takes
    ``admitted`` at each composition, and nothing else widens or narrows it but the focus.
    """
    body = function(dict(sources())["Fields.kt"], "NumberField")
    assert "var held by remember(syncKey) { mutableStateOf(range) }" in body
    assert "if (admitted != held) held = admitted" in body
    chosen = re.search(r"val admitted = (.+?)\n", body)
    assert chosen is not None
    ends = re.sub(r"\bheld\.(first|last)\b", r"held_\1", chosen[1]).split("..")
    assert len(ends) == 2, chosen[1]
    return (ends[0], ends[1]), " ".join(block(body, "onFocusChanged").split())


class PlaceField:
    """A field of the place or of the size of the only element of an editor ``session``, as the
    screen of the phone works it. NumberField (Fields.kt) is read, not run: the ranges of the
    field and the arithmetic of its buttons are worked out by :func:`worth` from the Kotlin, the
    two things that it remembers (``held``, ``focused``) are kept as it keeps them, and each
    number that it commits goes to the real editor, under the key that Properties.kt gives it.
    A composition (:meth:`compose`) is what the screen does after each change that the editor
    has made.
    """

    def __init__(self, session: Any, where: Mapping[str, str], side: str) -> None:
        self.session, self.where, self.side = session, where, side
        self.field = place_fields()[side]
        assert self.field["commit"] == place_commit(side) and self.field["wraps"] == "false"
        self.step = int(self.field["step"])
        (self.low, self.high), focusing = held_range()
        assert focusing == FOCUSING
        body = function(dict(sources())["Fields.kt"], "NumberField")
        box = arguments(body, body.index("OutlinedTextField(") + len("OutlinedTextField"))
        assert " ".join(next(a for a in box if a.startswith("onValueChange")).split()) == (
            f"onValueChange = {TYPED}"
        )
        self.less, self.more, self.reached = steps()
        assert not any("range." in each for each in steps())  # the steps too go by what it admits
        self.held = self.ranged()  # remember(syncKey) { mutableStateOf(range) }
        self.admitted = self.compose()

    def box(self) -> dict[str, int]:
        [menu] = self.session.state()["menus"]
        [state] = menu["elements"]
        return {name: state[name] for name in BOX}

    def ranged(self) -> tuple[int, int]:
        """The range that the place or the size of the element gives the field now."""
        [menu] = self.session.state()["menus"]
        first, last = (end_of(end, menu, self.box()) for end in self.field["range"].split(".."))
        return first, last

    def compose(self) -> tuple[int, int]:
        """What the field admits, once it is shown, and keeps (``held = admitted``)."""
        first, last = self.ranged()
        ends = {"held_first": self.held[0], "held_last": self.held[1], "first": first, "last": last}
        self.admitted = (worth(self.low, **ends), worth(self.high, **ends))
        self.held = self.admitted
        return self.admitted

    def focus(self) -> None:
        """The field takes the focus: it has, from then on, the range that the item has."""
        self.held = self.ranged()
        self.compose()

    def offers(self, sign: int) -> bool:
        """Whether the button of that way (1 for +, -1 for −) is offered."""
        first, last = self.admitted
        shown = {"value": self.box()[self.side], "wraps": False, "enabled": True}
        return bool(worth(self.more if sign > 0 else self.less, first=first, last=last, **shown))

    def press(self, sign: int) -> None:
        """A touch of that button: the number that the step gives is committed."""
        assert self.offers(sign), (self.side, sign, self.admitted)
        first, last = self.admitted
        by = sign * self.step
        self.commit(worth(self.reached, value=self.box()[self.side], by=by, first=first, last=last))

    def typing(self, text: str) -> list[str]:
        """``text`` typed one key at a time: each text that is a whole number is committed when
        the field lets it through, and shown as an error when it does not. The texts that were.
        """
        refused: list[str] = []
        for end in range(1, len(text) + 1):
            if text[:end].lstrip("-").isdigit():
                first, last = self.admitted
                if first <= int(text[:end]) <= last:
                    self.commit(int(text[:end]))
                else:
                    refused.append(text[:end])
        return refused

    def commit(self, number: int) -> None:
        key = rect_key(self.side, self.where["element_id"])
        self.session.apply("set_rect", {**self.where, **self.box(), self.side: number}, merge=key)
        self.compose()


@pytest.mark.parametrize(
    ("element", "shown", "side", "text", "placed"),
    [
        (
            ShapeElement(id="b", rect=Rect(0, 430, 1920, 220), rotation=90),
            (850, -420, 220, 1920),
            "y",
            "-300",
            (850, -300, 220, 1920),
        ),
        (
            ShapeElement(id="b", shape=ShapeKind.ARROW, rect=Rect(100, 10, 301, 100), rotation=90),
            (200, -91, 100, 301),
            "y",
            "-50",
            (200, -50, 100, 301),
        ),
        (
            ShapeElement(
                id="b", shape=ShapeKind.ARROW, rect=Rect(1830, 400, 301, 100), rotation=90
            ),
            (1930, 299, 100, 301),
            "x",
            "1925",
            (1925, 299, 100, 301),
        ),
        (
            ShapeElement(id="b", rect=Rect(10, 850, 1920, 220), rotation=90),
            (860, 0, 220, 1920),
            "height",
            "1500",
            (860, 0, 220, 1500),
        ),
    ],
    ids=[
        "a band that stands from above the menu",
        "an arrow that stands from above the menu",
        "an arrow that stands beyond the right edge of the menu",
        "a band that stands taller than the menu",
    ],
)
def test_a_number_typed_one_digit_at_a_time_is_let_through_by_the_range_that_the_field_had(
    editor: ModuleType,
    element: ShapeElement,
    shown: tuple[int, int, int, int],
    side: str,
    text: str,
    placed: tuple[int, int, int, int],
) -> None:
    """The range of a field of the place or of the size follows the element, and a number typed
    is committed at each digit: once −3 is typed on the way to −300 on the band that stands from
    420 pixels above the menu, the range of its Y starts at −3, and −30 was shown as an error and
    never committed; the band stayed at −3. The field also admits the range that it had when it
    took the focus, as the field of the computer keeps its range until its entry is finished:
    each digit is let through, and the number typed gives the box that it gives on the computer.
    Once the focus goes, the field still admits the range that it had, while its item stays
    selected.
    """
    session, where = alone(editor, element)
    field = PlaceField(session, where, side)
    assert tuple(field.box().values()) == shown
    began = field.ranged()
    field.focus()
    assert field.typing(text) == []  # not one digit is shown as an error, or left aside
    assert tuple(field.box().values()) == placed
    field.compose()  # the focus goes
    now = field.ranged()
    assert field.admitted == (min(began[0], now[0]), max(began[1], now[1]))


@pytest.mark.parametrize(
    ("element", "side", "presses"),
    [
        (
            ShapeElement(id="b", rect=Rect(0, 430, 1920, 220), rotation=90),
            "y",
            [(1, -410, (True, True)), (-1, -420, (False, True))],
        ),
        (
            ShapeElement(id="b", rect=Rect(10, 850, 1920, 220), rotation=90),
            "height",
            [(-1, 1910, (True, True)), (-1, 1900, (True, True)), (1, 1910, (True, True))],
        ),
        (
            ShapeElement(id="b", shape=ShapeKind.ARROW, rect=Rect(100, 10, 301, 100), rotation=90),
            "y",
            [(1, -81, (True, True)), (1, -71, (True, True)), (-1, -81, (True, True))],
        ),
        (
            ShapeElement(
                id="b", shape=ShapeKind.ARROW, rect=Rect(1830, 400, 301, 100), rotation=90
            ),
            "x",
            [(-1, 1920, (True, True)), (1, 1930, (True, False))],
        ),
    ],
    ids=[
        "a band that stands from above the menu, there and back",
        "a band that stands taller than the menu, shorter and longer",
        "an arrow that stands from above the menu, nearer and back",
        "an arrow that stands beyond the right edge of the menu, there and back",
    ],
)
def test_the_two_buttons_of_a_field_stay_offered_after_a_step(
    editor: ModuleType,
    element: ShapeElement,
    side: str,
    presses: list[tuple[int, int, tuple[bool, bool]]],
) -> None:
    """A step of − or + takes no focus (the buttons take none), and the range of the field
    follows the value: one step of + on the band that stands from 420 pixels above the menu left
    its Y at −410, whose range starts there, and − was taken away. The field of the computer
    keeps its range while it is used, and so does this one, until its item is read again: the
    two buttons stay offered, the one that goes back included. The steps of one field are one
    run, and one step of Undo.
    """
    session, where = alone(editor, element)
    field = PlaceField(session, where, side)
    start = field.box()
    for sign, number, offered in presses:
        field.press(sign)
        assert field.box()[side] == number, (sign, number)
        assert (field.offers(-1), field.offers(1)) == offered, (sign, number, field.admitted)
    session.undo()
    assert field.box() == start and not session.state()["can_undo"]


def test_a_range_that_widens_while_the_item_stays_selected_is_kept_wide(
    editor: ModuleType,
) -> None:
    """The range of a field widens when its item changes without it: a band across the menu,
    turned to a quarter turn from the field of its rotation, stands from 420 pixels above the
    menu, and the range of its Y goes from the menu to there. A step of + takes the band 10
    pixels down, and − is still offered, as the buttons of any field of an item that stands so.
    """
    session, where = alone(editor, ShapeElement(id="b", rect=Rect(0, 430, 1920, 220)))
    field = PlaceField(session, where, "y")
    assert field.admitted == (0, 1080)
    session.apply("set_element", {**where, "field": "rotation", "value": 90})
    assert field.compose() == (-420, 1080) and field.box()["y"] == -420
    field.press(1)
    assert field.box()["y"] == -410
    assert field.admitted == (-420, 1080) and field.offers(-1) and field.offers(1)


def test_a_button_may_give_nothing_once_the_item_was_moved_by_something_else_than_the_field(
    editor: ModuleType,
) -> None:
    """The range that a field keeps is what the field has seen: it does not follow a change that
    it did not make. An arrow that stands from 91 pixels above the menu is dragged to the top of
    the menu on the canvas; its Y still offers −, and the editor, which judges a number by the
    arrow as it is, keeps it at the top. The field shows 0 again, and nothing else: the
    range comes back with the next selection of the item, an undo or the focus.
    """
    arrow = ShapeElement(id="a", shape=ShapeKind.ARROW, rect=Rect(100, 10, 301, 100), rotation=90)
    session, where = alone(editor, arrow)
    field = PlaceField(session, where, "y")
    assert field.admitted == (-91, 1080)
    session.apply("set_rect", {**where, "x": 200, "y": 0, "width": 100, "height": 301})
    field.compose()
    assert field.box()["y"] == 0 and field.ranged() == (0, 1080)
    assert field.admitted == (-91, 1080) and field.offers(-1)
    field.press(-1)
    assert field.box()["y"] == 0  # the number sent, −10, is no nearer the top than the arrow is
    field.focus()
    assert field.admitted == (0, 1080) and not field.offers(-1)


def test_a_step_back_may_give_nothing_once_another_change_came_between(
    editor: ModuleType,
) -> None:
    """The run of the steps of a field ends with the next change of anything (a switch, a color):
    the editor then judges a number by the item as it is, and the length that the band had
    before the first step is no longer one that it may be given back. Height still offers + for the
    band that the step of − made 1910 high: it gives nothing.
    """
    session, where = alone(editor, ShapeElement(id="b", rect=Rect(10, 850, 1920, 220), rotation=90))
    field = PlaceField(session, where, "height")
    field.press(-1)
    assert field.box()["height"] == 1910 and field.offers(1)
    session.apply("set_element", {**where, "field": "visible", "value": False})
    session.apply("set_element", {**where, "field": "visible", "value": True})
    assert field.compose() == (1, 1920) and field.offers(1)
    field.press(1)
    assert field.box()["height"] == 1910  # given 1920: no longer than it is, as it is no run now
    field.focus()
    assert field.admitted == (1, 1910) and not field.offers(1)


def test_a_field_that_takes_the_focus_admits_the_range_that_the_item_has_then(
    editor: ModuleType,
) -> None:
    """After one step of + on the band that stands from 420 pixels above the menu, Y has the
    range that it had when its item was selected. Once it takes the focus, it has the range that
    the item has: −410 and nearer. The digits typed are judged by it, as at the first number of
    a field: −4 and −42 are let through, and −420 is not.
    """
    session, where = alone(editor, TURNED)
    field = PlaceField(session, where, "y")
    field.press(1)
    assert field.admitted == (-420, 1080) and field.ranged() == (-410, 1080)
    field.focus()
    assert field.admitted == (-410, 1080) and not field.offers(-1)
    assert field.typing("-420") == ["-420"]
    assert field.box()["y"] == -42


def test_the_range_of_a_field_is_the_one_of_the_item_again_when_the_item_is_read_again(
    editor: ModuleType,
) -> None:
    """What the field keeps (``held``) is remembered for the item that it shows and for what the
    fields show of the project (``remember(syncKey)``): an undo, a redo, a change that was
    refused or another item gives it the range that the item has. After a step of + and an undo,
    Y is at −420 with the range that starts there: − is taken away, as at the first time.
    """
    sync = block(dict(sources())["Properties.kt"], "fun ElementProperties(")
    assert "val sync = editor.generation to element.id" in " ".join(sync.split())
    session, where = alone(editor, TURNED)
    stepped = PlaceField(session, where, "y")
    stepped.press(1)
    assert stepped.offers(-1)
    session.undo()
    again = PlaceField(session, where, "y")  # a new key: the field is made again
    assert again.box()["y"] == -420 and again.admitted == (-420, 1080)
    assert not again.offers(-1) and again.offers(1)


def test_each_field_of_the_place_sends_its_numbers_under_a_key_of_its_own(
    editor: ModuleType,
) -> None:
    """A run of changes is judged from the element as it was when the run began, and the keys of
    the four fields of one element differ, so that a number is never judged from where the
    element stood when another field was touched: the band that stands from 420 pixels above
    the menu, made 300 high and then given 900 for its start, ends at 780, its bottom at the
    bottom of the menu, and not at 900. Under one key for both fields, the start would be
    judged from where the band stood before its height was changed.
    """
    assert {rect_key(side, "b") for side in BOX} == {f"rect-{side}-b" for side in BOX}
    assert rect_key("y", "b") != rect_key("y", "c")  # and of one element only
    session, where = alone(editor, TURNED)
    for side, text in (("height", "300"), ("y", "900")):
        field = PlaceField(session, where, side)
        field.focus()
        assert field.typing(text) == []
    assert tuple(PlaceField(session, where, "y").box().values()) == (850, 780, 220, 300)
    session.undo()
    assert PlaceField(session, where, "y").box()["y"] == -420  # the start is one step of Undo
    session.undo()
    assert PlaceField(session, where, "y").box()["height"] == 1920
    assert not session.state()["can_undo"]


def test_each_button_of_the_place_and_of_the_size_steps_ten_pixels_and_goes_back(
    editor: ModuleType,
) -> None:
    """The − and the + of X, Y, Width and Height step by 10 pixels, the width as the three others:
    the four calls that make the fields give that step, and a box that stands inside the menu is
    taken 10 pixels one way and back by the two buttons.
    """
    assert {given[6] for given in place_calls().values()} == {"10"}
    for side in BOX:
        session, where = alone(editor, ShapeElement(id="b", rect=Rect(100, 100, 300, 200)))
        field = PlaceField(session, where, side)
        was = field.box()[side]
        field.press(1)
        assert field.box()[side] == was + 10, side
        field.press(-1)
        assert field.box()[side] == was, side


@pytest.mark.parametrize("locked", [False, True], ids=["free", "locked"])
def test_the_four_fields_of_the_place_and_of_the_size_are_disabled_for_a_locked_element(
    editor: ModuleType, locked: bool
) -> None:
    """A locked element is neither moved nor resized: the text and the two buttons of X, Y, Width
    and Height are disabled for it, whatever the range of the field offers, and enabled for an
    element that is not locked. The editor, which too leaves a locked element where it is, takes
    the number of a free one.
    """
    box = Rect(100, 100, 300, 200)
    session, where = alone(editor, ShapeElement(id="b", rect=box, locked=locked))
    [menu] = session.state()["menus"]
    [shown] = menu["elements"]
    assert shown["locked"] is locked
    was = {side: shown[side] for side in BOX}
    body = function(dict(sources())["Fields.kt"], "NumberField")
    typed = arguments(body, body.index("OutlinedTextField(") + len("OutlinedTextField"))
    assert "enabled = enabled" in typed  # the text of a field is disabled with the field
    button = " ".join(function(dict(sources())["Fields.kt"], "SymbolButton").split())
    assert "TextButton( onClick = click, enabled = enabled," in button  # and each button
    less, more, _ = steps()
    for side in BOX:
        field = place_fields()[side]
        enabled = worth(
            re.sub(r"\belement\.(\w+)", r"element_\1", field["enabled"]),
            **{f"element_{name}": value for name, value in shown.items()},
        )
        assert enabled is not locked, side
        first, last = (end_of(end, menu, was) for end in field["range"].split(".."))
        assert first < was[side] < last, side
        offered = {"value": was[side], "wraps": False, "enabled": enabled}
        offered |= {"first": first, "last": last}
        assert worth(less, **offered) is not locked, side
        assert worth(more, **offered) is not locked, side
        session.apply("set_rect", {**where, **was, side: was[side] + 10})
        [after] = session.state()["menus"][0]["elements"]
        assert {name: after[name] for name in BOX} == (
            was if locked else {**was, side: was[side] + 10}
        ), side


def test_only_the_fields_of_the_place_and_of_the_size_have_a_range_that_follows_the_item() -> None:
    """Every other number field admits its own range alone, whatever it has had before: the
    range that it keeps (``held``) is its own, and ``admitted`` is that range.
    """
    (low, high), _ = held_range()
    following = set()
    for field in number_fields():
        ends = re.fullmatch(r"(-?\d+)\.\.(-?\d+)", written_out(field["range"]))
        if ends is None:
            following.add(set_by(field))
            continue
        first, last = int(ends[1]), int(ends[2])
        held = {"held_first": first, "held_last": last, "first": first, "last": last}
        assert (worth(low, **held), worth(high, **held)) == (first, last), field["range"]
    assert following == {place_commit(side) for side in BOX}


def longest(menu: int, start: int, length: int) -> Any:
    """What ``longest`` of MenuCanvas.kt makes of a menu ``menu`` long and of a box that starts at
    ``start`` and is ``length`` long along it: the Kotlin, worked out by :func:`worth` (the
    ``max`` of kotlin.math is the ``maxOf`` of two numbers).
    """
    text = dict(sources())["MenuCanvas.kt"]
    found = re.search(r"fun longest\(menu: Int, start: Int, length: Int\): Int = (.+)", text)
    assert found is not None
    return worth(re.sub(r"\bmax\(", "maxOf(", found[1]), menu=menu, start=start, length=length)


@pytest.mark.parametrize(
    ("element", "resolution", "shown", "most"),
    [
        (
            ShapeElement(id="b", rect=Rect(100, 100, 300, 200)),
            MenuResolution.HD_1080,
            (100, 100, 300, 200),
            (1820, 980),
        ),
        (
            ShapeElement(id="b", rect=Rect(137, 0, 18, 1920), rotation=90),
            MenuResolution.HD_1080,
            (-814, 951, 1920, 18),
            (1920, 129),
        ),
        (
            ShapeElement(id="b", rect=Rect(-441, 184, 385, 1274), rotation=270),
            MenuResolution.HD_720,
            (-886, 628, 1274, 385),
            (1280, 92),
        ),
        (
            ShapeElement(id="b", rect=Rect(0, 430, 1920, 220), rotation=90),
            MenuResolution.HD_1080,
            (850, -420, 220, 1920),
            (1070, 1500),
        ),
        (
            ShapeElement(id="b", rect=Rect(10, 850, 1920, 220), rotation=90),
            MenuResolution.HD_1080,
            (860, 0, 220, 1920),
            (1060, 1080),
        ),
        (
            ShapeElement(id="b", shape=ShapeKind.ARROW, rect=Rect(100, 10, 301, 100), rotation=90),
            MenuResolution.HD_1080,
            (200, -91, 100, 301),
            (1720, 1080),
        ),
        (
            ShapeElement(
                id="b", shape=ShapeKind.ARROW, rect=Rect(1830, 400, 301, 100), rotation=90
            ),
            MenuResolution.HD_1080,
            (1930, 299, 100, 301),
            (1, 781),
        ),
    ],
    ids=[
        "inside the menu",
        "a band that starts before the menu and is as wide as it",
        "a band that starts before a menu of 720 and is wider than it",
        "a band that stands from above the menu",
        "a band that stands taller than the menu",
        "an arrow that stands from above the menu",
        "an arrow that stands beyond the right edge of the menu",
    ],
)
def test_a_side_that_the_canvas_gives_a_box_resized_is_a_side_that_the_editor_gives(
    editor: ModuleType,
    element: ShapeElement,
    resolution: MenuResolution,
    shown: tuple[int, int, int, int],
    most: tuple[int, int],
) -> None:
    """The handle of a box resized sends the box with one side made as long as the finger asks,
    and no longer than ``longest`` lets it be (MenuCanvas.kt): to the far edge of the menu, and
    no longer than the menu, or than the side already is when that is longer. The editor gives a
    side that is changed the menu, or the length that it already has when that is longer. A box
    that starts before the menu has more room to the far edge than the menu is long: the canvas
    let the handle show a box wider than the menu, and the editor cut it when the finger was
    lifted. Every side that ``longest`` lets through is given as it is sent, and so is each end
    of a drag of the whole box: the start of the menu, and the place where the box still fits.
    """
    text = dict(sources())["MenuCanvas.kt"]
    moved = " ".join(function(text, "movedRect").split())
    assert (
        "val width = snapped(element.width + delta.x)"
        ".coerceIn(1, longest(menu.width, element.x, element.width))"
    ) in moved
    assert (
        "val height = snapped(element.height + delta.y)"
        ".coerceIn(1, longest(menu.height, element.y, element.height))"
    ) in moved
    assert (  # a drag of the whole box: from the start of the menu to where its box still fits
        "val x = snapped(element.x + delta.x).coerceIn(0, max(0, menu.width - element.width))"
    ) in moved
    assert (
        "val y = snapped(element.y + delta.y).coerceIn(0, max(0, menu.height - element.height))"
    ) in moved
    project = Project.new("Resized")
    project.menus[0].resolution = resolution
    project.menus[0].elements = [copy.deepcopy(element)]
    session = editor.Editor(project)
    [menu] = session.state()["menus"]
    [state] = menu["elements"]
    box = {name: state[name] for name in BOX}
    assert tuple(box.values()) == shown
    where = {"menu_id": menu["id"], "element_id": "b"}
    sides = (("width", "x", menu["width"]), ("height", "y", menu["height"]))
    for (side, start, size), longest_side in zip(sides, most, strict=True):
        assert longest(size, box[start], box[side]) == longest_side, side
        for length in sorted({1, box[side], longest_side // 2 or 1, longest_side}):
            if length > longest_side:
                continue  # the canvas does not send it
            session.apply("set_rect", {**where, **box, side: length})
            [after] = session.state()["menus"][0]["elements"]
            assert {name: after[name] for name in BOX} == {**box, side: length}, (side, length)
            session.undo()
        for place in (0, max(0, size - box[side])):  # a drag of the whole box: its two ends
            session.apply("set_rect", {**where, **box, start: place})
            [after] = session.state()["menus"][0]["elements"]
            assert {name: after[name] for name in BOX} == {**box, start: place}, (start, place)
            session.undo()


#: Each row of an effect in the properties, by the field that it sets: the name of its label, the
#: value that it shows and, for a number, what starts the key under which its steps are undone
#: as one (a switch and a color have none: each change of theirs is a step).
EFFECT_ROWS = {
    "outline_color": ("property_outline", "outlineColor", None),
    "outline_width": ("property_outline_width", "outlineWidth", "outline-"),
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
        ("ShadowFields", "shadow", {"shadow_color", "shadow_dx", "shadow_dy", "shadow_blur"}),
        ("ShapeGradientFields", "gradient", {"gradient_color", "gradient_angle"}),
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
    usage = json.loads(bridge.editor_usage())
    [recovery] = json.loads(bridge.editor_recoverable())
    written = json.loads(bridge.editor_write_copy(str(folder / "work")))
    played = json.loads(bridge.editor_simulate("start", menu))
    # a failure answers with the keys of a success: the picture lost keeps the template away
    saved = json.loads(bridge.editor_save_template("Contract", "", False))
    imported = json.loads(bridge.editor_import_template(str(video)))
    return {
        "simulation": played,
        "response": {**response, **written, **saved, **imported},
        "state": response["state"],
        "picture": next(iter(pictures.values())),
        "check": check,
        "usage": usage,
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
        "usage": set(answers["usage"]),
        "response": set(answers["response"]),
        "picture": set(answers["picture"]) | {"error"},
        "played": set(answers["simulation"]),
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


def test_each_key_of_the_style_of_a_button_and_of_its_states_is_read(
    bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The picture of a button, as the application reads it, is made of every key that the core
    says of the style and of each state: the one that the states share, how it is fitted, whether
    its file is missing, and the picture of each state alone.
    """
    monkeypatch.setattr(media_import, "probe_media", probe)
    answers = rich_answers(bridge, tmp_path)
    elements = [element for menu in answers["state"]["menus"] for element in menu["elements"]]
    buttons = [element for element in elements if element["kind"] == "button"]
    state = dict(sources())["EditorState.kt"]
    parsed = function(state, "parseElement")
    read = {
        receiver: set(re.findall(rf'\b{receiver}\.\w+\("(\w+)"', parsed))
        for receiver in ("style", "look")
    }
    looks = ("normal", "selected", "activated")
    written_style = merged([button["style"] for button in buttons]) - set(looks)
    written_look = merged([button["style"][each] for button in buttons for each in looks])
    assert read["style"] - set(looks) == written_style
    assert read["look"] == written_look
    assert {"image_path", "image_fit", "image_missing"} <= written_style
    assert {"image_path", "image_missing"} <= written_look


def test_each_value_of_the_look_of_a_button_is_read_from_the_key_of_its_name() -> None:
    """Two paths, or two switches, given for each other compile: the picture of a state would
    show as the one of the three states, or a missing file as one that is there.
    """
    state = dict(sources())["EditorState.kt"]
    parsed = function(state, "parseElement")
    [look] = made(state, parsed, "LookState")
    assert list(look) == declared(state, "LookState")
    for name, read in look.items():
        key = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).lower()
        assert re.fullmatch(rf'look\.\w+\("{key}"\)', read), f"{name}: {read}"
    for name, getter in (
        ("imagePath", "stringOrNull"),
        ("imageFit", "getString"),
        ("imageMissing", "getBoolean"),
    ):
        key = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).lower()
        assert f'{name} = style.{getter}("{key}")' in parsed, name
    # the outline and the shadow of the label, whose keys are those of a text after "text_"
    assert 'outlineColor = style.getString("text_outline_color")' in parsed
    assert 'outlineWidth = style.getInt("text_outline_width")' in parsed
    [shadow] = made(state, parsed, "ShadowState")
    assert shadow == {
        "shown": 'style.getBoolean("text_shadow")',
        "color": 'style.getString("text_shadow_color")',
        "dx": 'style.getInt("text_shadow_dx")',
        "dy": 'style.getInt("text_shadow_dy")',
        "blur": 'style.getInt("text_shadow_blur")',
    }


def test_the_picture_of_a_button_is_chosen_among_the_files_of_the_phone(
    editor: ModuleType,
) -> None:
    """The picture of the three states, or of one state, is picked as an image of the phone and
    set as the field of the same name of the button: a field that the editor takes, which the
    rows of the properties set when it is taken off.
    """
    text = dict(sources())
    editor_kt, screen = text["Editor.kt"], text["EditorScreen.kt"]
    assert (
        "data class ButtonImage(val menuId: String, val elementId: String, val state: String)"
        in (editor_kt)
    )
    choosing = block(screen, "val choose: (Purpose) -> Unit =")
    images = choosing.split('document.launch(arrayOf("image/*"))')[0]
    assert "purpose is Purpose.ButtonImage" in images
    assert 'arrayOf("audio/*")' not in images and 'arrayOf("*/*")' not in images
    picked = block(editor_kt, "fun picked(")
    branch_of_picture = picked[picked.index("is Purpose.ButtonImage") :]
    branch_of_picture = branch_of_picture[: branch_of_picture.index("is Purpose.BackgroundImage")]
    assert 'edit(\n                        "set_element"' in branch_of_picture
    fields = set(re.findall(r'"(style(?:\.\$\{purpose\.state\})?\.image_path)"', branch_of_picture))
    assert fields == {"style.image_path", "style.${purpose.state}.image_path"}
    taken = editor._ELEMENT_FIELDS[Button]
    assert "style.image_path" in taken
    assert {f"style.{state}.image_path" for state in ("normal", "selected", "activated")} <= taken
    properties = text["Properties.kt"]
    for field in ("style.image_path", "style.image_fit", "style.$state.image_path"):
        assert f'set("{field}"' in properties, field
    asked = {
        name: re.findall(r"Purpose\.ButtonImage\(([^)]*)\)", function(properties, name))
        for name in ("ButtonPictureFields", "ButtonStatePictureField")
    }
    assert asked == {
        "ButtonPictureFields": ['menu.id, element.id, ""'],  # the three states
        "ButtonStatePictureField": ["menu.id, element.id, state"],  # the state shown
    }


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
    # the hint says how a negative number is reached: typed with its minus sign (the field opens
    # the keyboard of texts, which has one: the hint does not say that the keyboard has none) or
    # with the buttons that move it by 100 ms
    hint = found["subtitle_track_offset_hint"][0]
    assert "100" in hint and "−" in hint
    assert not re.search(r"(?i)zifferntastatur|numeric|numéri|numérico|numerica|chiffres", hint)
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
# The pop-up menu of a title (issue #13, EXPERIMENTAL)
# --------------------------------------------------------------------------- #
def of_the_disc(text: str, name: str) -> str:
    """What the function ``name`` does only for a menu of the disc: the braces that follow its
    ``if (owner == null)``, ``owner`` being the title whose pop-up menu is shown.
    """
    body = function(text, name)
    assert re.search(r"val owner = (?:editor\.)?project\.popupOwner\(menu\.id\)", body), name
    return "\n".join(
        body[match.end() : closing(body, match.end() - 1)]
        for match in re.finditer(r"if \(owner == null\) \{", body)
    )


def test_the_title_makes_opens_makes_again_and_removes_its_pop_up_menu() -> None:
    """One section, on the phone and in the inspector of the tablet: what it asks of the core, and
    that the menu made is the one that the screen then shows.
    """
    text = dict(sources())
    section = function(text["TitlesTab.kt"], "PopupMenu")
    created = section.index("title_popup_create")
    assert section.index("if (popup == null) {") < created < section.index("return")
    for name in ("title_popup_edit", "title_popup_again", "title_popup_remove"):
        assert section.index(f"stringResource(R.string.{name})") > section.index("return"), name
    assert "stringResource(R.string.title_popup_hint)" in section[:created]
    assert section.count("onClick = create") == 2  # made, and made again
    assert "model.createPopup(title.id, editor.showMenu)" in section
    assert re.search(r"model\.selectMenu\(popup\.id\)\s+editor\.showMenu\(\)", section)
    assert 'model.edit("remove_popup", "title_id" to title.id)' in section

    assert "PopupMenu(editor, title)" in function(text["TitlesTab.kt"], "TitleDetails")
    assert "PopupMenu(editor, title, titled = false)" in function(
        text["InspectorTabs.kt"], "TitleTab"
    )
    made = block(text["Editor.kt"], "fun createPopup(")
    assert 'stringOrNull("menu_id")' in made and "selectMenu(menuId)" in made
    # the phone goes to its tab of the menus, on its own thread
    assert "viewModelScope.launch { shown() }" in made
    assert "showMenu = { tab = MENUS }" in text["EditorScreen.kt"]


def test_the_video_of_a_title_can_be_analyzed_again_on_the_phone_and_the_tablet() -> None:
    """One row, on the phone and in the inspector of the tablet: beside the choice of the video,
    which makes the tracks anew, **Analyze again** reads the same video and keeps the choices.
    """
    text = dict(sources())
    row = function(text["TitlesTab.kt"], "TitleVideoRow")
    assert re.search(
        r"onClick = \{ editor\.model\.analyzeAgain\(title\.id\) \}, enabled = title\.path != null",
        row,
    )
    assert "stringResource(R.string.title_analyze_again)" in row
    assert "TitleVideoRow(editor, title)" in function(text["TitlesTab.kt"], "TitleDetails")
    assert "TitleVideoRow(editor, title)" in function(text["InspectorTabs.kt"], "TitleTab")
    # a slow change, whose errors are reported as those of a video chosen
    assert re.search(
        r'fun analyzeAgain\(titleId: String\) =\s+edit\("reanalyze_title", "title_id" to titleId,'
        r" slow = true, then = ::reportAnalyses\)",
        text["Editor.kt"],
    )


def test_the_answer_of_a_pop_up_menu_made_is_the_menu_to_show(bridge: ModuleType) -> None:
    bridge.editor_new("movie", "")
    film = json.loads(bridge.editor_state())["state"]["titles"][0]["id"]
    done = json.loads(bridge.editor_edit("create_popup", json.dumps({"title_id": film}), ""))
    [title] = done["state"]["titles"]
    assert done["error"] is None and done["result"] == {"menu_id": title["popup"]["id"]}


def test_the_menu_shown_may_be_the_pop_up_menu_of_a_title() -> None:
    """Every screen looks for the menu shown among those of the titles too: looked for among the
    menus of the disc alone, a pop-up menu would leave the canvas at the first change made in it,
    and a tap on one of its problems would open "this project has no menu".
    """
    text = dict(sources())
    state = text["EditorState.kt"]
    assert "menus.firstOrNull { it.id == id } ?: popupOwner(id)?.popup" in state
    assert "titles.firstOrNull { it.popup != null && it.popup.id == id }" in state
    assert "project.menu(_menuId.value)" in block(text["Editor.kt"], "private fun show(")
    assert "editor.project.menu(menuId)" in function(text["MenuCanvas.kt"], "MenusTab")
    assert "project.menu(menuId)" in function(text["TabletEditor.kt"], "TabletEditor")
    for file, content in text.items():
        assert not re.search(r"\.menus\.\w+ \{ it\.id == _?menuId", content), file


def test_a_pop_up_menu_has_no_background_no_music_and_is_no_menu_of_the_disc() -> None:
    """What the core refuses for a pop-up menu is not offered for it, on the phone or on the
    tablet, and the phone offers to remove it in place of deleting it.
    """
    text = dict(sources())
    phone = of_the_disc(text["Properties.kt"], "MenuProperties")
    for field in ("MenuNameField(", "MenuBackgroundFields(", "MenuMusicField("):
        assert field in phone, field
        assert function(text["Properties.kt"], "MenuProperties").count(field) == 1, field
    entries = of_the_disc(text["MenuCanvas.kt"], "MenuWorkspace")
    for name in ("menu_duplicate", "menu_delete", "menu_set_main"):
        assert f"R.string.{name})" in entries, name
        assert function(text["MenuCanvas.kt"], "MenuWorkspace").count(f"R.string.{name})") == 1
    workspace = function(text["MenuCanvas.kt"], "MenuWorkspace")
    assert 'model.edit("remove_popup", "title_id" to owner.id)' in workspace

    tablet = of_the_disc(text["InspectorTabs.kt"], "MenuPropertiesTab")
    assert "MenuNameField(" in tablet and "MenuMusicField(" in tablet
    style = function(text["InspectorTabs.kt"], "StyleTab")
    shown = style.index("if (editor.project.popupOwner(menu.id) == null) {")
    assert "MenuBackgroundFields(" in style[shown : closing(style, style.index("{", shown))]
    commands = function(text["TabletEditor.kt"], "windowCommands")
    assert "val ofDisc = menuId != null && project.popupOwner(menuId) == null" in commands
    for name, condition in (
        ("menu_duplicate", "ofDisc"),
        ("menu_delete", "ofDisc && project.menus.size > 1"),
        ("menu_set_main", "ofDisc && menuId != project.topMenuId"),
    ):
        after = commands[commands.index(f"R.string.{name})") :]
        asked = re.search(r"enabled = (.*?)[,)]", after)
        assert asked is not None and asked[1] == condition, name


def test_nothing_leads_to_a_pop_up_menu() -> None:
    """The lists of where a button, the end of a title and the start of the disc lead name the
    menus of the disc. The phone chooses the menu to show in another one, which has them all.
    """
    text = dict(sources())
    assert "project.menus.map { Choice(it.id, it.name) }" in function(
        text["Properties.kt"], "ActionFields"
    )
    for file, name in (("TitlesTab.kt", "EndAction"), ("DiscTab.kt", "FirstPlay")):
        lists = function(text[file], name)
        assert "for (menu in project.menus) options +=" in lists, name
        assert "popup" not in lists, name
    pop_ups = "Choice(title.popup.id, stringResource(R.string.menu_popup_of, title.name))"
    assert f"menus += {pop_ups}" in function(text["MenuCanvas.kt"], "MenuWorkspace")


def test_a_pop_up_menu_is_shown_over_its_title() -> None:
    """The canvas has a frame of the title behind it, and a plain dark ground when there is none:
    not the background of the menu, which the disc does not use. A menu with a video behind it shows
    its background color around the video, as the disc does. The status of the tablet names the
    title, a pop-up menu having no number among the menus.
    """
    text = dict(sources())
    canvas = function(text["MenuCanvas.kt"], "MenuCanvas")
    assert (
        "if (film == null) menu.background else "
        'BackgroundState("video", NO_FILM, null, film.path, "contain")' in canvas
    )
    assert "atMs = frameAt" in canvas and "film.durationMs / 10" in canvas
    _, rest = drawing()
    assert (
        'if (background.kind == "color" || (film == null && background.kind == "video") || '
        "(film != null && backgroundImage == null) ) { drawRect(projectColor(background.color)) }"
    ) in " ".join(rest.split())
    assert "film = owner" in function(text["MenuCanvas.kt"], "MenuWorkspace")
    assert "film = editor.project.popupOwner(menu.id)" in function(
        text["TabletCanvas.kt"], "CanvasViewport"
    )
    status = function(text["TabletBars.kt"], "TabletStatusBar")
    assert "stringResource(R.string.menu_popup_of, owner.name)" in status
    # the frame of the instant asked, and not the one kept for the start of the same video
    assert '"$path|${File(path).lastModified()}|$atMs"' in text["Editor.kt"]
    assert "getFrameAtTime(atMs * 1_000)" in text["EditorFiles.kt"]  # in microseconds


def test_a_button_of_a_pop_up_menu_says_that_it_closes_the_menu(editor: ModuleType) -> None:
    """A button without an action, or whose action is "nothing", closes the menu; one line says that
    every button does. An action added concerns the title of the menu: a chapter of it.
    """
    text = dict(sources())["Properties.kt"]
    actions = function(text, "ButtonActions")
    assert (
        "if (owner != null && actions.isEmpty()) Text(stringResource(R.string.popup_close))"
        in actions
    )
    assert "if (owner != null) Text(stringResource(R.string.popup_buttons_hint)" in actions
    kinds = actions[actions.index("val kind = when {") :]
    assert re.match(r'val kind = when \{\s+owner != null -> "play_chapter"', kinds)
    assert "defaultAction(editor.project, kind, owner)" in kinds
    chosen = function(text, "defaultAction")
    assert '"jump_title", "play_chapter" -> ActionState(kind, titleId = (owner ?: ' in chosen
    fields = function(text, "ActionFields")
    assert "change(defaultAction(project, it, owner)" in fields
    assert 'if (it.key == "none") Choice(it.key, close) else it' in fields
    assert "none" in {each["key"] for each in editor.choices()["action_kinds"]}


def test_a_button_plays_titles_in_turn_from_a_list_in_order(editor: ModuleType) -> None:
    text = dict(sources())
    properties = text["Properties.kt"]
    chosen = function(properties, "defaultAction")
    assert '"play_titles" -> ActionState(kind, titleIds = project.titles.map { it.id })' in chosen
    fields = function(properties, "ActionFields")
    assert 'if (action.kind == "play_titles")' in fields
    assert "change(action.copy(titleIds = it)" in fields
    assert '"title_ids" to titleIds' in text["EditorState.kt"]
    assert 'titleIds = action.getJSONArray("title_ids").strings()' in text["EditorState.kt"]
    assert "play_titles" in {each["key"] for each in editor.choices()["action_kinds"]}


def test_a_sound_or_subtitles_are_chosen_by_language_as_on_the_desktop() -> None:
    text = dict(sources())
    fields = function(text["Properties.kt"], "TrackFields")
    assert 'if (action.kind == "set_audio") project.soundLanguages else project.textLanguages' in (
        fields
    )
    assert "if (owner == null || language != null) {" in fields
    assert "change(action.copy(language = it, streamNumber = null)" in fields
    assert 'change(defaultAction(project, action.kind, owner), "")' in fields
    state = text["EditorState.kt"]
    assert '"language" to language' in state
    assert 'language = action.stringOrNull("language")' in state
    assert 'soundLanguages = state.getJSONArray("sound_languages").strings()' in state
    assert 'textLanguages = state.getJSONArray("text_languages").strings()' in state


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


#: The words of the pop-up menu, the same in the desktop application, the application and the
#: guides: in English, French, German, Spanish and Italian.
POPUP_LABELS = {
    "title_popup": (
        "Pop-up menu",
        "Menu pop-up",
        "Pop-up-Menü",
        "Menú emergente",
        "Menu a comparsa",
    ),
    "title_popup_create": (
        "Create the pop-up menu",
        "Créer le menu pop-up",
        "Pop-up-Menü erstellen",
        "Crear el menú emergente",
        "Crea il menu a comparsa",
    ),
    "title_popup_edit": (
        "Edit the pop-up menu",
        "Modifier le menu pop-up",
        "Pop-up-Menü bearbeiten",
        "Editar el menú emergente",
        "Modifica il menu a comparsa",
    ),
    "title_popup_again": (
        "Make the pop-up menu again",
        "Refaire le menu pop-up",
        "Pop-up-Menü neu erstellen",
        "Volver a crear el menú emergente",
        "Rifai il menu a comparsa",
    ),
    "title_popup_remove": (
        "Remove the pop-up menu",
        "Retirer le menu pop-up",
        "Pop-up-Menü entfernen",
        "Quitar el menú emergente",
        "Rimuovi il menu a comparsa",
    ),
    "popup_close": (
        "Close the menu",
        "Fermer le menu",
        "Menü schließen",
        "Cerrar el menú",
        "Chiudi il menu",
    ),
}


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_pop_up_menu_has_the_same_words_everywhere(folder: str) -> None:
    """Those of the table, and those that the catalogs of the desktop application give to the same
    French texts (``tests/test_i18n.py`` says which ones they do not have yet).
    """
    position = ("values", *LANGUAGES).index(folder)
    found = texts(folder)
    for name, words in POPUP_LABELS.items():
        assert found[name] == [words[position]], name
    language = folder.partition("-")[2] or "en"
    if language != SOURCE_LANGUAGE:
        catalog = parse_po((LOCALE_DIR / f"{language}.po").read_text(encoding="utf-8"))
        translated = {
            message.msgid: message.translations[0]
            for message in catalog
            if message.msgctxt is None and not message.obsolete and message.translations[0]
        }
        for words in POPUP_LABELS.values():
            assert translated.get(words[1], words[position]) == words[position], words[1]


@pytest.mark.parametrize("folder", ["values", *LANGUAGES])
def test_the_texts_of_the_pop_up_menu_say_the_key_and_how_little_was_tried(
    folder: str,
) -> None:
    found = texts(folder)
    [hint] = found["title_popup_hint"]
    [again] = found["title_popup_again_hint"]
    [closing_line] = found["popup_buttons_hint"]
    key, said, tried, undo = {
        "values": ("Pop-up key", "Experimental", "tried on very few players", "“Undo”"),
        "values-fr": (
            "touche Pop-up",
            "Expérimental",
            "essayé sur très peu de platines",
            "« Annuler »",
        ),
        "values-de": (
            "Pop-up-Taste",
            "Experimentell",
            "bisher auf sehr wenigen Playern ausprobiert",
            "„Rückgängig“",
        ),
        "values-es": (
            "tecla Pop-up",
            "Experimental",
            "probado en muy pocos reproductores",
            "«Deshacer»",
        ),
        "values-it": (
            "tasto Pop-up",
            "Sperimentale",
            "provato su pochissimi lettori",
            "«Annulla»",
        ),
    }[folder]
    assert key in hint and said in hint and tried in hint
    assert undo in again and undo.strip("“”«»„ ") == found["editor_undo"][0]
    assert placeholders(hint + again + closing_line) == []
    assert placeholders(found["menu_popup_of"][0]) == ["%1$s"]
    if folder != "values-fr":  # no French left in a language that is not French
        for text in (hint, again, closing_line, found["menu_popup_of"][0]):
            assert not re.search(r"[çâêîôûëïÿœæ]| :", text)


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


def test_the_settings_of_a_subtitle_track_have_the_whole_width_under_its_row() -> None:
    """Beside the checkbox and the buttons of the track the settings had a column of 62 to 176 dp
    on a phone (and less in the inspector of a tablet): too little for a list or for a number with
    its two buttons. They stand under the row of the track (its checkbox, its name, its buttons),
    in a column of the whole width.
    """
    body = function(dict(sources())["TitlesTab.kt"], "Subtitles")
    track = body[body.index("title.subtitles.forEachIndexed") :]
    whole = track.index("Column(Modifier.fillMaxWidth()) {")
    row = track.index("Row(verticalAlignment = Alignment.CenterVertically) {", whole)
    settings = track.index("Column(Modifier.padding(start = 16.dp)) {", row)
    # the name takes the room that the buttons leave, the buttons follow it in the row
    assert 0 < track.index("Modifier.weight(1f),", row) < track.index('SymbolButton("↑"', row)
    # and each setting is under it, none beside the buttons
    for setting in (
        "LanguageField(",
        "subtitle_track_color",
        "subtitle_track_offset)",
        "keep_styles",
    ):
        assert track.index(setting, row) > settings, setting
    assert track.count("Modifier.weight(1f)") == 1  # nothing else is left to share the width


# --------------------------------------------------------------------------- #
# The chapter menu of a title (issue 16)
# --------------------------------------------------------------------------- #
CHAPTER_MENU_TEXTS = (
    "chapter_menu_generate",
    "chapter_menu_update",
    "chapter_menu_generate_hint",
    "chapter_menu_update_hint",
)


def test_the_titles_screen_reads_the_chapter_menu_that_the_core_says(
    bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(media_import, "probe_media", probe)
    state = dict(sources())["EditorState.kt"]
    assert declared(state, "TitleState").count("chapterMenuPages") == 1
    assert declared(state, "TitleState").count("chapterMenuReason") == 1
    parsed = function(state, "parseTitle")
    assert 'chapterMenuPages = title.getInt("chapter_menu_pages")' in parsed
    assert 'chapterMenuReason = title.getString("chapter_menu_reason")' in parsed

    def edit(operation: str, **values: Any) -> dict[str, Any]:
        return json.loads(bridge.editor_edit(operation, json.dumps(values), ""))

    bridge.editor_new("movie", "")
    video = tmp_path / "film.mkv"
    video.write_bytes(b"x")
    [slot] = json.loads(bridge.editor_state())["state"]["titles"]
    assert slot["chapter_menu_pages"] == 0 and isinstance(slot["chapter_menu_reason"], str)
    assert slot["chapter_menu_reason"] != ""  # a slot has no video: the reason says so
    done = edit("add_videos", paths=[str(video)])
    [title] = done["state"]["titles"]
    assert title["chapter_menu_pages"] == 0 and title["chapter_menu_reason"] == ""

    # the operations are asked as Kotlin asks them, and the answer is what the screen shows
    made = edit("generate_chapter_menu", title_id=title["id"])
    assert made["error"] is None and len(made["result"]["menu_ids"]) == 1
    [title] = made["state"]["titles"]
    assert title["chapter_menu_pages"] == 1 and title["chapter_menu_reason"] == ""
    again = edit("generate_chapter_menu", title_id=title["id"])
    assert again["error"] and again["state"]["titles"][0]["chapter_menu_pages"] == 1
    updated = edit("update_chapter_menu", title_id=title["id"])
    assert updated["error"] is None and updated["result"] is None


def test_the_button_of_the_chapter_menu_is_in_the_chapters_of_the_phone_and_the_tablet() -> None:
    text = dict(sources())
    chapters = function(text["TitlesTab.kt"], "Chapters")
    update = 'model.edit("update_chapter_menu", "title_id" to title.id)'
    generate = 'model.edit("generate_chapter_menu", "title_id" to title.id)'
    # the pages that exist are updated, and the others generated (each a call that is written out),
    # by a button that is off for as long as the core gives a reason
    updating = chapters.index("title.chapterMenuPages > 0")
    assert updating < chapters.index(update) < chapters.index("} else {", chapters.index(update))
    assert chapters.index("} else {", chapters.index(update)) < chapters.index(generate)
    for call in (update, generate):
        assert f"TextButton(onClick = {{ {call} }}, enabled = menuReady)" in chapters
    assert "val menuReady = title.chapterMenuReason.isEmpty()" in chapters
    # what is said under the button is the reason that the button is off, else what it does
    assert "Text(title.chapterMenuReason.ifEmpty { menuHint }" in chapters
    for name in CHAPTER_MENU_TEXTS:
        assert f"R.string.{name}" in chapters
    # the phone shows the chapters of a title in its Titles screen, the tablet in its inspector
    assert "Chapters(editor, title)" in text["TitlesTab.kt"]
    assert "Chapters(editor, title, titled = false)" in text["InspectorTabs.kt"]


@pytest.mark.parametrize(
    ("folder", "player"),
    [
        ("values", "player"),
        ("values-fr", "platine"),
        ("values-de", "Player"),
        ("values-es", "reproductor"),
        ("values-it", "lettore"),
    ],
)
def test_the_texts_of_the_chapter_menu_are_there_in_every_language(
    folder: str, player: str
) -> None:
    found = texts(folder)
    for name in CHAPTER_MENU_TEXTS:
        [text] = found[name]
        assert text and placeholders(text) == []
        if folder != "values-fr":  # no French left in a language that is not French
            assert not re.search(r"[çâêîôûëïÿœæ]| :", text), name
    # the text that offers the pages says that they were not tried on a player
    assert player in found["chapter_menu_generate_hint"][0]


# --------------------------------------------------------------------------- #
# Several elements selected, and the clipboard
# --------------------------------------------------------------------------- #
def squeezed(text: str) -> str:
    """The text with each run of blanks made one space, to read lines split for their length."""
    return " ".join(text.split())


def test_each_command_on_the_selection_is_sent_every_element_of_it() -> None:
    """Duplicate, delete, copy, cut, order, align, distribute and move act on all that is
    selected: the canvas sends the elements it was given, and the commands of the phone and of the
    tablet those that the model keeps.
    """
    sent = [
        (file, operation, values["element_ids"])
        for file, operation, values in edits()
        if "element_ids" in values
    ]
    verbs = ("duplicate", "delete", "copy", "cut", "reorder", "align", "distribute", "move")
    assert {operation for _, operation, _ in sent} == {f"{verb}_elements" for verb in verbs}
    canvas = [(operation, ids) for file, operation, ids in sent if file == "MenuCanvas.kt"]
    assert canvas == [("move_elements", "chosen.map { it.id }")]
    model = [(file, ids) for file, _, ids in sent if file != "MenuCanvas.kt"]
    assert model == [("Editor.kt", "_selection.value")] * len(verbs)


def test_a_touch_takes_the_group_with_it_and_a_list_one_element_alone() -> None:
    """A touch on the menu selects an element with its group, and the element alone once the whole
    group is selected; a long press adds it to the selection or takes it out. The lists of the
    elements, on the phone and on the tablet, choose the element of their row and nothing more.
    """
    text = dict(sources())
    model = text["Editor.kt"]
    select = squeezed(block(model, "fun select("))
    assert "if (id == null) return choose(emptyList())" in select
    assert "val whole = shownMenu()?.withGroup(id) ?: listOf(id)" in select
    assert (
        "choose(if (whole.size > 1 && _selection.value == whole) listOf(id) else whole)" in select
    )
    toggle = squeezed(block(model, "fun toggle("))
    assert (
        "val whole = if (alone) listOf(id) else shownMenu()?.withGroup(id) ?: listOf(id)" in toggle
    )
    assert "choose(if (id in selected) selected - whole.toSet()" in toggle
    assert "fun selectAlone(id: String?) = choose(listOfNotNull(id))" in model

    canvas = squeezed(function(text["MenuCanvas.kt"], "MenuCanvas"))
    assert "model.select(touched?.id)" in canvas
    assert canvas.count("model.toggle(touched.id)") == 2  # added, or taken out
    for file, name, chooses in (
        ("Properties.kt", "ElementList", "editor.model"),
        ("TabletSidebar.kt", "LayersSection", "model"),
    ):
        rows = squeezed(function(text[file], name))
        element = "element" if file == "Properties.kt" else "each"
        assert f"onClick = {{ {chooses}.selectAlone({element}.id) }}" in rows, file
        assert f"onLongClick = {{ {chooses}.toggle({element}.id, alone = true) }}" in rows, file


def test_the_clipboard_is_offered_once_there_is_something_to_paste() -> None:
    text = dict(sources())
    assert 'canPaste = state.getBoolean("can_paste")' in text["EditorState.kt"]
    workspace = squeezed(function(text["MenuCanvas.kt"], "MenuWorkspace"))
    assert "if (project.canPaste) { TextButton(onClick = { model.paste(menu.id) })" in workspace
    assert "enabled = menuId != null && editor.project.canPaste" in text["TabletBars.kt"]
    window = squeezed(function(text["TabletEditor.kt"], "windowCommands"))
    assert "enabled = menuId != null && project.canPaste" in window
    keyboard = squeezed(block(text["TabletEditor.kt"], "fun shortcut("))
    assert "if (menu != null && project.canPaste) model.paste(menu.id)" in keyboard


def test_a_command_of_the_selection_is_offered_when_it_has_what_it_needs() -> None:
    """Aligning needs an element that is not locked, distributing three elements, and resizing
    one element alone.
    """
    text = dict(sources())
    workspace = squeezed(function(text["MenuCanvas.kt"], "MenuWorkspace"))
    assert "val unlocked = chosen.any { !it.locked }" in workspace
    assert "MenuButton(stringResource(R.string.element_align), enabled = unlocked)" in workspace
    assert (
        "if (chosen.size >= 3) { "
        "MenuButton(stringResource(R.string.element_distribute), enabled = unlocked)"
    ) in workspace
    toolbar = squeezed(function(text["TabletBars.kt"], "TabletToolbar"))
    assert "val unlocked = free && chosen.any { !it.locked }" in toolbar
    assert "enabled = unlocked && chosen.size >= 3" in toolbar
    window = squeezed(function(text["TabletEditor.kt"], "windowCommands"))
    assert "val movable = some && chosen.any { !it.locked }" in window
    assert "enabled = movable && chosen.size >= 3" in window
    canvas = squeezed(function(text["MenuCanvas.kt"], "MenuCanvas"))
    assert "selected.singleOrNull()?.takeIf { !it.locked }?.let" in canvas  # the handle
    assert "val corner = chosen.singleOrNull()?.takeIf { !it.locked &&" in canvas  # its drag


def test_the_keyboard_of_the_tablet_has_the_shortcuts_of_the_selection() -> None:
    """They are those of the window only while no field has the keyboard: a field has its own."""
    text = dict(sources())["TabletEditor.kt"]
    keyboard = squeezed(block(text, "fun shortcut("))
    for key, action in (
        ("D", "model.duplicateSelection(menu.id)"),
        ("C", "model.copySelection(menu.id)"),
        ("X", "model.cutSelection(menu.id)"),
        ("V", "model.paste(menu.id)"),
        ("A", "model.selectAll()"),
    ):
        branch = re.search(
            rf"control && event\.key == Key\.{key} && rootFocused -> \{{.*?true \}}", keyboard
        )
        assert branch is not None and action in branch[0], key
    assert (
        "event.key == Key.Delete && rootFocused && menu != null && chosen.isNotEmpty()" in keyboard
    )
    assert (
        "!control && !event.isAltPressed && rootFocused && menu != null && chosen.isNotEmpty() "
        "&& event.key in ARROWS"
    ) in keyboard
    assert "val times = if (event.isShiftPressed) 10 else 1" in keyboard
    assert (
        'model.moveSelection(menu.id, step.x * times, step.y * times, merge = "nudge-$chosenIds")'
        in keyboard
    )
    for key, x, y in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
        assert f"Key.Direction{key} to IntOffset({x}, {y})" in text


def test_the_inspector_of_the_tablet_says_when_several_elements_are_selected() -> None:
    """The properties say how many; the style and the navigation are those of one element."""
    inspector = squeezed(function(dict(sources())["InspectorTabs.kt"], "TabletInspector"))
    assert "val element = chosen.singleOrNull()" in inspector
    order = [
        "tab == INSPECTOR_TITLE -> TitleTab(editor, title)",
        "several && menu != null && tab == INSPECTOR_PROPERTIES"
        " -> SelectionTab(editor, menu, chosen)",
        "several -> Hint(stringResource(R.string.inspector_several))",
        "tab == INSPECTOR_NAVIGATION -> NavigationTab(editor, menu, element)",
    ]
    places = [inspector.index(line) for line in order]
    assert places == sorted(places)
