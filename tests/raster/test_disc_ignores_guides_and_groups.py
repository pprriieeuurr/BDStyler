"""Guides and groups help to lay a menu out; they never reach the disc.

A project that has them compiles to the same plan and is drawn as the same pictures as the same
project without them, by the two ways of drawing the menus (``gui/menu_raster.py`` and
``raster/menus.py``). The test of the interface that the guides are only drawn on the screen is
``tests/gui/editor/test_guide_display.py`` (the guides are drawn by the scene, not by the pictures
of the menus); the guides made by the editor's own commands are tried at the end of this file.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import compile_project, plan_to_json
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.gui import guide_ops, menu_raster
from bdstyler.gui.document import ProjectDocument
from bdstyler.models import (
    ButtonState,
    Guide,
    GuideOrientation,
    Project,
    to_jsonable,
    validate_project,
)
from bdstyler.raster import menus

pytestmark = pytest.mark.usefixtures("sample_media")


def decorated(project: Project, *, guides: bool = True, groups: bool = True) -> Project:
    """A copy of ``project`` with guides on every menu (one outside the frame) and groups."""
    result = copy.deepcopy(project)
    for number, menu in enumerate(result.menus):
        if guides:
            menu.guides = [
                Guide(GuideOrientation.VERTICAL, 100),
                Guide(GuideOrientation.HORIZONTAL, 200),
                Guide(GuideOrientation.VERTICAL, 5000),
            ]
        if groups:
            # two groups whose members alternate (so they are not side by side), which are a
            # group of one each in a menu of two elements
            for position, element in enumerate(menu.elements):
                element.group_id = f"g{number}-{position % 2}"
    return result


@pytest.fixture
def plain(sample_project: Project) -> Project:
    """The sample project with one hidden element, so that a group holds a hidden member."""
    sample_project.menus[0].elements[1].visible = False
    return sample_project


def png_bytes(image: QImage) -> tuple[int, int, int, bytes]:
    return image.width(), image.height(), image.format().value, bytes(image.constBits())


def files_of(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def without_the_new_keys(data: Any) -> Any:
    """The JSON of a project as schema 3 wrote it: no ``guides``, no ``group_id``."""
    data = copy.deepcopy(data)
    for menu in data["menus"]:
        del menu["guides"]
        for element in menu["elements"]:
            del element["group_id"]
    return data


VARIANTS = [
    pytest.param({"guides": True, "groups": False}, id="guides"),
    pytest.param({"guides": False, "groups": True}, id="groups"),
    pytest.param({"guides": True, "groups": True}, id="both"),
]


@pytest.mark.parametrize("what", VARIANTS)
class TestTheDiscIsTheSame:
    def test_the_projects_do_differ(self, plain: Project, what: dict[str, bool]) -> None:
        """What the other tests compare is not the same project twice."""
        other = decorated(plain, **what)
        assert other != plain
        assert to_jsonable(other) != to_jsonable(plain)

    def test_only_the_new_keys_differ_in_the_file(
        self, plain: Project, what: dict[str, bool]
    ) -> None:
        other = decorated(plain, **what)
        assert without_the_new_keys(to_jsonable(other)) == without_the_new_keys(to_jsonable(plain))
        assert without_the_new_keys(project_to_dict(other)["project"]) == without_the_new_keys(
            project_to_dict(plain)["project"]
        )

    def test_the_plan_is_the_same(self, plain: Project, what: dict[str, bool]) -> None:
        other = decorated(plain, **what)
        assert compile_project(other) == compile_project(plain)
        assert plan_to_json(compile_project(other)) == plan_to_json(compile_project(plain))

    def test_what_is_checked_is_the_same(self, plain: Project, what: dict[str, bool]) -> None:
        assert validate_project(decorated(plain, **what)) == validate_project(plain)

    def test_the_pictures_of_the_editor_are_the_same(
        self, qapp: QApplication, plain: Project, what: dict[str, bool]
    ) -> None:
        other = decorated(plain, **what)
        for menu, same in zip(plain.menus, other.menus, strict=True):
            assert png_bytes(menu_raster.render_background(same)) == png_bytes(
                menu_raster.render_background(menu)
            )
            for width in (None, 480):
                assert png_bytes(menu_raster.render_menu_preview(same, width)) == png_bytes(
                    menu_raster.render_menu_preview(menu, width)
                )
            for button, twin in zip(menu.buttons(), same.buttons(), strict=True):
                for state in ButtonState:
                    assert png_bytes(menu_raster.render_button(twin, state)) == png_bytes(
                        menu_raster.render_button(button, state)
                    )

    def test_the_files_written_for_the_disc_are_the_same(
        self, qapp: QApplication, plain: Project, what: dict[str, bool], tmp_path: Path
    ) -> None:
        other = decorated(plain, **what)
        menu_raster.render_menu_assets(plain, compile_project(plain), tmp_path / "plain")
        menu_raster.render_menu_assets(other, compile_project(other), tmp_path / "other")
        written = files_of(tmp_path / "plain")
        plan = compile_project(plain)
        assert len(written) == sum(1 + 3 * len(menu.buttons) for menu in plan.menus)
        assert files_of(tmp_path / "other") == written

    @pytest.mark.usefixtures("real_ffmpeg")
    def test_the_files_written_without_qt_are_the_same(
        self, fonts: Path, plain: Project, what: dict[str, bool], tmp_path: Path
    ) -> None:
        other = decorated(plain, **what)
        menus.render_menu_assets(plain, compile_project(plain), tmp_path / "plain", fonts)
        menus.render_menu_assets(other, compile_project(other), tmp_path / "other", fonts)
        written = files_of(tmp_path / "plain")
        assert written and files_of(tmp_path / "other") == written


def test_a_group_of_a_whole_menu_and_guides_far_away_change_nothing(plain: Project) -> None:
    other = copy.deepcopy(plain)
    menu = other.menus[0]
    for element in menu.elements:
        element.group_id = "everything"
    menu.guides = [
        Guide(GuideOrientation.HORIZONTAL, -500),
        Guide(GuideOrientation.VERTICAL, 10**6),
    ]
    assert compile_project(other) == compile_project(plain)


def test_what_is_written_in_the_file_and_read_back_is_the_same_disc(plain: Project) -> None:
    reread = project_from_dict(project_to_dict(decorated(plain)))
    assert [menu.guides for menu in reread.menus] == [
        menu.guides for menu in decorated(plain).menus
    ]
    assert compile_project(reread) == compile_project(plain)


def test_guides_made_and_taken_off_by_the_editor_change_nothing_on_the_disc(
    qapp: QApplication, plain: Project, tmp_path: Path
) -> None:
    """The commands that the mouse of the editor ends in, one after another, the project after
    each of them and after each undo: always the plan and the pictures of the project without."""
    before = compile_project(plain)
    doc = ProjectDocument(copy.deepcopy(plain))
    menu_id = doc.project.menus[0].id
    horizontal, vertical = GuideOrientation.HORIZONTAL, GuideOrientation.VERTICAL

    def check() -> None:
        assert compile_project(doc.project) == before
        for menu, same in zip(plain.menus, doc.project.menus, strict=True):
            assert png_bytes(menu_raster.render_menu_preview(same)) == png_bytes(
                menu_raster.render_menu_preview(menu)
            )

    steps = (
        lambda: guide_ops.add_guide(doc, menu_id, horizontal, 200),
        lambda: guide_ops.add_guide(doc, menu_id, vertical, 100),
        lambda: guide_ops.add_guide(doc, menu_id, vertical, 5000),
        lambda: guide_ops.move_guide(doc, menu_id, 0, 300),
        lambda: guide_ops.remove_guide(doc, menu_id, 1),
    )
    for step in steps:
        assert step()
        check()
    assert doc.project.menus[0].guides != plain.menus[0].guides
    menu_raster.render_menu_assets(doc.project, compile_project(doc.project), tmp_path / "with")
    menu_raster.render_menu_assets(plain, before, tmp_path / "without")
    assert files_of(tmp_path / "with") == files_of(tmp_path / "without")
    assert guide_ops.clear_guides(doc, menu_id)
    check()
    while doc.undo_stack.canUndo():
        doc.undo_stack.undo()
        check()
    assert doc.project.menus[0].guides == plain.menus[0].guides == []
