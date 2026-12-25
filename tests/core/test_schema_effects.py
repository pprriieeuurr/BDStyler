"""Schema 7 of the project file: the graphic effects of the menu elements and shapes turned by any
angle, and what became of the files written before it (schema 6 by releases 1.5 and 1.6, schema 5
by 1.3 and 1.4, schema 4 by 1.1 and 1.2), whose shapes only turned by quarter turns.

Later versions of BDStyler write a later schema: what a save writes now is
``Project.SCHEMA_VERSION``.

Release 2.0.0b3 wrote the effects as schema 6, before release 1.5 took that number for the look of
the subtitles: a file of that beta says schema 6 and has them, the shapes of which are turned as
schema 7 turns them already (``TestFilesOfTheBeta``).
"""

from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import project_io
from bdstyler.core.locations import map_paths
from bdstyler.core.project_io import (
    FORMAT_ID,
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import (
    TemplateError,
    TemplateStore,
    read_template,
    write_template,
)
from bdstyler.models import (
    ImageElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    to_jsonable,
)
from bdstyler.models.shapes import Point, drawing, figure

SHADOW_KEYS = ("shadow", "shadow_color", "shadow_dx", "shadow_dy", "shadow_blur")
#: The keys of the effects, in each kind of element (a file of schema 7, or of 2.0.0b3, has them).
NEW_KEYS = {
    "text": ("outline_color", "outline_width", *SHADOW_KEYS),
    "image": ("opacity",),
    "shape": ("gradient", "gradient_color", "gradient_angle", *SHADOW_KEYS),
    "button": (),
}
BOXES = [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE]
POLYGONS = [kind for kind in ShapeKind if kind not in BOXES]
#: Where shapes were in the files written before schema 7: sides that differ by an even number, by
#: an odd one (the centre of the turned shape is then between two pixels), a square, a sliver, off
#: the frame.
PLACES = [
    Rect(100, 50, 300, 260),
    Rect(7, -3, 301, 100),
    Rect(0, 0, 80, 401),
    Rect(640, 300, 40, 40),
    Rect(-20, 1075, 1, 8),
]
#: The turns that the migration leaves as they are: none, the half turn of a shape that turned
#: (it looked then as it does now), and the angles that no schema before 7 had.
KEPT_TURNS = [
    (shape, rotation)
    for shape in ShapeKind
    for rotation in (0, 180, 45, 91)
    if not (shape in BOXES and rotation == 180)
]


def with_effects(project: Project) -> Project:
    """``project`` with every effect on the first shape, text and image of its main menu, an
    arrow turned a half turn and a star turned by an angle that no schema before 7 had.
    """
    main = project.menus[0]
    shape = next(element for element in main.elements if isinstance(element, ShapeElement))
    text = next(element for element in main.elements if isinstance(element, TextElement))
    shape.gradient, shape.gradient_color, shape.gradient_angle = True, "#102030FF", 45
    shape.shadow, shape.shadow_color = True, "#00000080"
    shape.shadow_dx, shape.shadow_dy, shape.shadow_blur = 0, 8, 0
    text.outline_color, text.outline_width = "#FF0000FF", 3
    text.shadow, text.shadow_dx, text.shadow_dy, text.shadow_blur = True, -2, 2, 10
    for element in main.elements:
        if isinstance(element, ImageElement):
            element.opacity = 40
    arrow = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(1300, 500, 200, 100), rotation=180)
    star = ShapeElement(shape=ShapeKind.STAR, rect=Rect(800, 500, 200, 200), rotation=33)
    main.elements.extend([arrow, star])
    return project


@pytest.fixture
def decorated(sample_project: Project) -> Project:
    return with_effects(sample_project)


def as_schema_6(project: Project) -> dict[str, Any]:
    """The envelope that releases 1.5 and 1.6 wrote for ``project``: schema 6, none of the keys
    of the effects (they know none). A file of 2.0.0b3 says schema 6 as well, with them.
    """
    data = project_to_dict(project)
    data["schema_version"] = 6
    for menu in data["project"]["menus"]:
        for element in menu["elements"]:
            for key in NEW_KEYS[element["kind"]]:
                del element[key]
    return data


