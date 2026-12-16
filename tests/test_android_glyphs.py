"""The tablet interface of the Android application has the colors and the icons of the window of
2.0: ``Theme.kt`` (``BD_DARK`` and ``BD_LIGHT``) and ``Glyphs.kt`` are copies of
``gui/design/tokens.py`` and of ``gui/design/icons.py``, and these tests keep them so.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.gui.design import icons, tokens

ROOT = Path(__file__).resolve().parents[1]
KOTLIN = ROOT / "android" / "app" / "src" / "main" / "kotlin" / "fr" / "pprriieeuurr" / "bdstyler"

#: What ``GlyphIcon.kt`` reads of an SVG drawing. ``stroke`` is allowed although it is not read:
#: the drawings of the desktop carry it, and the color of an icon is the one the code gives it.
ELEMENTS = {"path", "rect", "circle"}
ATTRIBUTES = {
    "d", "x", "y", "width", "height", "rx", "cx", "cy", "r",
    "fill", "stroke", "stroke-width", "stroke-dasharray",
}  # fmt: skip
#: How the Kotlin code names an icon: ``GlyphIcon("name", …)``, ``glyph("name")``,
#: ``icon = "name"``.
USES = re.compile(r'(?:\bGlyphIcon\(\s*|\bglyph\(\s*|\bicon = )"([a-z0-9_]+)"')


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bdstyler_android_glyphs", ROOT / "tools" / "android_glyphs.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


tool = load_tool()


def camel(name: str) -> str:
    return re.sub(r"_(\w)", lambda found: found.group(1).upper(), name)


def kotlin(name: str) -> str:
    return (KOTLIN / name).read_text(encoding="utf-8")


def palette(source: str, name: str) -> tuple[bool, dict[str, str]]:
    """The ``dark`` flag and the colors (name: ``RRGGBB``) of ``val name = BdPalette(…)``."""
    start = source.index(f"val {name} = BdPalette(")
    block = source[start : source.index("\n)", start)]
    flag = re.search(r"\bdark = (true|false)", block)
    assert flag is not None, name
    return flag.group(1) == "true", dict(re.findall(r"(\w+) = Color\(0xFF([0-9A-F]{6})\)", block))


def test_the_colors_of_the_tablet_are_those_of_the_window() -> None:
    source = kotlin("Theme.kt")
    for name, theme in (("BD_DARK", tokens.DARK), ("BD_LIGHT", tokens.LIGHT)):
        dark, found = palette(source, name)
        expected = {
            camel(field.name): getattr(theme, field.name).removeprefix("#").upper()
            for field in dataclasses.fields(tokens.Theme)
            if field.name != "dark"  # the one field that is no color
        }
        assert dark is theme.dark, name
        assert found == expected, name


def test_the_palette_of_the_tablet_has_a_field_for_each_color_of_the_window() -> None:
    source = kotlin("Theme.kt")
    block = source[source.index("class BdPalette(") : source.index("val BD_DARK")]
    fields = re.findall(r"^\s+val (\w+): (\w+),", block, re.MULTILINE)
    assert [name for name, kind in fields if kind == "Color"] == [
        camel(field.name) for field in dataclasses.fields(tokens.Theme) if field.name != "dark"
    ]
    assert ("dark", "Boolean") in fields


def test_the_icons_of_the_tablet_are_those_of_the_window() -> None:
    assert (KOTLIN / "Glyphs.kt").read_text(encoding="utf-8") == tool.render(), (
        "Glyphs.kt is out of date: run 'python tools/android_glyphs.py write'"
    )
    assert tool.main(["check"]) == 0


def test_every_icon_of_the_tablet_is_drawn_with_what_the_kotlin_code_reads() -> None:
    for name in tool.NAMES:
        drawing = icons.ICONS[name]
        assert set(re.findall(r"<(\w+)", drawing)) <= ELEMENTS, name
        assert set(re.findall(r'([\w-]+)="', drawing)) <= ATTRIBUTES, name
        # Each element is a tag that closes itself, as GlyphIcon.kt expects.
        tags = re.findall(r"<\w+", drawing)
        closed = re.findall(r"<(?:path|rect|circle)\s+[^>]*?/>", drawing)
        assert len(tags) == len(closed), name


def test_every_icon_the_kotlin_code_asks_for_is_in_the_file_of_the_drawings() -> None:
    drawn = set(re.findall(r'^\s+"(\w+)" to """', kotlin("Glyphs.kt"), re.MULTILINE))
    assert drawn == set(tool.NAMES)
    used = {
        (path.name, name)
        for path in KOTLIN.glob("*.kt")
        if path.name != "Glyphs.kt"
        for name in USES.findall(path.read_text(encoding="utf-8"))
    }
    assert not {(file, name) for file, name in used if name not in drawn}


