"""What a menu of a DVDStyler project shows, drawn as the elements of a BDStyler menu (part of
:mod:`bdstyler.core.dvdstyler_import`).

A menu of DVDStyler is an SVG: its background (a color, a picture or a video), then symbols that
``use`` elements place on it, those of the ``objects`` (texts, pictures, shapes) and those of the
``buttons``. Its plane is that of a DVD seen on the screen, such as 720 x 540 (4:3) or 720 x 405
(16:9): it is scaled to the 1920 x 1080 plane of BDStyler, a 4:3 menu in the middle of the frame,
1440 pixels wide. The button templates of DVDStyler draw shapes that BDStyler has no equivalent
of: their text, their picture, a box behind them and their colors are kept.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Final
from xml.etree import ElementTree

from bdstyler.core.dvdstyler_format import (
    IMAGE_SUFFIXES,
    VIDEO_SUFFIXES,
    Placement,
    Style,
    href,
    integer,
    is_file,
    length,
    parse_color,
    parse_time,
    placed,
)
from bdstyler.core.thumbnail_area import estimated_width
from bdstyler.i18n import tr
from bdstyler.models import (
    Background,
    BackgroundKind,
    Button,
    ButtonStyle,
    FitMode,
    FontStyle,
    ImageElement,
    Menu,
    Rect,
    ShapeElement,
    ShapeKind,
    StateStyle,
    TextAlign,
    TextElement,
)
from bdstyler.models.base import (
    COORDINATE_LIMIT,
    FONT_SIZE_LIMIT,
    OUTLINE_LIMIT,
    SHADOW_OFFSET_LIMIT,
    STROKE_LIMIT,
)
from bdstyler.models.geometry import clamped_rect

__all__ = ["MAX_BUTTONS", "Canvas", "DrawnButton", "MenuDrawer", "canvas_of"]

_FRAME: Final = Rect(0, 0, 1920, 1080)
#: The width that a 4:3 menu takes, in the middle of the frame.
_FOUR_THREE_WIDTH: Final = 1440
_BLACK: Final = "#000000FF"
_WHITE: Final = "#FFFFFFFF"
_NONE: Final = "#00000000"
#: The highlight of a selected button that the DVD showed in no way that BDStyler reproduces.
_HIGHLIGHT: Final = "#FBBF24FF"
_LINE_HEIGHT: Final = 1.35
#: The size of the letters of DVDStyler, in the units of its menus.
_DEFAULT_FONT_SIZE: Final = 26
#: The share of a button that the picture of its video takes (``core.thumbnail_area``).
_PICTURE_SHARE: Final = 0.62

#: What a menu may hold at most: far beyond what a DVD can (36 buttons).
MAX_BUTTONS: Final = 255
_MAX_OBJECTS: Final = 500
_MAX_TEXT: Final = 2000
_MAX_NAME: Final = 200
#: The elements that reading the drawings of a project may walk, and the texts, pictures and
#: shapes of one drawing: far beyond what DVDStyler draws, they keep a file made to repeat its
#: drawings from holding the program.
_MAX_VISITS: Final = 500_000
_MAX_PARTS: Final = 32

#: The aspect of a menu as DVDStyler writes it (1: 4:3, 2: 16:9) and as dvdauthor does.
_WIDE: Final = {"1": False, "4:3": False, "2": True, "16:9": True}
_GENERIC_FONTS: Final = {
    "sans": "Arial",
    "sans-serif": "Arial",
    "serif": "Times New Roman",
    "monospace": "Courier New",
}
#: The words of the name of a button template that draws an arrow without a text, and its sign.
_ARROWS: Final = (
    (("prev", "back", "left"), "\u25c4"),
    (("next", "forw", "right"), "\u25ba"),
    (("home", "menu"), "\u2302"),
    (("up",), "\u25b2"),
    (("down",), "\u25bc"),
)


@dataclass(frozen=True, slots=True)
class Canvas:
    """The plane of a menu of DVDStyler, and its place in the frame of BDStyler."""

    width: float
    height: float
    wide: bool

    @property
    def left(self) -> int:
        return 0 if self.wide else (_FRAME.width - _FOUR_THREE_WIDTH) // 2

    @property
    def span(self) -> int:
        return _FRAME.width if self.wide else _FOUR_THREE_WIDTH

    @property
    def area(self) -> Rect:
        return Rect(self.left, 0, self.span, _FRAME.height)

    @property
    def sx(self) -> float:
        return self.span / self.width

    @property
    def sy(self) -> float:
        return _FRAME.height / self.height

    def x(self, value: float) -> float:
        return self.left + value * self.sx

    def rect(self, x: float, y: float, width: float, height: float) -> Rect:
        return clamped_rect(
            round(self.x(x)),
            round(y * self.sy),
            round(width * self.sx),
            round(height * self.sy),
        )


def canvas_of(element: ElementTree.Element, aspects: Iterable[str | None], system: str) -> Canvas:
    """The plane of the ``<menu>`` ``element``. ``aspects``: what the project says of its aspect
    beyond the menu itself; ``system``: "pal" or "ntsc", for a menu without an SVG (old format).
    """
    svg = element.find("svg")
    width = height = 0.0
    if svg is not None:
        box = (svg.get("viewBox") or "").replace(",", " ").split()
        viewed = [length(each, 0, 0) for each in box] if len(box) == 4 else [0.0, 0.0, 0.0, 0.0]
        width = length(svg.get("width"), viewed[2], viewed[2])
        height = length(svg.get("height"), viewed[3], viewed[3])
    # a DVD picture, in its own pixels, for none or one too small to be scaled to the frame
    if width < 1 or height < 1:
        width, height = 720.0, 480.0 if system == "ntsc" else 576.0
    for aspect in (element.get("aspectRatio"), *aspects):
        wide = _WIDE.get((aspect or "").strip())
        if wide is not None:
            return Canvas(width, height, wide)
    return Canvas(width, height, width / height > 1.55)


@dataclass(frozen=True, slots=True)
class DrawnButton:
    """A ``<button>`` of a menu, and what was made of it; ``button`` is ``None`` when it was left
    out. They are listed in the order of the DVD, which numbers them.
    """

    element: ElementTree.Element
    button: Button | None
    #: Its label is "<title>": the name of the video that it plays.
    names_title: bool = False


@dataclass(slots=True)
class _Part:
    element: ElementTree.Element
    style: Style


@dataclass(slots=True)
class _Symbol:
    """What the symbol of a text, a picture, a shape or a button draws."""

    texts: list[_Part] = field(default_factory=list)
    pictures: list[_Part] = field(default_factory=list)
    boxes: list[_Part] = field(default_factory=list)
    shadow: _Part | None = None
    #: Paths and lines, which are not reproduced.
    drawings: bool = False
    #: Too much to read: the rest is left out.
    cut: bool = False


@dataclass(slots=True)
class _Budget:
    """What is left of the elements that may be walked."""

    left: int = field(default_factory=lambda: _MAX_VISITS)

    def take(self) -> bool:
        self.left -= 1
        return self.left >= 0


_Uses = dict[str, tuple[ElementTree.Element, Style]]


class MenuDrawer:
    """Draws the menus of a project: ``note`` lists what is not converted; ``find_file`` gives
    the file of a picture or a video that the project names, noting what it cannot take;
    ``thumbnails`` are the titles made of the video files, by their path.
    """

    def __init__(
        self,
        disc_name: str,
        *,
        note: Callable[[str], None],
        find_file: Callable[[str, str], Path | None],
        thumbnails: Mapping[Path, str],
    ) -> None:
        self.disc_name = disc_name
        self.note = note
        self.find_file = find_file
        self.thumbnails = thumbnails
        self.budget = _Budget()

    def draw(self, menu: Menu, element: ElementTree.Element, canvas: Canvas) -> list[DrawnButton]:
        """Draws the ``<menu>`` ``element`` into ``menu`` (its background and its elements);
        returns its buttons, which have neither actions nor arrows yet.
        """
        if not canvas.wide:
            self.note(
                tr(
                    "Menus 4:3 : leur contenu est placé au centre de l'image 16:9, entre deux "
                    "bandes noires."
                )
            )
        svg = element.find("svg")
        if svg is None:
            self.note(
                tr("Ancien format de DVDStyler : la disposition des menus est approximative.")
            )
            buttons = self._old(menu, element, canvas)
        else:
            buttons = self._svg(menu, element, svg, canvas)
        self._extras(menu.name, element)
        _grow_pictures([each.button for each in buttons if each.button is not None])
        return buttons

    def _extras(self, name: str, element: ElementTree.Element) -> None:
        """Notes what a menu does besides what it shows."""
        if (element.get("rememberLastButton") or "") not in ("", "0", "false"):
            self.note(
                tr(
                    "Le retour sur le dernier bouton choisi n'est pas repris : un menu s'ouvre "
                    "sur son bouton par défaut."
                )
            )
        if element.find("action") is not None:
            self.note(
                tr("« {menu} » : les actions propres au menu ne sont pas reprises.").format(
                    menu=name
                )
            )
        if any(element.iter("animate")) or any(element.iter("animateTransform")):
            self.note(tr("Les animations des menus ne sont pas reprises."))
        times = (parse_time(element.get(each) or "0") for each in ("startTime", "endTime"))
        if any((time or 0) > 0 for time in times):
            self.note(
                tr("« {menu} » : la coupe de la vidéo du menu n'est pas reprise.").format(menu=name)
            )

    # -- SVG -----------------------------------------------------------------
    def _svg(
        self,
        menu: Menu,
        element: ElementTree.Element,
        svg: ElementTree.Element,
        canvas: Canvas,
    ) -> list[DrawnButton]:
        ids = {each.get("id", ""): each for each in svg.iter() if each.get("id")}
        self._background(menu, svg, canvas)
        object_uses, button_uses = _uses(svg)
        for each in element.findall("object"):
            if each.get("id") not in object_uses:
                self.note(
                    tr("« {menu} » : l'objet « {name} » sans position n'est pas repris.").format(
                        menu=menu.name, name=each.get("id", "")
                    )
                )
        if len(object_uses) > _MAX_OBJECTS:
            self.note(
                tr("« {menu} » : trop d'objets, les derniers sont ignorés.").format(menu=menu.name)
            )
        for ident, (use, style) in list(object_uses.items())[:_MAX_OBJECTS]:
            self._object(menu, ident, use, style, canvas, ids)
        buttons: list[DrawnButton] = []
        for each in self._buttons_of(menu, element):
            ident = each.get("id", "")
            found = button_uses.get(ident) or object_uses.get(ident)
            if found is None:
                self.note(
                    tr("« {menu} » : le bouton « {name} » sans position n'est pas repris.").format(
                        menu=menu.name, name=ident
                    )
                )
                buttons.append(DrawnButton(each, None))
                continue
            buttons.append(self._button(menu, each, *found, canvas, ids))
        return buttons

    def _buttons_of(self, menu: Menu, element: ElementTree.Element) -> list[ElementTree.Element]:
        buttons = element.findall("button")
        if len(buttons) > MAX_BUTTONS:
            self.note(
                tr("« {menu} » : seuls les {limit} premiers boutons sont repris.").format(
                    menu=menu.name, limit=MAX_BUTTONS
                )
            )
        return buttons[:MAX_BUTTONS]

    def _background(self, menu: Menu, svg: ElementTree.Element, canvas: Canvas) -> None:
        color = _BLACK
        picture: ElementTree.Element | None = None
        for child in svg:
            if child.tag == "rect" and child.get("id") == "backgroundColour":
                paint = Style().of(child).paint("fill", "black")
                color = _hex(paint) if paint is not None else color
            elif child.tag in ("image", "video") and child.get("id") == "background":
                picture = child
        color = color[:7] + "FF"  # the background of a menu is opaque
        menu.background = Background(color=color if canvas.wide else _BLACK)
        path, fit, moment = None, FitMode.CONTAIN, None
        if picture is not None:
            text, moment = _fragment(href(picture))
            path = self.find_file(text, menu.name)
            fit = _fit(picture)
        video = (
            path is not None
            and picture is not None
            and (picture.tag == "video" or path.suffix.lower() in VIDEO_SUFFIXES)
        )
        if not canvas.wide and color != _BLACK and not video:
            # the color of a 4:3 menu fills its 4:3 area, between the two black bands
            menu.elements.append(
                ShapeElement(name=tr("Fond (4:3)"), rect=canvas.area, fill=color, locked=True)
            )
        if picture is None or path is None:
            return
        if video:
            if moment is not None:
                self.note(
                    tr(
                        "« {menu} » : le fond montrait une image d'une vidéo ; BDStyler joue la "
                        "vidéo en boucle."
                    ).format(menu=menu.name)
                )
            menu.background = Background(
                kind=BackgroundKind.VIDEO,
                color=menu.background.color,
                video_path=path,
                fit=fit if canvas.wide else FitMode.CONTAIN,
            )
            return
        x = length(picture.get("x"), canvas.width, 0)
        y = length(picture.get("y"), canvas.height, 0)
        width = length(picture.get("width"), canvas.width, canvas.width)
        height = length(picture.get("height"), canvas.height, canvas.height)
        full = (
            x <= 1 and y <= 1 and x + width >= canvas.width - 1 and y + height >= canvas.height - 1
        )
        if canvas.wide and full:
            menu.background = Background(
                kind=BackgroundKind.IMAGE, color=menu.background.color, image_path=path, fit=fit
            )
            return
        rect = canvas.area if full else canvas.rect(x, y, width, height)
        menu.elements.append(
            ImageElement(
                name=tr("Image de fond"), rect=_inside(rect), path=path, fit=fit, locked=True
            )
        )

    def _object(
        self,
        menu: Menu,
        ident: str,
        use: ElementTree.Element,
        style: Style,
        canvas: Canvas,
        ids: Mapping[str, ElementTree.Element],
    ) -> None:
        where = tr("« {menu} », objet « {name} »").format(menu=menu.name, name=ident)
        symbol, box, hidden = self._symbol(use, style, canvas, ids, where)
        if symbol is None:
            return
        added: list[ShapeElement | ImageElement | TextElement] = []
        if not symbol.pictures:  # a picture covers the boxes drawn under it
            added.extend(
                shape
                for part in symbol.boxes
                if (shape := self._shape(part, box, canvas, ids, where)) is not None
            )
        for part in symbol.pictures:
            if (image := self._image(part, box, canvas, where)) is not None:
                added.append(image)
        for part in symbol.texts:
            if (text := self._text(part, box, canvas, symbol.shadow)) is not None:
                added.append(text)
        if box.angle and any(not isinstance(each, ShapeElement) for each in added):
            self.note(tr("{where} : la rotation n'est pas reprise.").format(where=where))
        if symbol.drawings:
            self.note(tr("{where} : les dessins SVG ne sont pas repris.").format(where=where))
        elif not added:
            self.note(tr("{where} : rien à reprendre.").format(where=where))
        for each in added:
            each.visible = not hidden
        menu.elements.extend(added)

    def _symbol(
        self,
        use: ElementTree.Element,
        style: Style,
        canvas: Canvas,
        ids: Mapping[str, ElementTree.Element],
        where: str,
    ) -> tuple[_Symbol | None, Placement, bool]:
        """What ``use`` shows (``None``: nothing found), where it is, in the units of the menu,
        and whether it is hidden.
        """
        box = placed(
            length(use.get("x"), canvas.width, 0),
            length(use.get("y"), canvas.height, 0),
            length(use.get("width"), canvas.width, 100),
            length(use.get("height"), canvas.height, 40),
            use.get("transform") or "",
        )
        if box.partial:
            self.note(
                tr("{where} : sa mise à l'échelle ou son inclinaison n'est pas reprise.").format(
                    where=where
                )
            )
        style = style.of(use)
        target = ids.get(href(use).removeprefix("#"))
        if target is None:
            self.note(tr("{where} : dessin introuvable, non repris.").format(where=where))
            return None, box, style.hidden
        if self.budget.left < 0:
            self.note(
                tr("Les dessins du projet sont trop complexes : les suivants ne sont pas repris.")
            )
            return None, box, style.hidden
        symbol = _read_symbol(target, ids, style, self.budget)
        if symbol.cut:
            self.note(
                tr("{where} : dessin trop complexe, repris en partie seulement.").format(
                    where=where
                )
            )
        return symbol, box, style.hidden

    def _text(
        self, part: _Part, box: Placement, canvas: Canvas, shadow: _Part | None
    ) -> TextElement | None:
        lines = _lines(part.element, self.budget)
        if not lines:
            return None
        # DVDStyler keeps its variables in the saved text
        lines = [
            line.replace("$DiscTitle", self.disc_name).replace("<title>", self.disc_name)
            for line in lines
        ]
        font = _font(part.style, canvas.sy)
        anchor = part.style.get("text-anchor", "start")
        align = {"middle": TextAlign.CENTER, "end": TextAlign.RIGHT}.get(anchor, TextAlign.LEFT)
        paint = part.style.paint("fill", "black")
        element = TextElement(
            rect=_text_rect(part, box, canvas, lines, font, align),
            text="\n".join(lines),
            font=font,
            color=_hex(paint) if paint is not None else _NONE,
            align=align,
        )
        stroke = part.style.paint("stroke")
        if stroke is not None and stroke[3]:
            width = length(part.style.get("stroke-width"), box.width, 1) * canvas.sy / 2
            element.outline_color = _hex(stroke)
            element.outline_width = min(max(round(width), 1), OUTLINE_LIMIT)
        if shadow is not None:
            _add_shadow(element, shadow, canvas)
        return element

    def _image(
        self, part: _Part, box: Placement, canvas: Canvas, where: str
    ) -> ImageElement | None:
        text, moment = _fragment(href(part.element))
        path = self.find_file(text, where)
        if path is None:
            return None
        video = part.element.tag == "video" or path.suffix.lower() in VIDEO_SUFFIXES
        if video or moment is not None:
            self.note(
                tr("{where} : une image de vidéo hors d'un bouton n'est pas reprise.").format(
                    where=where
                )
            )
            return None
        return ImageElement(
            rect=_inside(canvas.rect(*_sub_box(part.element, box))),
            path=path,
            fit=_fit(part.element),
            opacity=min(max(round(part.style.opacity * 100), 0), 100),
        )

    def _shape(
        self,
        part: _Part,
        box: Placement,
        canvas: Canvas,
        ids: Mapping[str, ElementTree.Element],
        where: str,
    ) -> ShapeElement | None:
        """The shape of a rectangle, an ellipse or a circle; ``None`` when nothing of it shows."""
        inner = _sub_box(part.element, box)
        if inner[2] <= 0 or inner[3] <= 0:
            return None
        fill = self._fill(part, ids, where)
        stroke = part.style.paint("stroke")
        width = 0
        if stroke is not None and stroke[3]:
            scale = (canvas.sx + canvas.sy) / 2
            width = round(max(length(part.style.get("stroke-width"), box.width, 1), 0) * scale)
        if (fill is None or not fill[3]) and not width:
            return None
        ellipse = part.element.tag != "rect"
        radius = 0 if ellipse else length(part.element.get("rx"), inner[2], 0) * canvas.sx
        shape = ShapeElement(
            rect=canvas.rect(*inner),
            shape=ShapeKind.ELLIPSE if ellipse else ShapeKind.RECTANGLE,
            fill=_hex(fill) if fill is not None else _NONE,
            stroke_color=_hex(stroke) if stroke is not None and width else _NONE,
            stroke_width=min(width, STROKE_LIMIT),
            corner_radius=min(max(round(radius), 0), COORDINATE_LIMIT),
            rotation=round(box.angle) % 360,
        )
        if not shape.in_frame(shape.rect, _FRAME):
            self.note(tr("{where} : hors de l'image, non repris.").format(where=where))
            return None
        return shape

    def _fill(
        self, part: _Part, ids: Mapping[str, ElementTree.Element], where: str
    ) -> tuple[int, int, int, int] | None:
        """The color inside a shape: a gradient gives its first color."""
        written = part.style.get("fill", "black")
        if not written.startswith("url("):
            return part.style.paint("fill", "black")
        target = written[len("url(") :].split(")")[0].strip("'\" ").removeprefix("#")
        gradient = ids.get(target)
        stops = gradient.findall("stop") if gradient is not None else []
        if not stops:
            self.note(tr("{where} : remplissage non repris.").format(where=where))
            return None
        self.note(
            tr("{where} : le dégradé est remplacé par sa première couleur.").format(where=where)
        )
        style = part.style.of(stops[0])
        return parse_color(stops[0].get("stop-color") or style.get("stop-color") or "black")

    # -- buttons -------------------------------------------------------------
    def _button(
        self,
        menu: Menu,
        element: ElementTree.Element,
        use: ElementTree.Element,
        style: Style,
        canvas: Canvas,
        ids: Mapping[str, ElementTree.Element],
    ) -> DrawnButton:
        ident = element.get("id", "")
        where = tr("« {menu} », bouton « {name} »").format(menu=menu.name, name=ident)
        symbol, box, hidden = self._symbol(use, style, canvas, ids, where)
        symbol = symbol or _Symbol()
        self.note(
            tr(
                "Les boutons gardent leur texte, leur image et leurs couleurs ; leur "
                "surlignage (soulignement, cadre) devient une bordure ou un changement de couleur."
            )
        )
        lines = [line for part in symbol.texts for line in _lines(part.element, self.budget)]
        text = "\n".join(lines)[:_MAX_TEXT].replace("$DiscTitle", self.disc_name)
        font = _font(symbol.texts[0].style, canvas.sy) if symbol.texts else FontStyle(size=40)
        paint = symbol.texts[0].style.paint("fill", "black") if symbol.texts else None
        look, boxed = self._button_look(
            symbol, element, box, canvas, ids, _hex(paint) if paint else _WHITE, where
        )
        button = Button(
            rect=_inside(canvas.rect(box.x, box.y, box.width, box.height)),
            label=text,
            font=font,
            style=look,
            visible=not hidden,
        )
        if symbol.pictures:
            self._button_picture(button, symbol.pictures[0], where)
        if not (button.label or button.thumbnail_title_id or look.image_path or boxed):
            filename = (element.findtext("filename") or "").lower()
            button.label = next(
                (sign for words, sign in _ARROWS if any(word in filename for word in words)), ""
            )
            if not button.label:
                button.name = ident[:_MAX_NAME]
        if button.label and button.thumbnail_title_id is None:
            button.rect = _fitted(button.rect, button.label, font, look.selected.border_width)
        if box.angle:
            self.note(tr("{where} : la rotation n'est pas reprise.").format(where=where))
        if (element.get("autoExecute") or "").lower() in ("1", "true", "yes"):
            self.note(
                tr("{where} : l'activation automatique n'est pas reprise.").format(where=where)
            )
        menu.elements.append(button)
        return DrawnButton(element, button, "<title>" in text)

    def _button_look(
        self,
        symbol: _Symbol,
        element: ElementTree.Element,
        box: Placement,
        canvas: Canvas,
        ids: Mapping[str, ElementTree.Element],
        text_color: str,
        where: str,
    ) -> tuple[ButtonStyle, bool]:
        """The three states of a button, and whether a box is drawn behind it. DVDStyler's
        ``highlighted`` is the selected state of a Blu-ray button, its ``selected`` the
        activated one.
        """
        normal = StateStyle(text_color=text_color)
        shape, radius = ShapeKind.RECTANGLE, 12
        background: ShapeElement | None = None
        if not symbol.pictures:
            drawn = (self._shape(part, box, canvas, ids, where) for part in symbol.boxes)
            background = next((each for each in drawn if each is not None), None)
        if background is not None:
            normal.fill = background.fill
            normal.border_color = background.stroke_color if background.stroke_width else _WHITE
            normal.border_width = background.stroke_width
            shape, radius = background.shape, background.corner_radius
        selected, activated = replace(normal), replace(normal)
        for parameter in element.findall("parameter"):
            name = (parameter.get("name") or "").lower()
            of_text = "text" in name and "stroke" not in name
            of_box = "fill" in name and background is not None
            for state, attribute in (
                (normal, "normal"),
                (selected, "highlighted"),
                (activated, "selected"),
            ):
                color = parse_color(parameter.get(attribute))
                if color is None:
                    continue
                if of_text:
                    state.text_color = _hex(color)
                elif of_box:
                    state.fill = _hex(color)
                elif state is not normal:  # a highlight of another drawing: a border
                    state.border_color = _hex(color)
                    state.border_width = max(state.border_width, 4)
        if selected == normal:  # the remote control must show which button it is on
            selected.border_color, selected.border_width = _HIGHLIGHT, 4
        if activated == normal:
            activated = replace(selected)
        style = ButtonStyle(
            normal=normal,
            selected=selected,
            activated=activated,
            shape=shape,
            corner_radius=radius,
        )
        return style, background is not None

    def _button_picture(self, button: Button, part: _Part, where: str) -> None:
        """The picture of a button: that of the video of a title, or a picture."""
        element = part.element
        text, moment = _fragment(href(element))
        path = self.find_file(text, where)
        if path is None:
            return
        clip = parse_time(element.get("clip-begin") or "")
        title = self.thumbnails.get(path)
        if title is not None:
            button.thumbnail_title_id = title
            button.thumbnail_time_ms = clip if clip is not None else moment or 0
        elif element.tag == "video" or path.suffix.lower() in VIDEO_SUFFIXES:
            self.note(
                tr(
                    "{where} : l'image d'une vidéo qui n'est pas un titre du projet n'est pas "
                    "reprise."
                ).format(where=where)
            )
        else:
            button.style.image_path = path
            button.style.image_fit = _fit(element)

    # -- the old format ------------------------------------------------------
    def _old(self, menu: Menu, element: ElementTree.Element, canvas: Canvas) -> list[DrawnButton]:
        """A menu of DVDStyler 1.x, without an SVG: its background and the texts of its
        buttons.
        """
        color = parse_color(element.get("bgColour"))
        menu.background = Background(color=_hex(color) if color is not None else _BLACK)
        written = element.get("bgFile") or ""
        path = self.find_file(written, menu.name) if written.strip() else None
        if path is not None:
            suffix = path.suffix.lower()
            video = suffix in VIDEO_SUFFIXES or (suffix not in IMAGE_SUFFIXES and is_file(path))
            menu.background = Background(
                kind=BackgroundKind.VIDEO if video else BackgroundKind.IMAGE,
                color=menu.background.color,
                video_path=path if video else None,
                image_path=None if video else path,
                fit=FitMode.CONTAIN,
            )
        buttons: list[DrawnButton] = []
        for each in self._buttons_of(menu, element):
            text = (each.findtext("text") or each.findtext("label") or "").strip()[:_MAX_TEXT]
            font = FontStyle(size=min(max(round(_DEFAULT_FONT_SIZE * canvas.sy), 1), 200))
            x = length(each.get("x"), canvas.width, canvas.width / 2 - 100)
            y = length(each.get("y"), canvas.height, 100.0 + 50 * len(buttons))
            rect = _inside(canvas.rect(x, y, 200, 40))
            button = Button(rect=rect, label=text, font=font)
            if text:
                button.rect = _fitted(rect, text, font, button.style.selected.border_width)
            menu.elements.append(button)
            buttons.append(DrawnButton(each, button))
        return buttons


# --------------------------------------------------------------------------- #
# Reading the SVG
# --------------------------------------------------------------------------- #
def _uses(svg: ElementTree.Element) -> tuple[_Uses, _Uses]:
    """The objects and the buttons placed on a menu, by id, with the style they inherit: the
    ``use`` elements of the groups ``objects`` and ``buttons`` (every other ``use`` outside
    ``defs`` counts as an object).
    """
    objects: _Uses = {}
    buttons: _Uses = {}

    def collect(element: ElementTree.Element, style: Style, found: _Uses) -> None:
        for child in element:
            if child.tag == "defs":
                continue
            if child.tag == "use":
                found.setdefault(child.get("id", ""), (child, style))
                continue
            group = found
            if child.tag == "g" and child.get("id") in ("objects", "buttons"):
                group = objects if child.get("id") == "objects" else buttons
            collect(child, style.of(child), group)

    collect(svg, Style().of(svg), objects)
    return objects, buttons


def _read_symbol(
    symbol: ElementTree.Element,
    ids: Mapping[str, ElementTree.Element],
    style: Style,
    budget: _Budget,
) -> _Symbol:
    """What a symbol draws, with the style of each part."""
    found = _Symbol()

    def add(parts: list[_Part], element: ElementTree.Element, style: Style) -> None:
        if len(parts) < _MAX_PARTS:
            parts.append(_Part(element, style))
        else:
            found.cut = True

    def walk(element: ElementTree.Element, style: Style, references: int) -> None:
        if not budget.take():
            found.cut = True
            return
        style = style.of(element)
        if style.removed:
            return
        tag = element.tag
        if tag in ("a", "g", "svg", "switch", "symbol"):
            for child in element:
                walk(child, style, references)
        elif tag == "use":
            if element.get("id") == "shadow":
                if not style.hidden:
                    found.shadow = _Part(element, style)
            elif references < 3:
                target = ids.get(href(element).removeprefix("#"))
                if target is not None:
                    walk(target, style, references + 1)
        elif style.hidden:
            return
        elif tag == "text":
            add(found.texts, element, style)
        elif tag in ("image", "video"):
            add(found.pictures, element, style)
        elif tag in ("circle", "ellipse", "rect"):
            if element.get("id") != "underline":
                add(found.boxes, element, style)
        elif tag in ("line", "path", "polygon", "polyline"):
            found.drawings = True

    walk(symbol, style, 0)
    return found


def _lines(element: ElementTree.Element, budget: _Budget) -> list[str]:
    """The lines of a text: ``<tbreak/>`` breaks them, the line breaks of the file do not."""
    pieces: list[str] = []

    def walk(node: ElementTree.Element) -> None:
        if not budget.take():
            return
        if node.text:
            pieces.append(_flat(node.text))
        for child in node:
            if child.tag == "tbreak":
                pieces.append("\n")
            else:
                walk(child)
            if child.tail:
                pieces.append(_flat(child.tail))

    walk(element)
    lines = [line.strip() for line in "".join(pieces)[:_MAX_TEXT].split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def _flat(text: str) -> str:
    return text.replace("\r", " ").replace("\n", " ").replace("\t", " ")


def _font(style: Style, scale: float) -> FontStyle:
    size = length(style.get("font-size"), _DEFAULT_FONT_SIZE, _DEFAULT_FONT_SIZE)
    size = size if size > 0 else _DEFAULT_FONT_SIZE
    family = style.get("font-family").split(",")[0].strip().strip("'\"").strip()
    family = _GENERIC_FONTS.get(family.lower(), family) or "Arial"
    weight = style.get("font-weight").lower()
    return FontStyle(
        family=family[:_MAX_NAME],
        size=min(max(round(size * scale), 1), FONT_SIZE_LIMIT),
        bold=weight in ("bold", "bolder") or (integer(weight) or 0) >= 600,
        italic=style.get("font-style").lower() in ("italic", "oblique"),
    )


def _add_shadow(element: TextElement, shadow: _Part, canvas: Canvas) -> None:
    """The shadow of DVDStyler: a sharp copy of the text, a little aside."""
    element.shadow = True
    element.shadow_blur = 0
    dx = round(length(shadow.element.get("x"), 0, 2) * canvas.sx)
    dy = round(length(shadow.element.get("y"), 0, 2) * canvas.sy)
    element.shadow_dx = min(max(dx, -SHADOW_OFFSET_LIMIT), SHADOW_OFFSET_LIMIT)
    element.shadow_dy = min(max(dy, -SHADOW_OFFSET_LIMIT), SHADOW_OFFSET_LIMIT)
    if shadow.element.get("fill") or "fill" in (shadow.element.get("style") or ""):
        paint = shadow.style.paint("fill", "black")
        if paint is not None:
            element.shadow_color = _hex(paint)


# --------------------------------------------------------------------------- #
# Boxes
# --------------------------------------------------------------------------- #
def _text_rect(
    part: _Part,
    box: Placement,
    canvas: Canvas,
    lines: Sequence[str],
    font: FontStyle,
    align: TextAlign,
) -> Rect:
    """The box of a text of BDStyler: around the anchor of the SVG text, wider than the DVD box
    so that another font does not wrap a line, and centred on its height.
    """
    default = {TextAlign.CENTER: box.width / 2, TextAlign.RIGHT: box.width}.get(align, 0.0)
    anchor = canvas.x(box.x + length(part.element.get("x"), box.width, default))
    widest = max(estimated_width(line, font.size) for line in lines) * 1.1
    left_edge = canvas.x(box.x)
    right_edge = canvas.x(box.x + box.width)
    if align is TextAlign.CENTER:
        width = max((right_edge - left_edge) * 1.15, widest)
        left = anchor - width / 2
    elif align is TextAlign.RIGHT:
        width = max((anchor - left_edge) * 1.15, widest)
        left = anchor - width
    else:
        width = max((right_edge - anchor) * 1.15, widest)
        left = anchor
    height = len(lines) * font.size * _LINE_HEIGHT
    middle = (box.y + box.height / 2) * canvas.sy
    return _inside(
        clamped_rect(
            math.floor(left), math.floor(middle - height / 2), math.ceil(width), math.ceil(height)
        )
    )


def _fitted(rect: Rect, label: str, font: FontStyle, border: int) -> Rect:
    """``rect`` enlarged about its centre, when needed, to hold ``label`` in the letters of
    ``font`` inside the padding that a text button keeps within a ``border`` of that width:
    DVDStyler draws the box of a text button close around its letters. The estimate of the width
    of a text already errs on the large side.
    """
    lines = label.split("\n")
    padding = 2 * max(8, border + 4)
    needed_width = math.ceil(max(estimated_width(line, font.size) for line in lines)) + padding
    needed_height = math.ceil(len(lines) * font.size * _LINE_HEIGHT) + 8
    width, height = max(rect.width, needed_width), max(rect.height, needed_height)
    return _inside(
        clamped_rect(
            rect.x - (width - rect.width) // 2, rect.y - (height - rect.height) // 2, width, height
        )
    )


def _grow_pictures(buttons: Sequence[Button]) -> None:
    """A button of BDStyler keeps the room under the picture of a video for its label: one
    without a label is made higher, when nothing else is there, so that its picture is as high
    as the DVD showed it.
    """
    for button in buttons:
        if button.thumbnail_title_id is None or button.label:
            continue
        rect = button.rect
        height = math.ceil((rect.height - 8) / _PICTURE_SHARE) + 8
        grown = Rect(rect.x, rect.y, rect.width, max(height, 1))
        if _FRAME.contains(grown) and not any(
            other is not button and grown.intersects(other.rect) for other in buttons
        ):
            button.rect = grown


def _inside(rect: Rect) -> Rect:
    """Shrunk and moved into the frame, as a button, a text and a picture must be."""
    shrunk = Rect(rect.x, rect.y, min(rect.width, _FRAME.width), min(rect.height, _FRAME.height))
    return shrunk.clamped_into(_FRAME)


def _sub_box(element: ElementTree.Element, box: Placement) -> tuple[float, float, float, float]:
    """Where a rectangle, an ellipse, a circle or a picture of a symbol placed at ``box`` is:
    turned with it, about the centre of the symbol.
    """
    width, height = box.width, box.height
    if element.tag == "ellipse":
        cx = length(element.get("cx"), width, width / 2)
        cy = length(element.get("cy"), height, height / 2)
        rx = length(element.get("rx"), width, width / 2)
        ry = length(element.get("ry"), height, height / 2)
        x, y, w, h = cx - rx, cy - ry, 2 * rx, 2 * ry
    elif element.tag == "circle":
        cx = length(element.get("cx"), width, width / 2)
        cy = length(element.get("cy"), height, height / 2)
        radius = length(element.get("r"), min(width, height), min(width, height) / 2)
        x, y, w, h = cx - radius, cy - radius, 2 * radius, 2 * radius
    else:
        x = length(element.get("x"), width, 0)
        y = length(element.get("y"), height, 0)
        w = length(element.get("width"), width, width)
        h = length(element.get("height"), height, height)
    dx, dy = x + w / 2 - width / 2, y + h / 2 - height / 2
    turn = math.radians(box.angle)
    cx = box.x + width / 2 + dx * math.cos(turn) - dy * math.sin(turn)
    cy = box.y + height / 2 + dx * math.sin(turn) + dy * math.cos(turn)
    return cx - w / 2, cy - h / 2, w, h


# --------------------------------------------------------------------------- #
# Values
# --------------------------------------------------------------------------- #
def _hex(color: tuple[int, int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}{:02X}".format(*color)


def _fragment(written: str) -> tuple[str, int | None]:
    """A file and the instant after "#" (ms), which DVDStyler writes for a picture of a video.
    A "#" that no number follows is part of the name.
    """
    path, separator, fragment = written.rpartition("#")
    digits = fragment.isascii() and fragment.isdigit()  # "²" is a digit that int() refuses
    if separator and path and digits and len(fragment) <= 9:
        return path, int(fragment)
    return written, None


def _fit(element: ElementTree.Element) -> FitMode:
    value = (element.get("preserveAspectRatio") or "").strip().lower()
    if value.startswith("none"):
        return FitMode.STRETCH
    return FitMode.COVER if value.endswith("slice") else FitMode.CONTAIN