def as_schema_5(project: Project) -> dict[str, Any]:
    """The envelope that releases 1.3 and 1.4 wrote for ``project``: schema 5, none of the keys of
    the effects. The keys of the look of the subtitles (schema 6) stay, which a file of 1.4 would
    not have: the tests of ``test_project_schema_6`` are those of a file without them.
    """
    data = as_schema_6(project)
    data["schema_version"] = 5
    return data


def as_schema_4(project: Project) -> dict[str, Any]:
    """The envelope that version 1.2 wrote for ``project``: schema 4, without what schema 5 added
    either (the deinterlacing of a title).
    """
    data = as_schema_5(project)
    data["schema_version"] = 4
    for title in data["project"]["titles"]:
        del title["deinterlace"]
    return data


#: The files written before the effects, by the version that wrote them: one of 1.6 goes through
#: the migration 6 → 7 alone, one of 1.3 through 5 → 6 first, one of 1.2 through 4 → 5 as well.
OLDER = {"1.6": as_schema_6, "1.3": as_schema_5, "1.2": as_schema_4}


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def elements_of(project: Project) -> list[Any]:
    return [element for menu in project.menus for element in menu.elements]


def new_values(element: Any) -> dict[str, Any]:
    return {key: getattr(element, key) for key in NEW_KEYS[type(element).KIND.value]}


class TestVersion:
    def test_the_schema_is_7_or_later(self) -> None:
        """Schema 9 (the pictures of the buttons, ``test_project_schema_9``) keeps the effects."""
        assert Project.SCHEMA_VERSION >= 7

    def test_a_saved_file_says_the_current_schema(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        assert f'"schema_version": {Project.SCHEMA_VERSION}' in path.read_text(encoding="utf-8")

    def test_every_schema_before_it_has_a_migration(self) -> None:
        """A bump without its migration would make every older file unreadable."""
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))
        assert {1, 2, 3, 4, 5, 6} <= set(project_io._MIGRATIONS)

    def test_the_migration_from_6_leaves_what_the_effects_were_written_with(
        self, decorated: Project
    ) -> None:
        """The half turn of a shape that turned, other angles and every effect: what a file of
        2.0.0b3 (schema 6 with the effects) holds is left alone.
        """
        payload = to_jsonable(decorated)
        turns = [element.get("rotation") for element in payload["menus"][0]["elements"]]
        assert turns[-2:] == [180, 33]
        assert project_io._MIGRATIONS[6](copy.deepcopy(payload)) == payload

    @pytest.mark.parametrize("schema", [4, 5])
    def test_the_migrations_before_6_leave_the_turns_to_the_one_of_6(self, schema: int) -> None:
        """4 → 5 is that of release 1.3 (the deinterlacing of a title) and 5 → 6 that of 1.5 (the
        look of the subtitles): a quarter turn of a file of 1.2 or 1.3 is rewritten once, by
        6 → 7, as that of a file of 1.5.
        """
        payload = payload_of(shape_of_schema_5("star", Rect(7, -3, 301, 100), 90))
        assert project_io._MIGRATIONS[schema](copy.deepcopy(payload)) == payload


