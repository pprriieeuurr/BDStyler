"""Schema 14 of the project file: the length and the fades of a menu that moves (issue 45), the
length of its video background (issue 2) and a button label apart from its picture (issue 47).

A release that reads no further than schema 13 would open such a project, ignore these and save it
again without them. Hence the new schema, so that it refuses the file instead.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bdstyler.core import project_io
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.models import Button, MenuMusic, Project, Rect
from bdstyler.models.button import label_after_resize
from bdstyler.models.enums import BackgroundKind
from bdstyler.models.validation import validate_project


@pytest.fixture
def moving(sample_project: Project, tmp_path: Path) -> Project:
    """The sample project with every new field of schema 14 in use."""
    menu = sample_project.menus[0]
    menu.music = MenuMusic(
        path=tmp_path / "air.flac", duration_ms=60_000, fade_in_ms=2_000, fade_out_ms=3_500
    )
    menu.clip_duration_ms = 30_000
    menu.background.kind = BackgroundKind.VIDEO
    menu.background.video_path = tmp_path / "sea.mp4"
    menu.background.video_duration_ms = 12_345
    button = menu.get_button("btn-extras")
    assert isinstance(button, Button)
    button.thumbnail_title_id = sample_project.titles[0].id
    button.label_rect = Rect(0, button.rect.height + 4, button.rect.width, 60)
    return sample_project


def new_fields(project: Project) -> tuple:
    menu = project.menus[0]
    button = menu.get_button("btn-extras")
    assert button is not None and menu.music is not None
    return (
        menu.clip_duration_ms,
        menu.music.fade_in_ms,
        menu.music.fade_out_ms,
        menu.background.video_duration_ms,
        button.label_rect,
    )


def test_the_new_fields_are_saved_and_read_back(moving: Project, tmp_path: Path) -> None:
    path = tmp_path / "bouge.bdstyler"
    save_project(moving, path)
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == Project.SCHEMA_VERSION
    loaded = load_project(path)
    assert new_fields(loaded) == new_fields(moving)
    assert new_fields(loaded)[:4] == (30_000, 2_000, 3_500, 12_345)


def test_a_file_of_schema_13_has_none_of_them(sample_project: Project) -> None:
    data = project_to_dict(sample_project)
    data["schema_version"] = 13
    for menu in data["project"]["menus"]:
        menu.pop("clip_duration_ms", None)
        menu["background"].pop("video_duration_ms", None)
        for element in menu["elements"]:
            element.pop("label_rect", None)
    loaded = project_from_dict(data)
    assert loaded == sample_project


@pytest.mark.parametrize("known", [12, 13])
def test_the_versions_before_refuse_the_file(
    moving: Project, monkeypatch: pytest.MonkeyPatch, known: int
) -> None:
    data = project_to_dict(moving)
    monkeypatch.setattr(Project, "SCHEMA_VERSION", known)
    with pytest.raises(ProjectFormatError, match="plus récente") as refused:
        project_from_dict(data)
    assert f"jusqu'au schéma {known}" in str(refused.value)


def test_the_text_of_the_module_says_what_schema_14_holds() -> None:
    text = " ".join((project_io.__doc__ or "").split())
    assert "Schema 14 adds the length of the clip of a menu that moves" in text
    for field in ("clip_duration_ms", "fade_in_ms", "video_duration_ms", "label_rect"):
        assert field in text
    assert f'"schema_version": {Project.SCHEMA_VERSION}' in text


class TestMotionChecks:
    @pytest.mark.parametrize("length", [999, 3_600_001, -1])
    def test_a_length_out_of_its_limits_is_an_error(self, moving: Project, length: int) -> None:
        moving.menus[0].clip_duration_ms = length
        assert "menu.duration_invalid" in [issue.code for issue in validate_project(moving)]

    @pytest.mark.parametrize(("fade_in", "fade_out"), [(-1, 0), (0, 60_001)])
    def test_a_fade_out_of_its_limits_is_an_error(
        self, moving: Project, fade_in: int, fade_out: int
    ) -> None:
        music = moving.menus[0].music
        assert music is not None
        music.fade_in_ms, music.fade_out_ms = fade_in, fade_out
        assert "menu.fade_invalid" in [issue.code for issue in validate_project(moving)]

    def test_the_limits_themselves_are_accepted(self, moving: Project) -> None:
        menu = moving.menus[0]
        assert menu.music is not None
        menu.music.fade_in_ms, menu.music.fade_out_ms = 0, 60_000
        for length in (1_000, 3_600_000):
            menu.clip_duration_ms = length
            codes = [issue.code for issue in validate_project(moving)]
            assert "menu.duration_invalid" not in codes and "menu.fade_invalid" not in codes


class TestLabelBoxes:
    def button(self, label: Rect | None = None, thumbnail: str | None = "t") -> Button:
        return Button(rect=Rect(100, 200, 320, 180), label_rect=label, thumbnail_title_id=thumbnail)

    def test_a_button_without_a_video_has_no_label_apart(self) -> None:
        button = self.button(Rect(0, 190, 320, 60), thumbnail=None)
        assert button.active_label() is None
        assert button.footprint() == button.rect

    def test_the_footprint_holds_the_picture_and_the_label(self) -> None:
        button = self.button(Rect(-50, 190, 400, 60))
        assert button.active_label() == Rect(50, 390, 400, 60)
        assert button.footprint() == Rect(50, 200, 400, 250)
        # For another box of the picture, the label follows its corner.
        assert button.footprint(Rect(0, 0, 320, 180)) == Rect(-50, 0, 400, 250)

    def test_a_label_below_follows_the_height_and_keeps_the_full_width(self) -> None:
        old, new = Rect(0, 0, 320, 180), Rect(0, 0, 480, 270)
        assert label_after_resize(old, new, Rect(0, 190, 320, 60)) == Rect(0, 280, 480, 60)

    def test_a_label_beside_follows_the_width_and_keeps_the_full_height(self) -> None:
        old, new = Rect(0, 0, 320, 180), Rect(0, 0, 400, 200)
        assert label_after_resize(old, new, Rect(330, 0, 200, 180)) == Rect(410, 0, 200, 200)

    def test_a_label_left_of_or_above_the_picture_follows_the_corner(self) -> None:
        old, new = Rect(0, 0, 320, 180), Rect(0, 0, 640, 360)
        assert label_after_resize(old, new, Rect(-210, 40, 200, 50)) == Rect(-210, 40, 200, 50)
        assert label_after_resize(old, new, Rect(40, -60, 200, 50)) == Rect(40, -60, 200, 50)

    def test_typing_a_new_width_key_by_key_gives_the_same_label(self) -> None:
        # The width box of the inspector emits a value at each key: 4, 40, then 400.
        label = Rect(0, 190, 320, 60)
        rect = Rect(0, 0, 320, 180)
        for width in (4, 40, 400):
            new = Rect(0, 0, width, 180)
            label = label_after_resize(rect, new, label)
            rect = new
        assert label == label_after_resize(Rect(0, 0, 320, 180), rect, Rect(0, 190, 320, 60))
