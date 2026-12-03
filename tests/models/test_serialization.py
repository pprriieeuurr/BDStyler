"""Sérialisation JSON des modèles : aller-retour fidèle et erreurs localisées."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest

from bdstyler.models import (
    Button,
    ElementKind,
    Project,
    SerializationError,
    TextElement,
    from_jsonable,
    to_jsonable,
)


def roundtrip(project: Project) -> Project:
    text = json.dumps(to_jsonable(project), ensure_ascii=False)
    loaded: Project = from_jsonable(Project, json.loads(text))
    return loaded


def test_roundtrip_is_lossless(sample_project: Project) -> None:
    assert roundtrip(sample_project) == sample_project


def test_roundtrip_preserves_concrete_element_types(sample_project: Project) -> None:
    loaded = roundtrip(sample_project)
    kinds = [type(e).__name__ for e in loaded.menus[0].elements]
    assert kinds == [
        "ShapeElement",
        "TextElement",
        "ImageElement",
        "Button",
        "Button",
        "Button",
    ]


def test_json_is_readable_and_discriminated(sample_project: Project) -> None:
    data = to_jsonable(sample_project)
    elements = data["menus"][0]["elements"]
    assert [e["kind"] for e in elements] == ["shape", "text", "image", "button", "button", "button"]
    assert elements[1]["rect"] == {"x": 160, "y": 60, "width": 1200, "height": 120}
    assert elements[2]["path"] == "img/logo.png"  # chemins en « / » même sous Windows
    assert data["menus"][0]["resolution"] == "1920x1080"  # énumérations par valeur
    assert elements[3]["style"]["selected"]["fill"] == "#2563EBE6"
    assert ElementKind.BUTTON.value == "button"


def test_unknown_fields_are_ignored_and_missing_fields_default(sample_project: Project) -> None:
    data = to_jsonable(sample_project)
    data["champ_futur"] = 42
    del data["menus"][0]["elements"][1]["align"]
    loaded: Project = from_jsonable(Project, data)
    text = loaded.menus[0].elements[1]
    assert isinstance(text, TextElement)
    assert text.align == TextElement().align


def _mutated(sample_project: Project, mutate: Any) -> dict[str, Any]:
    data: dict[str, Any] = to_jsonable(sample_project)
    mutate(data)
    return data


@pytest.mark.parametrize(
    ("mutate", "expected_path"),
    [
        (
            lambda d: d["menus"][0]["elements"][1]["rect"].update(width="large"),
            "menus[0].elements[1].rect.width",
        ),
        (lambda d: d["menus"][0]["elements"][1].update(color="rouge"), "menus[0].elements[1]"),
        (lambda d: d["menus"][0].update(resolution="640x480"), "menus[0].resolution"),
        (lambda d: d["menus"][0]["elements"][0].update(kind="hologramme"), "menus[0].elements[0]"),
        (
            lambda d: d["menus"][0]["elements"][3]["navigation"].update(up=12),
            "menus[0].elements[3].navigation.up",
        ),
        (lambda d: d["titles"][0].update(chapters="aucun"), "titles[0].chapters"),
        (
            lambda d: d["menus"][0]["elements"][1]["rect"].update(width=0),
            "menus[0].elements[1].rect",
        ),
    ],
)
def test_errors_name_the_faulty_field(
    sample_project: Project, mutate: Any, expected_path: str
) -> None:
    with pytest.raises(SerializationError) as excinfo:
        from_jsonable(Project, _mutated(sample_project, mutate))
    assert excinfo.value.path == expected_path


def test_missing_required_field_is_reported(sample_project: Project) -> None:
    data = to_jsonable(sample_project)
    del data["menus"][0]["elements"][1]["rect"]["height"]
    with pytest.raises(SerializationError, match="obligatoire"):
        from_jsonable(Project, data)


def test_float_that_is_integral_is_accepted_for_int(sample_project: Project) -> None:
    data = to_jsonable(sample_project)
    data["menus"][0]["elements"][1]["rect"]["x"] = 160.0
    loaded: Project = from_jsonable(Project, data)
    assert loaded.menus[0].elements[1].rect.x == 160


def test_bool_is_not_accepted_for_int(sample_project: Project) -> None:
    data = to_jsonable(sample_project)
    data["menus"][0]["elements"][1]["rect"]["x"] = True
    with pytest.raises(SerializationError):
        from_jsonable(Project, data)


def test_button_actions_roundtrip(sample_project: Project) -> None:
    loaded = roundtrip(sample_project)
    button = loaded.menus[0].get_button("btn-play")
    assert isinstance(button, Button)
    assert button.actions[0].title_id == sample_project.titles[0].id


@dataclass(frozen=True)
class _WithTuples:
    values: tuple[int, ...] = ()
    names: tuple[str, ...] = ()


def test_homogeneous_tuples_roundtrip_as_json_lists() -> None:
    sample = _WithTuples(values=(1, 2, 3), names=("a",))
    data = to_jsonable(sample)
    assert data == {"values": [1, 2, 3], "names": ["a"]}
    loaded = from_jsonable(_WithTuples, data)
    assert loaded == sample and isinstance(loaded.values, tuple)  # un tuple, pas une liste


def test_tuple_errors_name_the_faulty_item() -> None:
    with pytest.raises(SerializationError, match=r"values\[1\]"):
        from_jsonable(_WithTuples, {"values": [1, "x"]})
    with pytest.raises(SerializationError, match="liste attendue"):
        from_jsonable(_WithTuples, {"values": 5})


def test_heterogeneous_tuples_are_a_programming_error() -> None:
    with pytest.raises(TypeError, match="Annotation non gérée"):
        from_jsonable(tuple[int, str], [1, "a"])