class TestOlderFiles:
    @pytest.mark.parametrize("version", OLDER)
    def test_a_file_of_an_earlier_version_has_no_effect(
        self, sample_project: Project, tmp_path: Path, version: str
    ) -> None:
        older = OLDER[version]
        loaded = load_project(written(older(sample_project), tmp_path / f"v{version}.bdstyler"))
        for element in elements_of(loaded):
            assert new_values(element) == new_values(type(element)())
        assert project_from_dict(older(sample_project)) == sample_project  # nothing else

    @pytest.mark.parametrize("version", OLDER)
    def test_a_file_of_an_earlier_version_is_saved_again_as_the_current_schema(
        self, sample_project: Project, tmp_path: Path, version: str
    ) -> None:
        path = written(OLDER[version](sample_project), tmp_path / f"v{version}.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        banner, title, logo = data["project"]["menus"][0]["elements"][:3]
        assert (banner["gradient"], banner["shadow"], banner["shadow_color"]) == (
            False,
            False,
            "#00000099",
        )
        assert (title["outline_width"], title["shadow"], logo["opacity"]) == (0, False, 100)

    @pytest.mark.parametrize("schema", [4, 5, 6])
    def test_an_older_file_that_has_the_new_keys_anyway_keeps_them(
        self, decorated: Project, schema: int
    ) -> None:
        """What a hand edit may do: the migration does not wipe fields that are there."""
        data = project_to_dict(decorated)
        data["schema_version"] = schema
        assert project_from_dict(data) == decorated

    @pytest.mark.parametrize("schema", [1, 2, 3])
    def test_an_older_file_goes_through_every_migration(
        self, sample_project: Project, schema: int
    ) -> None:
        data = as_schema_4(sample_project)
        data["schema_version"] = schema
        for menu in data["project"]["menus"]:
            del menu["guides"]
            for element in menu["elements"]:
                del element["group_id"]
        assert project_from_dict(data) == sample_project


class TestNewerFiles:
    def test_the_next_schema_is_refused(self, decorated: Project) -> None:
        newer = Project.SCHEMA_VERSION + 1
        data = project_to_dict(decorated)
        data["schema_version"] = newer
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert f"schéma {newer}" in str(refused.value)
        assert f"jusqu'au schéma {Project.SCHEMA_VERSION}" in str(refused.value)

    @pytest.mark.parametrize("known", [5, 6])
    def test_the_releases_that_know_no_effect_refuse_a_file_that_has_them(
        self, decorated: Project, monkeypatch: pytest.MonkeyPatch, known: int
    ) -> None:
        """Releases 1.3 and 1.4 know schema 5 and 1.5 and 1.6 schema 6: they would drop the
        effects, and turn the shapes about their box, when they saved the project again.
        """
        data = project_to_dict(decorated)
        monkeypatch.setattr(Project, "SCHEMA_VERSION", known)
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert f"jusqu'au schéma {known}" in str(refused.value)

    def test_effects_are_read_back_equal(self, decorated: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(decorated, path)
        loaded = load_project(path)
        assert loaded == map_paths(decorated, lambda p: tmp_path / p)
        banner, title, logo = loaded.menus[0].elements[:3]
        assert new_values(banner) == {
            "gradient": True,
            "gradient_color": "#102030FF",
            "gradient_angle": 45,
            "shadow": True,
            "shadow_color": "#00000080",
            "shadow_dx": 0,
            "shadow_dy": 8,
            "shadow_blur": 0,
        }
        assert new_values(title) == {
            "outline_color": "#FF0000FF",
            "outline_width": 3,
            "shadow": True,
            "shadow_color": "#00000099",
            "shadow_dx": -2,
            "shadow_dy": 2,
            "shadow_blur": 10,
        }
        assert new_values(logo) == {"opacity": 40}
        assert loaded.menus[0].elements[-1].rotation == 33
        text = path.read_text(encoding="utf-8")
        save_project(loaded, path)  # and again: the file does not change
        assert path.read_text(encoding="utf-8") == text

    @pytest.mark.parametrize(
        ("element", "change", "said"),
        [
            (0, {"gradient_angle": "down"}, r"menus\[0\]\.elements\[0\]\.gradient_angle"),
            (0, {"rotation": 400}, r"menus\[0\]\.elements\[0\] : ShapeElement\.rotation"),
            (1, {"shadow_blur": -1}, r"menus\[0\]\.elements\[1\] : TextElement\.shadow_blur"),
            (1, {"outline_color": "red"}, r"menus\[0\]\.elements\[1\] : Couleur invalide"),
            (2, {"opacity": 300}, r"menus\[0\]\.elements\[2\] : ImageElement\.opacity"),
        ],
    )
    def test_a_damaged_effect_is_reported_with_its_place(
        self, decorated: Project, tmp_path: Path, element: int, change: dict[str, Any], said: str
    ) -> None:
        data = project_to_dict(decorated)
        data["project"]["menus"][0]["elements"][element].update(change)
        with pytest.raises(ProjectFormatError, match=said):
            load_project(written(data, tmp_path / "x.bdstyler"))


# --------------------------------------------------------------------------- #
# The shapes that the schemas before 7 turned by quarter turns
# --------------------------------------------------------------------------- #
def shape_of_schema_5(
    shape: str | None, rect: Rect, rotation: Any, **others: Any
) -> dict[str, Any]:
    """A shape as version 1.3 wrote it, and those before it (the keys it needs, at least)."""
    element = {"kind": "shape", "rect": to_jsonable(rect), "rotation": rotation, **others}
    return element if shape is None else {**element, "shape": shape}


def payload_of(*elements: Any) -> dict[str, Any]:
    return {"menus": [{"elements": list(elements)}]}


def read(payload: dict[str, Any], schema: int = 6) -> Project:
    """The project of a file of ``schema`` that holds ``payload``: by default one of release 1.6,
    the last one before the effects.
    """
    return project_from_dict({"format": FORMAT_ID, "schema_version": schema, "project": payload})


def read_shape(element: dict[str, Any], schema: int = 6) -> ShapeElement:
    [loaded] = read(payload_of(element), schema).menus[0].elements
    assert isinstance(loaded, ShapeElement)
    return loaded


def moved(points: tuple[Point, ...], dx: int, dy: int) -> tuple[Point, ...]:
    return tuple((x + dx, y + dy) for x, y in points)


class TestQuarterTurns:
    """Schema 6, and those before it, made a shape turned by 90° or 270° in the box turned with it,
    then laid it in its own box; schema 7 turns it about the centre of its box. The migration gives
    it the box that shows the same picture.
    """

    @pytest.mark.parametrize("shape", POLYGONS)
    @pytest.mark.parametrize("rotation", [90, 270])
    def test_a_polygon_keeps_every_point_of_its_picture(
        self, shape: ShapeKind, rotation: int
    ) -> None:
        for old in PLACES:
            for radius, stroke in ((0, 0), (12, 9)):
                element = shape_of_schema_5(
                    shape.value, old, rotation, corner_radius=radius, stroke_width=stroke
                )
                loaded = read_shape(element)
                new = loaded.rect
                assert (loaded.shape, loaded.rotation) == (shape, rotation)
                assert (new.width, new.height) == (old.height, old.width)
                assert loaded.extent == old  # turned, it covers the box it had
                # What schema 5 drew from the corner of the old box, seen from that of the new one.
                dx, dy = old.x - new.x, old.y - new.y
                color, ring = drawing(shape, old.width, old.height, radius, rotation, stroke)
                made = figure(shape, new.width, new.height, radius, rotation, stroke)
                assert made.area == moved(color, dx, dy)
                assert made.ring == tuple(moved(part, dx, dy) for part in ring)
                assert made.outer == moved(ring[0] if ring else color, dx, dy)

    @pytest.mark.parametrize("schema", [4, 5])
    def test_a_quarter_turn_of_an_older_file_is_read_as_one_of_1_6(self, schema: int) -> None:
        """A file of 1.6 goes through the migration 6 → 7 alone, one of 1.3 through 5 → 6 first and
        one of 1.2 through 4 → 5 as well: each shape gets the same box, which, turned, covers the
        one that the shape filled.
        """
        drawn = {"id": "forme", "corner_radius": 12, "stroke_width": 9}
        for shape in POLYGONS:
            for old in PLACES:
                element = shape_of_schema_5(shape.value, old, 270, **drawn)
                loaded = read_shape(element, schema)
                assert (loaded.rotation, loaded.extent) == (270, old)
                assert loaded == read_shape(element, 6)
        for shape in ("rectangle", "ellipse"):
            box = read_shape(shape_of_schema_5(shape, PLACES[1], 90), schema)
            assert (box.rotation, box.rect) == (0, PLACES[1])

    def test_the_box_is_turned_about_its_centre_to_the_nearest_pixel(self) -> None:
        even = read_shape(shape_of_schema_5("arrow", Rect(100, 50, 300, 260), 90))
        assert even.rect == Rect(120, 30, 260, 300)  # the same centre: (250, 180)
        odd = read_shape(shape_of_schema_5("arrow", Rect(7, -3, 301, 100), 270))
        assert odd.rect == Rect(108, -103, 100, 301)  # half a pixel from it, as it is drawn
        square = read_shape(shape_of_schema_5("arrow", Rect(640, 300, 40, 40), 90))
        assert square.rect == Rect(640, 300, 40, 40)

    @pytest.mark.parametrize("shape", ["rectangle", "ellipse", None])
    @pytest.mark.parametrize("rotation", [90, 180, 270])
    def test_a_rectangle_or_an_ellipse_forgets_the_turn_it_ignored(
        self, shape: str | None, rotation: int
    ) -> None:
        """They were drawn the same whatever their rotation; schema 7 would turn them."""
        for old in PLACES:
            loaded = read_shape(shape_of_schema_5(shape, old, rotation, corner_radius=12))
            assert (loaded.rotation, loaded.rect, loaded.extent) == (0, old, old)
            assert loaded.shape is ShapeKind(shape or "rectangle")

    @pytest.mark.parametrize("shape", ["rectangle", "ellipse", None])
    def test_a_gradient_given_later_to_a_box_that_was_half_turned_runs_as_it_says(
        self, shape: str | None
    ) -> None:
        """Versions 1.2 and 1.3 wrote backdrops turned a half turn, which showed on no picture. A
        gradient turns with its shape: left at 180°, one that goes "from top to bottom" would start
        at the bottom.
        """
        backdrop = read_shape(shape_of_schema_5(shape, Rect(0, 0, 1920, 1080), 180))
        backdrop.gradient, backdrop.gradient_angle = True, 90
        assert backdrop.rotation == 0
        saved = to_jsonable(backdrop)
        assert (saved["rotation"], saved["gradient_angle"]) == (0, 90)

    @pytest.mark.parametrize(("shape", "rotation"), KEPT_TURNS)
    def test_no_other_angle_is_touched(self, shape: ShapeKind, rotation: int) -> None:
        """The half turn of a polygon looked then as it does now; schema 6 had no other angle,
        but a file corrected by hand may hold one.
        """
        element = shape_of_schema_5(shape.value, Rect(7, -3, 301, 100), rotation)
        payload = payload_of(element)
        assert project_io._MIGRATIONS[6](payload) == payload_of(element)
        loaded = read_shape(element)
        assert (loaded.rotation, loaded.rect) == (rotation, Rect(7, -3, 301, 100))

    def test_only_shapes_are_turned(self) -> None:
        rect = to_jsonable(Rect(7, -3, 301, 100))
        others = [
            {"kind": kind, "rect": rect, "rotation": 90} for kind in ("text", "image", "button")
        ]
        payload = payload_of(*others, {"rect": rect, "rotation": 90, "shape": "star"})
        assert project_io._MIGRATIONS[6](copy.deepcopy(payload)) == payload

    def test_a_whole_number_written_with_a_decimal_point_is_a_quarter_turn_too(self) -> None:
        rect = {"x": 7.0, "y": -3.0, "width": 301.0, "height": 100.0}
        star = read_shape({"kind": "shape", "shape": "star", "rotation": 90.0, "rect": rect})
        assert (star.rotation, star.rect) == (90, Rect(108, -103, 100, 301))
        assert type(star.rotation) is int
        for turn in (270.0, 180.0):
            box = read_shape({"kind": "shape", "shape": "ellipse", "rotation": turn, "rect": rect})
            assert (box.rotation, box.rect) == (0, Rect(7, -3, 301, 100))

    def test_every_shape_of_every_menu_is_turned_and_the_rest_is_kept(self) -> None:
        star = shape_of_schema_5("star", Rect(7, -3, 301, 100), 90, name="étoile", fill="#FF0000FF")
        text = {"kind": "text", "text": "Titre", "rect": to_jsonable(Rect(0, 0, 500, 80))}
        project = read(
            {
                "name": "Deux menus",
                "menus": [
                    {"name": "Un", "elements": [text, star]},
                    {"name": "Deux", "elements": [star, star, text]},
                ],
            }
        )
        assert (project.name, [menu.name for menu in project.menus]) == (
            "Deux menus",
            ["Un", "Deux"],
        )
        shapes = [e for e in elements_of(project) if isinstance(e, ShapeElement)]
        assert [(e.name, e.fill, e.rect) for e in shapes] == [
            ("étoile", "#FF0000FF", Rect(108, -103, 100, 301))
        ] * 3
        texts = [e for e in elements_of(project) if isinstance(e, TextElement)]
        assert [(e.text, e.rect) for e in texts] == [("Titre", Rect(0, 0, 500, 80))] * 2

    def test_the_file_that_was_read_is_not_changed(self) -> None:
        payload = payload_of(
            shape_of_schema_5("star", Rect(7, -3, 301, 100), 90),
            shape_of_schema_5("ellipse", Rect(7, -3, 301, 100), 270),
        )
        before = copy.deepcopy(payload)
        migrated = project_io._MIGRATIONS[6](payload)
        assert payload == before
        assert migrated != payload and migrated is not payload
        star, ellipse = migrated["menus"][0]["elements"]
        assert (star["rect"]["width"], ellipse["rotation"]) == (100, 0)

    def test_a_shape_turned_beyond_the_limits_of_a_rectangle_stays_where_it_is(self) -> None:
        """A million pixels from the menu, where nothing shows: the file opened, and still does."""
        far = Rect(-1_000_000, 0, 1, 1_000_000)
        loaded = read_shape(shape_of_schema_5("star", far, 90))
        assert (loaded.rotation, loaded.rect) == (90, far)
        assert loaded.extent.right < 0  # out of sight before, and after


def star(**changed: Any) -> dict[str, Any]:
    """A star of schema 5 turned a quarter turn, with something else in place of some keys."""
    return {**shape_of_schema_5("star", Rect(7, -3, 301, 100), 90), **changed}


#: What no version wrote, in the places that the migration looks at; with what the reading that
#: follows says of it.
DAMAGED = [
    ({"menus": "none"}, "menus : liste attendue"),
    ({"menus": None}, "menus : liste attendue"),
    ({"menus": {"elements": []}}, "menus : liste attendue"),
    ({"menus": [3]}, r"menus\[0\] : objet attendu"),
    ({"menus": [None]}, r"menus\[0\] : objet attendu"),
    ({"menus": [{"elements": 3}]}, r"menus\[0\]\.elements : liste attendue"),
    ({"menus": [{"elements": {"kind": "shape"}}]}, r"menus\[0\]\.elements : liste attendue"),
    (payload_of("star"), r"elements\[0\] : union ambiguë"),
    (payload_of(None), r"elements\[0\] : valeur nulle interdite"),
    (payload_of([90]), r"elements\[0\] : union ambiguë"),
    (payload_of({"kind": ["shape"], "rotation": 90}), r"elements\[0\] : type d'élément inconnu"),
    (payload_of(star(rect="wide")), r"elements\[0\]\.rect : objet attendu"),
    (payload_of(star(rect=None)), r"elements\[0\]\.rect : objet attendu"),
    (payload_of(star(rect=[7, -3, 301, 100])), r"elements\[0\]\.rect : objet attendu"),
    (payload_of(star(rect={"x": 7, "y": -3, "width": 301})), r"rect\.height : champ obligatoire"),
    (
        payload_of(star(rect={"x": "7", "y": -3, "width": 301, "height": 100})),
        r"rect\.x : entier attendu, reçu str",
    ),
    (
        payload_of(star(rect={"x": 7, "y": -3, "width": 301, "height": None})),
        r"rect\.height : entier attendu, reçu null",
    ),
    (
        payload_of(star(rect={"x": 7.5, "y": -3, "width": 301, "height": 100})),
        r"rect\.x : entier attendu, reçu 7\.5",
    ),
    (
        payload_of(star(rect={"x": True, "y": -3, "width": 301, "height": 100})),
        r"rect\.x : entier attendu, reçu bool",
    ),
    (
        payload_of(star(rect={"x": 7, "y": -3, "width": 0, "height": 100})),
        r"rect : Rect : dimensions invalides \(0×100\)",
    ),
    (
        payload_of(star(rect={"x": 2_000_000, "y": -3, "width": 301, "height": 100})),
        r"rect : Rect\.x : valeur 2000000 hors limites",
    ),
    (  # beyond the limits, where the box turned with it would be within them
        payload_of(star(rect={"x": 1_000_100, "y": 0, "width": 1, "height": 1000})),
        r"rect : Rect\.x : valeur 1000100 hors limites",
    ),
    (
        payload_of(star(rect={"x": 7, "y": -3, "width": 301, "height": 2**70})),
        r"rect\.height : nombre démesuré",
    ),
    (
        payload_of(star(rect={"x": 7, "y": -3, "width": 1e300, "height": 100})),
        r"rect\.width : nombre démesuré",
    ),
    (payload_of(star(rotation="90")), r"rotation : entier attendu, reçu str"),
    (payload_of(star(rotation=True)), r"rotation : entier attendu, reçu bool"),
    (payload_of(star(rotation=None)), r"rotation : entier attendu, reçu null"),
    (payload_of(star(rotation=[90])), r"rotation : entier attendu, reçu list"),
    (payload_of(star(rotation=90.5)), r"rotation : entier attendu, reçu 90\.5"),
    (payload_of(star(rotation=float("nan"))), r"rotation : entier attendu"),
    (payload_of(star(rotation=450)), r"elements\[0\] : ShapeElement\.rotation : valeur 450"),
]
#: Shapes of no known kind: the migration cannot tell whether they ignored their rotation.
UNKNOWN = [
    (payload_of(star(shape="blob")), r"elements\[0\]\.shape : valeur 'blob' invalide"),
    (payload_of(star(shape=None)), r"elements\[0\]\.shape : valeur None invalide"),
    (payload_of(star(shape=3)), r"elements\[0\]\.shape : valeur 3 invalide"),
]


class TestDamagedFiles:
    """The migration reads the file before anything has checked it: it must neither fail on what
    it does not understand, nor repair it, and the reading that follows says what is wrong.
    """

    @pytest.mark.parametrize(("payload", "said"), DAMAGED)
    def test_what_is_damaged_is_left_as_it_is_and_reported(
        self, payload: dict[str, Any], said: str
    ) -> None:
        before = copy.deepcopy(payload)
        migrated = project_io._MIGRATIONS[6](payload)
        assert json.dumps(migrated) == json.dumps(before) == json.dumps(payload)
        with pytest.raises(ProjectFormatError, match=said):
            read(payload)

    @pytest.mark.parametrize(("payload", "said"), UNKNOWN)
    def test_a_shape_of_an_unknown_kind_is_reported(
        self, payload: dict[str, Any], said: str
    ) -> None:
        before = copy.deepcopy(payload)
        project_io._MIGRATIONS[6](payload)
        assert payload == before
        with pytest.raises(ProjectFormatError, match=said):
            read(payload)

    def test_a_shape_without_a_rectangle_gets_the_one_of_a_new_shape(self) -> None:
        """No version wrote one: it is read with the defaults, as any missing key."""
        element = star()
        del element["rect"]
        payload = payload_of(element)
        assert project_io._MIGRATIONS[6](payload) == payload_of(element)
        loaded = read_shape(element)
        assert (loaded.rotation, loaded.rect) == (90, ShapeElement().rect)

    def test_a_project_without_menus_or_a_menu_without_elements(self) -> None:
        assert read({}).menus == []
        assert read({"menus": []}).menus == []
        assert read({"menus": [{}]}).menus[0].elements == []
        assert read({"menus": [{"elements": []}]}).menus[0].elements == []


# --------------------------------------------------------------------------- #
# The templates of the user
# --------------------------------------------------------------------------- #
def rewritten(path: Path, **replaced: Any) -> Path:
    """The template ``path`` with some keys of its ``template.json`` replaced (a copy)."""
    target = path.with_name("changed.bdtemplate")
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(target, "w") as copy_:
        for name in source.namelist():
            content = source.read(name)
            if name == "template.json":
                content = json.dumps({**json.loads(content), **replaced}).encode()
            copy_.writestr(name, content)
    return target


@pytest.fixture
def movie() -> Project:
    """A project whose menus come from a template (no file of its own), with effects."""
    return with_effects(get_template("movie").build("gold"))


class TestTemplates:
    def test_a_saved_template_says_the_current_schema_and_keeps_the_effects(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        with zipfile.ZipFile(path) as archive:
            data = json.loads(archive.read("template.json"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["menus"][0]["elements"][-1]["rotation"] == 33
        kept = read_template(path).project.menus[0]
        assert [new_values(element) for element in kept.elements] == [
            new_values(element) for element in movie.menus[0].elements
        ]
        assert kept.elements[-1].rotation == 33

    @pytest.mark.parametrize("schema", [4, 5, 6])
    def test_a_template_of_an_earlier_version_still_loads_and_looks_the_same(
        self, tmp_path: Path, schema: int
    ) -> None:
        """Written by 1.2 (schema 4), by 1.3 (schema 5) or by 1.5 (schema 6)."""
        plain = get_template("movie").build("gold")
        arrow = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(100, 100, 301, 100), rotation=90)
        plain.menus[0].elements.append(arrow)
        path = tmp_path / "t.bdtemplate"
        write_template(path, plain, "Ancien")
        with zipfile.ZipFile(path) as archive:
            old = json.loads(archive.read("template.json"))["project"]
        for menu in old["menus"]:
            for element in menu["elements"]:
                for key in NEW_KEYS[element["kind"]]:
                    del element[key]
        if schema == 4:
            for title in old["titles"]:
                title.pop("deinterlace", None)
        content = read_template(rewritten(path, schema_version=schema, project=old))
        for element in elements_of(content.project):
            assert new_values(element) == new_values(type(element)())
        *others, turned = content.project.menus[0].elements
        assert [element.rect for element in others] == [
            element.rect for element in plain.menus[0].elements[:-1]
        ]
        assert (turned.rotation, turned.rect) == (90, Rect(201, 0, 100, 301))
        assert turned.extent == arrow.rect  # where versions 1.2 to 1.6 drew it

    @pytest.mark.parametrize("schema", [5, 6])
    def test_a_template_of_an_earlier_version_is_received_once(
        self, tmp_path: Path, schema: int
    ) -> None:
        """The copy that this version keeps of it says the current schema and the effects: it is
        the same template as the file that came, which is not received a second time as another
        one."""
        plain = get_template("movie").build("gold")
        path = tmp_path / "t.bdtemplate"
        write_template(path, plain, "Ancien")
        with zipfile.ZipFile(path) as archive:
            old = json.loads(archive.read("template.json"))["project"]
        for menu in old["menus"]:
            for element in menu["elements"]:
                for key in NEW_KEYS[element["kind"]]:
                    del element[key]
        sent = rewritten(path, schema_version=schema, project=old, app_version="1.6.0")
        store = TemplateStore(tmp_path / "store")
        received = store.import_file(sent)
        assert received.name == "Ancien"
        assert store.import_file(sent) == received
        assert [template.name for template in store.templates()] == ["Ancien"]

    def test_a_template_of_the_next_schema_is_refused(self, movie: Project, tmp_path: Path) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Futur")
        with pytest.raises(
            TemplateError, match="Ce modèle a été créé par une version plus récente"
        ):
            read_template(rewritten(path, schema_version=Project.SCHEMA_VERSION + 1))


class TestFilesOfTheBeta:
    """2.0.0b3 wrote the effects as schema 6, before release 1.5 took that number for the look of
    the subtitles. Its files say schema 6 as releases 1.5 and 1.6's do, and hold shapes that are
    turned about their centre already: only the effects tell the one from the other.
    """

    ROTATED = Rect(7, -3, 301, 100)

    def test_a_shape_of_the_beta_is_read_as_it_was_written(self) -> None:
        written_by_the_beta = shape_of_schema_5(
            "star", self.ROTATED, 90, gradient=False, shadow=False
        )
        loaded = read_shape(written_by_the_beta, 6)
        assert (loaded.rotation, loaded.rect) == (90, self.ROTATED)

    def test_the_same_shape_of_release_1_6_is_turned_in_its_box(self) -> None:
        loaded = read_shape(shape_of_schema_5("star", self.ROTATED, 90), 6)
        assert (loaded.rotation, loaded.rect) == (90, Rect(108, -103, 100, 301))

    @pytest.mark.parametrize("effect", ["gradient", "shadow"])
    def test_each_effect_is_enough_to_tell_the_beta(self, effect: str) -> None:
        loaded = read_shape(shape_of_schema_5("arrow", self.ROTATED, 270, **{effect: False}), 6)
        assert (loaded.rotation, loaded.rect) == (270, self.ROTATED)

    def test_a_rectangle_of_the_beta_keeps_the_half_turn_that_it_gave_it(self) -> None:
        """The beta turns a rectangle too (a rotation is a real one there)."""
        loaded = read_shape(shape_of_schema_5("rectangle", self.ROTATED, 180, gradient=True), 6)
        assert (loaded.rotation, loaded.rect) == (180, self.ROTATED)

    def test_a_file_of_the_beta_is_saved_again_as_the_current_schema_with_everything(
        self, decorated: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(decorated)
        data["schema_version"] = 6  # what the beta said
        path = written(data, tmp_path / "beta.bdstyler")
        loaded = load_project(path)
        assert loaded == map_paths(decorated, lambda p: tmp_path / p)
        save_project(loaded, path)
        assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == (
            Project.SCHEMA_VERSION
        )
        assert load_project(path) == loaded