def test_the_dots_of_the_layer_icons_are_those_of_the_window() -> None:
    """``LayerGlyphs.kt`` paints by hand the eye, the padlock and the kinds of layer that
    ``gui/layer_glyphs.py`` paints: the same circles, at the same places."""
    painter = (ROOT / "src" / "bdstyler" / "gui" / "layer_glyphs.py").read_text(encoding="utf-8")
    desktop = {
        (float(x), float(y), float(radius))
        for x, y, radius in re.findall(
            r"drawEllipse\(QPointF\((-?[\d.]+), (-?[\d.]+)\), ([\d.]+), \3\)", painter
        )
    }
    source = kotlin("LayerGlyphs.kt")
    dots = re.findall(
        r"dot\(color, pen, ([\d.]+)f, (?:Offset\((-?[\d.]+)f, (-?[\d.]+)f\)|Offset\.Zero)\)", source
    )
    outlines = re.findall(r"drawCircle\(color, ([\d.]+)f, Offset\.Zero, style = pen\)", source)
    android = {(float(x or 0), float(y or 0), float(radius)) for radius, x, y in dots}
    android |= {(0.0, 0.0, float(radius)) for radius in outlines}
    assert len(desktop) == 4
    assert android == desktop


def computed_icons(monkeypatch: pytest.MonkeyPatch) -> set[str]:
    """The icons that the Kotlin code names without spelling them out: the toolbar draws an order
    as its key, the commands draw an alignment as ``align_`` and its key (``alignmentIcon`` of
    ``TabletEditor.kt``), the sidebar a chevron and the status bar a state."""
    monkeypatch.syspath_prepend(str(ROOT / "android" / "app" / "src" / "main" / "python"))
    from bdstyler_android import editor

    assert 'private fun alignmentIcon(key: String) = "align_$key"' in kotlin("TabletEditor.kt")
    assert 'GlyphIcon(if (open) "chevron_down" else "chevron_right"' in kotlin("TabletSidebar.kt")
    states = set(re.findall(r'->\s*"(state_\w+)"', kotlin("TabletBars.kt")))
    assert states == {"state_normal", "state_selected", "state_activated"}
    return (
        {f"align_{key}" for key in editor._alignment_names()}
        | set(editor._order_names())
        | {"chevron_down", "chevron_right"}
        | states
    )


def test_the_icons_made_from_a_key_are_in_the_file_of_the_drawings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert computed_icons(monkeypatch) <= set(tool.NAMES)


def test_every_icon_of_the_file_of_the_drawings_is_used_by_the_kotlin_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No drawing is carried for nothing: each name is asked for, or made from a key."""
    sources = "\n".join(
        path.read_text(encoding="utf-8") for path in KOTLIN.glob("*.kt") if path.name != "Glyphs.kt"
    )
    asked = set(USES.findall(sources))
    unused = set(tool.NAMES) - asked - computed_icons(monkeypatch)
    assert not unused, f"icons that nothing draws, to drop from tools/android_glyphs.py: {unused}"
    assert len(asked) > 30  # the scan finds the icons at all
