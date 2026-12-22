"""JSON serialization of the models: faithful round trip and located errors."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from bdstyler.models import (
    FPS_25,
    Button,
    Deinterlace,
    ElementKind,
    FieldOrder,
    FrameRate,
    MediaInfo,
    Menu,
    Project,
    Rect,
    ScanType,
    SerializationError,
    ShapeElement,
    TextElement,
    VideoStreamInfo,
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
    assert elements[2]["path"] == "img/logo.png"  # paths with "/" even on Windows
    assert data["menus"][0]["resolution"] == "1920x1080"  # enumerations by value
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


@pytest.mark.parametrize("mode", list(Deinterlace))
def test_the_deinterlacing_of_a_title_is_written_by_value_and_read_back(
    sample_project: Project, mode: Deinterlace
) -> None:
    sample_project.titles[0].deinterlace = mode
    data = to_jsonable(sample_project)
    assert data["titles"][0]["deinterlace"] == mode.value
    assert data["titles"][1]["deinterlace"] == "auto"  # the other title kept the default
    loaded = roundtrip(sample_project)
    assert loaded.titles[0].deinterlace is mode
    assert loaded.titles[1].deinterlace is Deinterlace.AUTO


def test_a_title_without_the_deinterlacing_is_automatic(sample_project: Project) -> None:
    """What a file of schema 4 holds: no key, and the analysis alone decides, as it did."""
    data = to_jsonable(sample_project)
    for title in data["titles"]:
        del title["deinterlace"]
    loaded: Project = from_jsonable(Project, data)
    assert [title.deinterlace for title in loaded.titles] == [Deinterlace.AUTO] * 2
    assert loaded == sample_project


def test_an_unknown_deinterlacing_is_refused_where_it_is(sample_project: Project) -> None:
    data = to_jsonable(sample_project)
    data["titles"][1]["deinterlace"] = "yadif"
    with pytest.raises(SerializationError, match="'yadif'") as refused:
        from_jsonable(Project, data)
    assert refused.value.path == "titles[1].deinterlace"
    assert "'auto', 'off', 'on', 'fields'" in str(refused.value)


def test_the_popup_menu_of_a_title_is_written_as_a_menu_and_read_back(
    sample_project: Project,
) -> None:
    """Its elements keep their types, and what its buttons do keeps the titles that it names."""
    popup = Menu(
        elements=[
            ShapeElement(rect=Rect(0, 800, 1920, 280)),
            TextElement(rect=Rect(100, 820, 200, 50), text="Son"),
            sample_project.menus[1].elements[0],
        ]
    )
    popup.default_button_id = "btn-ch1"
    sample_project.titles[1].popup = popup
    data = to_jsonable(sample_project)
    assert data["titles"][0]["popup"] is None
    written = data["titles"][1]["popup"]
    assert written.keys() == data["menus"][0].keys()
    assert [element["kind"] for element in written["elements"]] == ["shape", "text", "button"]
    loaded = roundtrip(sample_project)
    assert loaded == sample_project and loaded.titles[1].popup is not None
    assert [type(element) for element in loaded.titles[1].popup.elements] == [
        ShapeElement,
        TextElement,
        Button,
    ]


def test_a_title_without_the_popup_menu_has_none(sample_project: Project) -> None:
    """What a file of schema 7 holds: no key."""
    data = to_jsonable(sample_project)
    for title in data["titles"]:
        del title["popup"]
    assert from_jsonable(Project, data) == sample_project


def test_what_is_wrong_in_a_popup_menu_is_refused_where_it_is(sample_project: Project) -> None:
    sample_project.titles[1].popup = Menu(elements=[TextElement()])
    data = to_jsonable(sample_project)
    data["titles"][1]["popup"]["elements"][0]["rect"]["width"] = "large"
    with pytest.raises(SerializationError) as refused:
        from_jsonable(Project, data)
    assert refused.value.path == "titles[1].popup.elements[0].rect.width"


def with_video(project: Project, order: FieldOrder | None) -> None:
    """Gives the first title the analysis of an interlaced video whose fields come ``order``."""
    video = VideoStreamInfo(scan_type=ScanType.INTERLACED, field_order=order)
    project.titles[0].media = MediaInfo(path=Path("film.mkv"), video=video)


@pytest.mark.parametrize("order", [FieldOrder.TFF, FieldOrder.BFF, None])
def test_the_order_of_the_fields_of_a_video_is_written_by_value_and_read_back(
    sample_project: Project, order: FieldOrder | None
) -> None:
    with_video(sample_project, order)
    written = to_jsonable(sample_project)["titles"][0]["media"]["video"]
    assert written["field_order"] == (order.value if order is not None else None)
    loaded = roundtrip(sample_project).titles[0].media
    assert loaded is not None and loaded.video is not None
    assert loaded.video.field_order is order


def test_an_analysis_kept_before_the_order_of_the_fields_loads_without_it(
    sample_project: Project,
) -> None:
    """What a file saved by release 1.1 holds: an interlaced video with no order."""
    with_video(sample_project, FieldOrder.BFF)
    data = to_jsonable(sample_project)
    del data["titles"][0]["media"]["video"]["field_order"]
    loaded: Project = from_jsonable(Project, data)
    old = loaded.titles[0].media
    assert old is not None and old.video is not None
    assert old.video.scan_type is ScanType.INTERLACED and old.video.field_order is None


def test_an_unknown_order_of_the_fields_is_refused_where_it_is(sample_project: Project) -> None:
    with_video(sample_project, FieldOrder.TFF)
    data = to_jsonable(sample_project)
    data["titles"][0]["media"]["video"]["field_order"] = "tb"
    with pytest.raises(SerializationError) as refused:
        from_jsonable(Project, data)
    assert refused.value.path == "titles[0].media.video.field_order"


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
            lambda d: d["menus"][0]["elements"][1].update(outline_color="noir"),
            "menus[0].elements[1]",
        ),
        (
            lambda d: d["menus"][0]["elements"][1].update(shadow_color="#12"),
            "menus[0].elements[1]",
        ),
        (
            lambda d: d["menus"][0]["elements"][0].update(gradient_color="bleu nuit"),
            "menus[0].elements[0]",
        ),
        (
            lambda d: d["menus"][0]["elements"][0].update(gradient="oui"),
            "menus[0].elements[0].gradient",
        ),
        (
            lambda d: d["menus"][0]["elements"][2].update(opacity="50 %"),
            "menus[0].elements[2].opacity",
        ),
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


@pytest.mark.parametrize(
    ("mutate", "expected_path", "said"),
    [
        (
            lambda d: d["menus"][0]["elements"][1]["font"].update(size=2**63),
            "menus[0].elements[1].font.size",
            "nombre démesuré",
        ),
        (
            lambda d: d["menus"][0]["elements"][1]["font"].update(size=100_000),
            "menus[0].elements[1].font",
            "FontStyle.size : valeur 100000 hors limites (de 1 à 2000)",
        ),
        (
            lambda d: d["menus"][0]["elements"][1]["rect"].update(x=-(10**9)),
            "menus[0].elements[1].rect",
            "Rect.x : valeur -1000000000 hors limites",
        ),
        (
            lambda d: d["menus"][0]["elements"][0].update(stroke_width=5000),
            "menus[0].elements[0]",
            "ShapeElement.stroke_width",
        ),
        (
            lambda d: d["menus"][0]["elements"][0].update(rotation=360),
            "menus[0].elements[0]",
            "ShapeElement.rotation : valeur 360 hors limites (de 0 à 359)",
        ),
        (
            lambda d: d["menus"][0]["elements"][0].update(gradient_angle=-90),
            "menus[0].elements[0]",
            "ShapeElement.gradient_angle : valeur -90 hors limites (de 0 à 359)",
        ),
        (
            lambda d: d["menus"][0]["elements"][0].update(shadow_blur=1e300),
            "menus[0].elements[0].shadow_blur",
            "nombre démesuré",
        ),
        (
            lambda d: d["menus"][0]["elements"][1].update(outline_width=5000),
            "menus[0].elements[1]",
            "TextElement.outline_width : valeur 5000 hors limites (de 0 à 100)",
        ),
        (
            lambda d: d["menus"][0]["elements"][1].update(shadow_dx=-(10**9)),
            "menus[0].elements[1]",
            "TextElement.shadow_dx : valeur -1000000000 hors limites (de -500 à 500)",
        ),
        (
            lambda d: d["menus"][0]["elements"][1].update(shadow_dy=2**63),
            "menus[0].elements[1].shadow_dy",
            "nombre démesuré",
        ),
        (
            lambda d: d["menus"][0]["elements"][2].update(opacity=255),
            "menus[0].elements[2]",
            "ImageElement.opacity : valeur 255 hors limites (de 0 à 100)",
        ),
        (
            lambda d: d["titles"][0]["chapters"][1].update(time_ms=-(2**70)),
            "titles[0].chapters[1].time_ms",
            "nombre démesuré",
        ),
        (
            lambda d: d["titles"][0]["chapters"][1].update(time_ms=1e300),
            "titles[0].chapters[1].time_ms",
            "nombre démesuré",
        ),
    ],
)
def test_numbers_out_of_all_proportion_are_refused(
    sample_project: Project, mutate: Any, expected_path: str, said: str
) -> None:
    # A project file corrected by hand, or damaged: refused where it is read, with its place,
    # rather than accepted and fatal to the editor (Qt counts in 32 bits).
    with pytest.raises(SerializationError) as refused:
        from_jsonable(Project, _mutated(sample_project, mutate))
    assert refused.value.path == expected_path
    assert said in str(refused.value)


@dataclass
class _WithNumber:
    number: int = 0


def test_the_largest_exact_integer_of_json_is_still_read() -> None:
    assert from_jsonable(_WithNumber, {"number": 2**53}).number == 2**53
    assert from_jsonable(_WithNumber, {"number": -(2**53)}).number == -(2**53)
    with pytest.raises(SerializationError, match="nombre démesuré"):
        from_jsonable(_WithNumber, {"number": 2**53 + 1})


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
    assert loaded == sample and isinstance(loaded.values, tuple)  # a tuple, not a list


def test_tuple_errors_name_the_faulty_item() -> None:
    with pytest.raises(SerializationError, match=r"values\[1\]"):
        from_jsonable(_WithTuples, {"values": [1, "x"]})
    with pytest.raises(SerializationError, match="liste attendue"):
        from_jsonable(_WithTuples, {"values": 5})


def test_heterogeneous_tuples_are_a_programming_error() -> None:
    with pytest.raises(TypeError, match="Unsupported annotation"):
        from_jsonable(tuple[int, str], [1, "a"])


def with_average(project: Project, average: FrameRate | None) -> None:
    video = VideoStreamInfo(frame_rate=FrameRate(600), average_frame_rate=average)
    project.titles[0].media = MediaInfo(path=Path("film.mp4"), video=video)


@pytest.mark.parametrize("average", [FrameRate(271800, 7199), FrameRate(30), None])
def test_the_average_rate_of_a_video_is_written_and_read_back(
    sample_project: Project, average: FrameRate | None
) -> None:
    with_average(sample_project, average)
    written = to_jsonable(sample_project)["titles"][0]["media"]["video"]
    assert written["frame_rate"] == {"numerator": 600, "denominator": 1}
    assert written["average_frame_rate"] == (
        None
        if average is None
        else {"numerator": average.numerator, "denominator": average.denominator}
    )
    loaded = roundtrip(sample_project).titles[0].media
    assert loaded is not None and loaded.video is not None
    assert loaded.video.average_frame_rate == average


def test_an_analysis_kept_before_the_average_rate_loads_without_it(sample_project: Project) -> None:
    """What a file saved by release 1.1 holds: a rate, and no average (schema 5 adds it)."""
    with_average(sample_project, FrameRate(30))
    data = to_jsonable(sample_project)
    del data["titles"][0]["media"]["video"]["average_frame_rate"]
    loaded: Project = from_jsonable(Project, data)
    old = loaded.titles[0].media
    assert old is not None and old.video is not None
    assert old.video.frame_rate == FrameRate(600) and old.video.average_frame_rate is None


@pytest.mark.parametrize(
    ("numerator", "denominator"), [(1, 2**53), (1, 10**6), (2**53, 1), (10**7, 1)]
)
def test_a_rate_that_is_none_is_refused_where_it_is(
    sample_project: Project, numerator: int, denominator: int
) -> None:
    sample_project.disc.frame_rate = FPS_25
    data = to_jsonable(sample_project)
    data["disc"]["frame_rate"] = {"numerator": numerator, "denominator": denominator}
    with pytest.raises(SerializationError, match=r"entre 0\.001 et 1000000") as refused:
        from_jsonable(Project, data)
    assert refused.value.path == "disc.frame_rate"
