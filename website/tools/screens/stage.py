"""The application in a language, its sample discs, and the camera."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .films import ART, assemble
from .words import WORDS

ROOT = Path(__file__).resolve().parents[3]
#: The languages, each with the locale that writes its numbers.
LANGUAGES = {"en": "en_US", "fr": "fr_FR", "de": "de_DE", "es": "es_ES", "it": "it_IT"}
#: The size of the window, and how many pixels of the picture a pixel of the interface takes.
WINDOW = (1440, 900)
SCALE = 3
#: The window of the tutorials, smaller: its texts can be read in a column of the page.
BENCH = (1036, 600)
#: The width of the picture of a step of a tutorial, and those of its cover.
STEP = 1080
COVER, SMALL_COVER = 1000, 448

Area = tuple[float, float, float, float]


@dataclass
class Stage:
    language: str
    work: Path  # the folder of the sample discs of that language
    films: Path  # the films that all of them are made from
    out: Path
    whole: Path | None = None  # where to write the whole windows, to choose the areas
    windows: list[Any] = field(default_factory=list)
    drive: Any = None  # the burner of the last burn dialog
    examine: Any = None  # how a burn dialog learns the size of its image

    def __post_init__(self) -> None:
        self.words = WORDS[self.language]
        sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
        import make_screenshots
        from PySide6.QtCore import QLocale, QRect
        from PySide6.QtGui import QFont

        from bdstyler.gui import screen_fit
        from bdstyler.gui.app import create_application, install_language

        self.tools = make_screenshots
        self.app = create_application(["make_screens"])
        screen_fit.available_geometry = lambda _widget: QRect(0, 0, 1920, 1040)
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        if not make_screenshots.load_fonts(fonts):
            print("warning: no Windows fonts: the pictures use those of this system")
        self.app.setFont(QFont("Segoe UI", 9))
        install_language(self.app, self.language, [self.language])
        QLocale.setDefault(QLocale(LANGUAGES[self.language]))

    # ------------------------------------------------------------------ the camera
    def settle(self, rounds: int = 12) -> None:
        self.tools.settle(self.app, rounds)

    def wait(self, done: Callable[[], bool], what: str, seconds: float) -> None:
        self.tools.wait_until(self.app, done, what, seconds)

    def wait_for_pictures(self, widget: Any) -> None:
        """In a main window, waits for the pictures of the videos: ffmpeg reads them in the
        background, and the panel on the left draws them a moment later."""
        loader = getattr(widget, "_thumbnails", None)
        if loader is None:
            return
        self.wait(
            lambda: not loader.is_busy() and not loader._timer.isActive(),
            "the pictures of the videos",
            120,
        )
        timer = widget._navigation._timer
        self.wait(lambda: not timer.isActive(), "the pictures of the panel on the left", 30)

    def shoot(
        self, widget: Any, name: str, area: Area | None = None, width: int = 0, over: Any = None
    ) -> None:
        """Photographs a widget, or an ``area`` of it (x, y, width, height, in the pixels of the
        interface), and writes the picture ``width`` pixels wide at the most; ``over``: a menu
        that is open over it and its place, or a box (``None``: in the middle)."""
        self.settle()
        self.wait_for_pictures(widget)
        self.tools.as_on_windows(widget)
        if hasattr(widget, "update_size_gauge"):
            widget.update_size_gauge()  # the window does it once the changes stop
        self.settle()
        picture = widget.grab().toImage()
        picture.setDevicePixelRatio(1.0)
        if over is not None:
            piece, place = over
            if place is None:
                _lay_box(picture, piece, widget.rect().center() - piece.rect().center())
            else:
                _lay(picture, piece.grab().toImage(), place)
        if self.whole:
            self.whole.mkdir(parents=True, exist_ok=True)
            small = picture.scaledToWidth(widget.width(), _smooth())
            if area:
                _outline(small, area)
            small.save(str(self.whole / f"{self.language}-{name}.png"))
        if area:
            x, y, w, h = (round(value * SCALE) for value in area)
            picture = picture.copy(x, y, w, h)
        self.save(picture, name, width)

    def save(self, picture: Any, name: str, width: int = 0) -> None:
        """Writes a picture as WebP: without any loss when that is not heavier."""
        from PySide6.QtGui import QImage, QImageWriter

        picture = picture.convertToFormat(QImage.Format.Format_RGB32)
        if width and picture.width() > width:
            picture = picture.scaledToWidth(width, _smooth())
        self.out.mkdir(parents=True, exist_ok=True)
        path = self.out / f"{name}.webp"
        sizes = {}
        for quality in (100, 84):  # 100: without loss
            writer = QImageWriter(str(path.with_suffix(f".{quality}.webp")))
            writer.setQuality(quality)
            if not writer.write(picture):
                raise SystemExit(f"{path}: {writer.errorString()}")
            del writer
            sizes[quality] = path.with_suffix(f".{quality}.webp").stat().st_size
        best = 100 if sizes[100] <= sizes[84] else 84
        path.with_suffix(f".{best}.webp").replace(path)
        path.with_suffix(f".{184 - best}.webp").unlink()
        print(
            f"{self.language}/{path.name:34} {picture.width()}x{picture.height()} "
            f"{path.stat().st_size // 1024} KB",
            flush=True,
        )

    def cover(self, window: Any, slug: str, menu: Any = None) -> None:
        """The cover of a tutorial: the menu that one gets, as the television shows it."""
        from bdstyler.gui.menu_raster import render_menu_preview

        menu = menu or window.document.project.main_menu()
        picture = render_menu_preview(menu, 1920)
        self.save(picture, slug, COVER)
        self.save(picture, f"{slug}-small", SMALL_COVER)

    # ------------------------------------------------------------------ the sample discs
    def bench(self) -> Any:
        """A window of the size of the tutorials."""
        return self.open_window(size=BENCH)

    def open_window(self, look: str = "dark", size: tuple[int, int] = WINDOW) -> Any:
        """A window of BDStyler without any project of the user, nor any file of theirs."""
        from PySide6.QtWidgets import QMessageBox

        from bdstyler.core.settings import SettingsStore
        from bdstyler.core.user_templates import TemplateStore
        from bdstyler.gui.main_window import MainWindow

        store = SettingsStore()
        store.settings.appearance = look
        templates = TemplateStore(Path(os.environ["BDSTYLER_CONFIG_DIR"]))
        window = MainWindow(restore_state=False, settings=store, template_store=templates)
        # Nobody is there to answer a box: a change that is not saved is dropped, an error stops.
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        window.report_error = _refuse
        window.resize(*size)
        window.show()
        window._header.set_custom_chrome(True)
        self.settle()
        self.windows.append(window)
        return window

    def film(self, name: str, project: str = "") -> Path:
        folder = self.work.parent / project if project else self.work
        return folder / f"{name}.mp4"

    def make(self, project: str, name: str, *parts: int, times: int = 1, **facts: Any) -> Path:
        """A film of that name in the folder of that project, made of these parts."""
        sources = [self.films / f"part-{number}.mp4" for number in parts]
        return assemble(sources, self.film(name, project), times=times, **facts)

    def holiday_films(self) -> list[Path]:
        """The film of the holiday (four chapters, two sounds) and its two extras."""
        words = self.words
        parts = [self.films / f"part-{number}.mp4" for number in (1, 2, 3, 4)]
        film = self.film(words["film"])
        assemble(parts, film, chapters=words["chapters"], languages=(words["audio"], "und"))
        extras = [self.film(name) for name in words["extras"]]
        for extra, number in zip(extras, (3, 2), strict=True):
            assemble([self.films / f"extra-{number}.mp4"], extra, languages=(words["audio"],))
        return [film, *extras]

    def picture(self, art: str, name: str, project: str = "", night: int = 0) -> Path:
        """A picture of ``art/`` in the folder of the project, under a name of the language;
        ``night``: how much darker, from 0 to 255."""
        from PySide6.QtGui import QColor, QImage, QPainter

        path = self.film(name, project).with_suffix(".jpg")
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            image = QImage(str(ART / f"{art}.webp")).convertToFormat(QImage.Format.Format_RGB32)
            if night:
                painter = QPainter(image)
                painter.fillRect(image.rect(), QColor(6, 10, 34, night))
                painter.end()
            assert image.save(str(path), quality=92)
        return path

    def holiday_disc(self) -> Path:
        """The disc of the holiday: the template "Movie and extras", its films, a photo behind."""
        from bdstyler.core.templates import build_template
        from bdstyler.gui.document import ProjectDocument
        from bdstyler.models import TextElement

        path = self.work / f"{self.words['project']}.bdstyler"
        if path.exists():
            return path
        project = build_template("movie-bonuses")
        window = self.open_window()
        window.set_document(ProjectDocument(project))
        film, *extras = self.holiday_films()
        self.choose_video(window, project.titles[0].id, film)
        window.add_title_paths(extras)
        window.remove_empty_slots()
        main = project.main_menu()
        assert main is not None
        title, subtitle = (e for e in main.elements if isinstance(e, TextElement))
        title.text, subtitle.text = self.words["title"], self.words["subtitle"]
        subtitle.color = title.color  # its gold cannot be read on the sky of the picture
        window.set_background(image_path=self.picture("sunset", self.words["background"]))
        assert window.save_to(path)
        window.close()
        return path

    def choose_video(self, window: Any, title_id: str, path: Path) -> None:
        """What "Choose the video…" does, once the file is chosen in the box of the system."""
        window.choose_video = lambda _name: path
        window.choose_title_video(title_id)

    def open_disc(self, path: Path, look: str = "dark", size: tuple[int, int] = WINDOW) -> Any:
        window = self.open_window(look, size)
        assert window.open_project_path(path), path
        self.settle()
        window.statusBar().clearMessage()
        window.zoom_fit()
        self.settle()
        return window

    def save_disc(self, window: Any, project: str) -> Path:
        """Saves the project of a window in a folder of its name; gives that folder."""
        folder = self.work.parent / project
        folder.mkdir(parents=True, exist_ok=True)
        assert window.save_to(folder / f"{project}.bdstyler")
        window.statusBar().clearMessage()
        return folder

    def burn_dialog(self, window: Any, image: Path, size: int = 0, **facts: Any) -> Any:
        """The burn dialog of a window on an ISO image, before a drive that exists in memory only,
        ``self.drive``. ``size``: the bytes that the dialog says of the image, those of the disc
        that the text tells of (no file of that size is written); ``facts``: those of the disc in
        the drive (``SimulatedDrive``)."""
        from bdstyler.gui import burn_dialog

        tools = self.tools
        self.examine = self.examine or burn_dialog._examine
        burn_dialog._examine = (lambda *_: (size, "")) if size else self.examine
        speed = tools.BURNER_SPEED * tools.BD_1X_BYTES
        simulated = tools.SimulatedDrive(
            vendor=tools.BURNER[0],
            product=tools.BURNER[1],
            **{
                "media_id": tools.BURNER_DISC,
                "settle_polls": 0,
                "seconds_per_megabyte": 1_000_000 / speed,
                **facts,
            },
        )

        self.drive = simulated

        def open_drive(_drive: Any) -> Any:
            simulated.closed = False
            return simulated

        drive = tools.Drive("simulated:0", " ".join(tools.BURNER[:2]), tools.BURNER[2])
        window.burn_backend = lambda: tools.MmcBackend(lambda: [drive], open_drive)
        assert window.burn_image(image)
        dialog = window.burn_dialog
        self.wait(dialog.burn_button.isEnabled, "the look at the simulated drive", 60)
        tools.as_on_windows(dialog)  # its title bar comes late here: the height counts it
        self.settle()
        dialog.header_decided()
        return dialog


# --------------------------------------------------------------------------- what the user does
def select(window: Any, number: int) -> None:
    """Selects a button of the menu that is open: 1 is the first one, 0 nothing at all."""
    menu = window.current_scene().menu()
    choose(window, [menu.buttons()[number - 1]] if number else [])


def choose(window: Any, elements: Sequence[Any]) -> None:
    """Selects elements of the menu that is open."""
    window.current_scene().select_ids([element.id for element in elements])
    window.statusBar().clearMessage()


def write(window: Any, element: Any, field_: str, value: Any, text: str = "") -> None:
    """Changes a field of an element, as the panel on the right does."""
    from bdstyler.gui.commands import SetFieldCommand

    document, scene = window.document, window.current_scene()
    document.undo_stack.push(
        SetFieldCommand.for_element(document, scene.menu_id, element.id, field_, value, text)
    )


def widen(window: Any, left: int, right: int = 0) -> None:
    """Drags the edges of the panels; 0 puts them back at their usual widths."""
    window._size_panels(window.width())
    if left or right:
        usual_left, _, usual_right = window._splitter.sizes()
        left, right = left or usual_left, right or usual_right
        window._splitter.setSizes([left, window.width() - left - right, right])


# --------------------------------------------------------------------------- what is photographed
def around(window: Any, *widgets: Any, margin: float = 10, ratio: float = 0) -> Area:
    """The area of the window that holds these widgets, and ``margin`` pixels around them;
    ``ratio``: made at least that wide for its height, from its middle."""
    from PySide6.QtCore import QPoint, QRect

    box = QRect()
    for widget in widgets:
        box = box.united(QRect(widget.mapTo(window, QPoint(0, 0)), widget.size()))
    return _inside(window, box.x(), box.y(), box.width(), box.height(), margin, ratio)


def canvas(
    window: Any, area: Area = (0, 0, 1920, 1080), margin: float = 14, ratio: float = 0
) -> Area:
    """The area of the window where that part of the menu is shown."""
    from PySide6.QtCore import QRectF

    view = window.current_view()
    box = view.mapFromScene(QRectF(*area)).boundingRect()
    origin = view.viewport().mapTo(window, box.topLeft())
    return _inside(window, origin.x(), origin.y(), box.width(), box.height(), margin, ratio)


def _inside(
    window: Any, x: float, y: float, w: float, h: float, margin: float, ratio: float
) -> Area:
    x, y, w, h = x - margin, y - margin, w + 2 * margin, h + 2 * margin
    if ratio and w < h * ratio:
        x, w = x - (h * ratio - w) / 2, h * ratio
    elif ratio and w > h * ratio:
        y, h = y - (w / ratio - h) / 2, w / ratio
    w, h = min(w, window.width()), min(h, window.height())
    return min(max(x, 0), window.width() - w), min(max(y, 0), window.height() - h), w, h


def bench(window: Any) -> Area:
    """The area of the window that holds the menu and the panel on the right."""
    top, bottom = _between_the_bars(window)
    left = window._splitter.sizes()[0]
    return left, top, window.width() - left, bottom - top


def file_page(window: Any, top: float, height: float, width: float = 0) -> Area:
    """The area of the window that holds a page of the File view, without the list on its left,
    whose width depends on the language; ``width``: how much of it, from its left edge."""
    from PySide6.QtCore import QPoint

    left = window._backstage.stack.mapTo(window, QPoint(0, 0)).x()
    return left, top, min(width or window.width(), window.width() - left), height


def shelf(window: Any, width: float, height: float, down: float = 0) -> Area:
    """The area of the window that holds the panel on the left and the beginning of the menu;
    ``down``: how far below its top."""
    top, _bottom = _between_the_bars(window)
    return 0, top + down, width, height


def _between_the_bars(window: Any) -> tuple[int, int]:
    from PySide6.QtCore import QPoint

    top = window._splitter.mapTo(window, QPoint(0, 0)).y()
    return top, top + window._splitter.height()


def scroll_to(panel: Any, widget: Any, above: int = 10) -> None:
    """Scrolls a panel until a widget of it is at its top."""
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    place = widget.mapTo(panel.widget(), QPoint(0, 0)).y()
    panel.verticalScrollBar().setValue(max(0, place - above))


def _lay(picture: Any, piece: Any, place: Any) -> None:
    """Lays a menu that is open over the picture of its window."""
    from PySide6.QtGui import QPainter

    painter = QPainter(picture)
    piece.setDevicePixelRatio(1.0)
    painter.drawImage(place.x() * SCALE, place.y() * SCALE, piece)
    painter.end()


def _lay_box(picture: Any, box: Any, place: Any) -> None:
    """Lays a box over its window, with the title bar that the system gives it."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

    bar = 34  # the height of its title
    whole = QRectF(place.x(), place.y() - bar, box.width(), box.height() + bar)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(SCALE, SCALE)
    painter.setPen(Qt.PenStyle.NoPen)
    for spread in range(24, 0, -2):  # its shadow
        painter.setBrush(QColor(0, 0, 0, 14))
        grown = whole.adjusted(-spread, 8 - spread, spread, 8 + spread)
        painter.drawRoundedRect(grown, 8 + spread, 8 + spread)
    shape = QPainterPath()
    shape.addRoundedRect(whole, 8, 8)
    painter.setClipPath(shape)
    painter.fillRect(whole, picture.pixelColor(30, 30))  # the colour of the title of the window
    painter.drawImage(QRectF(place.x(), place.y(), box.width(), box.height()), box.grab().toImage())
    painter.setPen(QColor("#F1F3F8"))
    painter.setFont(QFont("Segoe UI", 9))
    title = whole.adjusted(14, 0, 0, bar - whole.height())
    painter.drawText(title, Qt.AlignmentFlag.AlignVCenter, box.windowTitle())
    painter.setClipping(False)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor("#5A6072"), 1))
    painter.drawRoundedRect(whole, 8, 8)
    painter.end()


def _refuse(title: str, text: str) -> None:
    raise SystemExit(f"BDStyler says: {title}: {text}")


def _smooth() -> Any:
    from PySide6.QtCore import Qt

    return Qt.TransformationMode.SmoothTransformation


def _outline(picture: Any, area: Area) -> None:
    """Draws the area photographed on the picture of the whole window."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QPainter, QPen

    painter = QPainter(picture)
    painter.setPen(QPen(QColor("#ff2fd0"), 3))
    painter.drawRect(QRectF(*area))
    painter.end()
