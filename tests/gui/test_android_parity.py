"""The editor of the Android application (``bdstyler_android.editor``) changes a menu as the
desktop editor (``bdstyler.gui.operations``) does: the same new elements, the same result of the
same commands, apart from the identifiers drawn at random.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.models import ElementKind, Menu, MenuElement, Project, ShapeKind, to_jsonable

ANDROID_PYTHON = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    yield editor


def without_ids(menu: Menu) -> Any:
    """``menu`` as written, each identifier replaced by the rank of what it names."""
    ranks = {element.id: f"#{rank}" for rank, element in enumerate(menu.elements)}

    def ranked(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: ranked(each) for key, each in value.items()}
        if isinstance(value, list):
            return [ranked(each) for each in value]
        return ranks.get(value, value) if isinstance(value, str) else value

    return ranked(to_jsonable(menu.elements)), ranks.get(menu.default_button_id or "")


@pytest.mark.parametrize(
    ("kind", "shape"),
    [(kind, ShapeKind.RECTANGLE) for kind in ElementKind]
    + [(ElementKind.SHAPE, shape) for shape in ShapeKind],
)
@pytest.mark.parametrize("image_size", [None, (3000, 200), (40, 30)])
def test_a_new_element(
    editor: ModuleType,
    kind: ElementKind,
    shape: ShapeKind,
    image_size: tuple[int, int] | None,
) -> None:
    menu = Menu(name="Menu")
    desktop = ops.new_element(kind, menu, menu.bounds.center, shape=shape, image_size=image_size)
    android = editor.new_element(kind, menu, shape=shape, image_size=image_size)
    android.id = desktop.id
    assert android == desktop


def selected(elements: list[MenuElement]) -> list[str]:
    return [element.id for element in elements]


@pytest.mark.parametrize("target", ["btn-play", "btn-scenes", "btn-extras"])
@pytest.mark.parametrize(
    "command",
    [
        ("delete", {}),
        ("duplicate", {}),
        ("reorder", {"mode": "front"}),
        ("reorder", {"mode": "back"}),
        ("reorder", {"mode": "forward"}),
        ("reorder", {"mode": "backward"}),
        ("align", {"mode": "left"}),
        ("align", {"mode": "hcenter"}),
        ("align", {"mode": "bottom"}),
        ("navigation", {}),
    ],
)
def test_the_same_command_gives_the_same_menu(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    target: str,
    command: tuple[str, dict[str, Any]],
) -> None:
    name, options = command
    session = editor.Editor(copy.deepcopy(sample_project))
    menu_id = sample_project.menus[0].id
    where = {"menu_id": menu_id, "element_id": target}
    if name == "delete":
        ops.delete_elements(doc, menu_id, [target])
        session.apply("delete_element", where)
    elif name == "duplicate":
        ops.duplicate_elements(doc, menu_id, [target])
        session.apply("duplicate_element", where)
    elif name == "reorder":
        ops.reorder_elements(doc, menu_id, [target], options["mode"])
        session.apply("reorder_element", {**where, **options})
    elif name == "align":
        ops.align_elements(doc, menu_id, [target], options["mode"])
        session.apply("align_element", {**where, **options})
    else:
        ops.apply_auto_navigation(doc, menu_id)
        session.apply("auto_navigation", {"menu_id": menu_id})
    expected = doc.require_menu(menu_id)
    got = session.project.get_menu(menu_id)
    assert got is not None
    assert without_ids(got) == without_ids(expected)
