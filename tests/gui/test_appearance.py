"""The light mode of the interface of 2.0: the colors of the two modes, the choice of the
appearance (dark, light or the system's) and what a change of it draws again.
"""

from __future__ import annotations

import dataclasses
import gc
import re
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QModelIndex, QObject, QPointF, QRect, QSize, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QEnterEvent,
    QFocusEvent,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QImage,
    QPainter,
    QPalette,
    QRegion,
    QStyleHints,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QSpinBox,
    QStyle,
    QStyleOptionViewItem,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QToolButton,
    QWidget,
)

from bdstyler.core.settings import (
    ACCENT_COLORS,
    APPEARANCES,
    DEFAULT_APPEARANCE,
    SettingsStore,
    read_settings,
)
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui.audio_mode_box import AudioModeBox
from bdstyler.gui.chapter_slider import ChapterSlider
from bdstyler.gui.design import icons, tokens
from bdstyler.gui.design import theme as design_theme
from bdstyler.gui.design.appearance import (
    APPEARANCE_COMMANDS,
    APPEARANCE_ICONS,
    APPEARANCE_NAMES,
    APPEARANCE_TIPS,
)
from bdstyler.gui.design.dialog import window_button
from bdstyler.gui.design.style_dialogs import section_title
from bdstyler.gui.design.widgets import SegmentedControl, set_tone
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.output_parts import SectionHeading
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.properties_panel import PropertiesPanel
from bdstyler.gui.qt_utils import tone
from bdstyler.gui.shell.commands import CommandSearch
from bdstyler.gui.shell.file_view import HOME
from bdstyler.gui.shell.sidebar import Sidebar
from bdstyler.gui.shell.status_bar import ViewButton
from bdstyler.gui.shell.toolbar import Tool, Toolbar
from bdstyler.gui.subtitle_track_box import SubtitleTrackBox
from bdstyler.gui.template_gallery import CardDelegate
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.gui.track_table import TrackTable
from bdstyler.i18n import tr
from bdstyler.models import Menu, Project, Rect, ShapeElement, Title

DARK, LIGHT = tokens.DARK, tokens.LIGHT
#: What a mode names with a color (every field of the colors but the flag of the mode itself).
COLOR_FIELDS = [field.name for field in dataclasses.fields(tokens.Theme) if field.name != "dark"]
#: The grounds that things rest on, and the two that a pointer or a press turns a ground into.
RESTING = (
    "canvas",
    "header",
    "toolbar",
    "panel",
    "status",
    "dialog",
    "dialog_header",
    "card",
    "card_selected",
    "field",
    "control",
)
SURFACES = (*RESTING, "hover", "pressed")
PALETTES = [pytest.param(DARK, id="dark"), pytest.param(LIGHT, id="light")]


@pytest.fixture(autouse=True)
def usual_colors(qapp: QApplication) -> Iterator[None]:
    """The colors are the usual ones again after each test (the conftest deletes the windows)."""
    yield
    if tokens.current() != DARK:
        design_theme.ensure(qapp, DARK)


@pytest.fixture
def store(tmp_path: Path) -> SettingsStore:
    return SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})


def make_window(project: Project, store: SettingsStore) -> MainWindow:
    """A window on ``project``, shown, which asks nothing and keeps nothing on the system."""
    window = MainWindow(ProjectDocument(project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


@pytest.fixture
def window(qapp: QApplication, sample_project: Project, store: SettingsStore) -> MainWindow:
    return make_window(sample_project, store)


def view_button(window: MainWindow) -> ViewButton:
    [button] = window.statusBar().findChildren(ViewButton)
    return button


def checked(window: MainWindow) -> list[str]:
    """The appearances whose command is marked."""
    return [key for key, action in window.appearance_actions.items() if action.isChecked()]


def ink(icon: QIcon, size: int = 14) -> str:
    """The color that ``icon`` is drawn in: the one of its most opaque pixel."""
    image = icon.pixmap(size, size).toImage()
    pixels = (image.pixelColor(x, y) for x in range(size) for y in range(size))
    strongest = max(pixels, key=lambda color: color.alpha())
    return QColor(strongest.red(), strongest.green(), strongest.blue()).name()


def drawn_in(icon: QIcon, color: str, size: int = 14) -> bool:
    """Whether ``icon`` is drawn in ``color`` (give or take what the rounding of a pixel does)."""
    seen, wanted = QColor(ink(icon, size)), QColor(color)
    return (
        max(
            abs(seen.red() - wanted.red()),
            abs(seen.green() - wanted.green()),
            abs(seen.blue() - wanted.blue()),
        )
        <= 3
    )


# --------------------------------------------------------------------------- #
# The colors of the two modes
# --------------------------------------------------------------------------- #
class TestPalettes:
    def test_the_modes_are_named(self) -> None:
        assert tokens.SCHEMES == ("dark", "light")
        assert DARK.dark and not LIGHT.dark
        assert tokens.theme("blue") is DARK
        assert tokens.theme("blue", "light") is LIGHT
        assert tokens.theme(scheme="light") is LIGHT

    @pytest.mark.parametrize("colors", PALETTES)
    def test_every_color_is_given(self, colors: tokens.Theme) -> None:
        assert len(COLOR_FIELDS) > 30
        for name in COLOR_FIELDS:
            value = getattr(colors, name)
            assert re.fullmatch(r"#[0-9a-f]{6}", value), f"{name}: {value!r}"

    def test_the_light_mode_has_light_grounds_and_dark_words(self) -> None:
        for name in RESTING:
            assert QColor(getattr(DARK, name)).lightness() < 80, name
            assert QColor(getattr(LIGHT, name)).lightness() > 205, name
        for name in ("text", "text_soft", "muted"):
            assert QColor(getattr(DARK, name)).lightness() > 150, name
            assert QColor(getattr(LIGHT, name)).lightness() < 110, name

    @pytest.mark.parametrize("colors", PALETTES)
    def test_the_words_read_on_every_ground(self, colors: tokens.Theme) -> None:
        contrast = tokens.contrast
        for ground in SURFACES:
            under = getattr(colors, ground)
            assert contrast(colors.text, under) >= 10, ground
            assert contrast(colors.text_soft, under) >= 7, ground
            assert contrast(colors.muted, under) >= 4.5, ground  # the secondary words
            assert contrast(colors.link, under) >= 4.5, ground
        for ground in RESTING:  # the words that a pointer or a press turns into something else
            under = getattr(colors, ground)
            assert contrast(colors.subtle, under) >= 4.5, ground  # the captions
            assert contrast(colors.success, under) >= 4.5, ground
            assert contrast(colors.danger, under) >= 4.5, ground
            assert contrast(colors.warning, under) >= 3, ground  # the dot of a state

    @pytest.mark.parametrize("colors", PALETTES)
    def test_what_the_main_color_carries_reads(self, colors: tokens.Theme) -> None:
        contrast = tokens.contrast
        for ground in ("panel", "toolbar", "header", "card", "field"):
            assert contrast(colors.accent, getattr(colors, ground)) >= 3, ground  # marks
        assert contrast(colors.accent_text, colors.accent_strong) >= 4.5  # primary buttons
        assert contrast(colors.accent_text, colors.accent) >= 3.5  # white on the main color
        assert contrast(colors.accent_text, colors.accent_pressed) >= 4.5
        assert contrast(colors.text, colors.accent_soft) >= 12  # the chosen item of a list
        assert contrast(colors.warning_text, colors.warning_soft) >= 7  # the card of a warning
        assert contrast(colors.field_border, colors.field) >= 1.3  # the edge of a field

    @pytest.mark.parametrize("ground", ["status", "panel"])
    @pytest.mark.parametrize("colors", [DARK, LIGHT], ids=["dark", "light"])
    def test_the_rail_of_a_slider_shows_on_its_ground(
        self, qapp: QApplication, colors: tokens.Theme, ground: str
    ) -> None:
        """The zoom of the status bar, the opacity of a background: in the light look, the rail was
        as pale as the bar, and only its filled part and its handle showed.
        """
        design_theme.apply(qapp, colors)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.resize(120, 20)
        slider.setValue(0)
        rail = slider.grab().toImage().pixelColor(90, 10).name()
        assert tokens.contrast(rail, getattr(colors, ground)) >= 1.3

    @pytest.mark.parametrize("colors", PALETTES)
    def test_the_tones_of_a_status_are_colors_of_the_theme(
        self, qapp: QApplication, colors: tokens.Theme
    ) -> None:
        """They were a palette of their own: the words of a line were in another red than the icon
        beside them.
        """
        design_theme.apply(qapp, colors)
        assert (tone("error"), tone("success"), tone("warning")) == (
            colors.danger,
            colors.success,
            colors.warning_text,
        )

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("accent", ["blue", "green", "#ffd400"])
    def test_the_words_of_a_primary_button_read_on_all_of_it(
        self, qapp: QApplication, accent: str, scheme: str
    ) -> None:
        """The top of its gradient, and all of it under the pointer, were of the light main color:
        white words read at 3.7:1 on it.
        """
        colors = tokens.theme(accent, scheme)
        design_theme.apply(qapp, colors)
        button = QPushButton()
        button.setProperty("variant", "primary")
        button.resize(120, 32)
        for under_pointer, pressed in ((False, False), (True, False), (False, True)):
            button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, under_pointer)
            button.setDown(pressed)
            image = button.grab().toImage()
            grounds = {image.pixelColor(12, y).name() for y in range(2, image.height() - 2)}
            for ground in grounds:
                assert tokens.contrast(colors.accent_text, ground) >= 4.5, (under_pointer, ground)

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("accent", [*ACCENT_COLORS, "#ffd400", "#7f7f7f"])
    def test_the_small_words_in_color_read(
        self, qapp: QApplication, accent: str, scheme: str
    ) -> None:
        """The orange title of the checks read at 3.4:1 on the light dialog, the badge of the
        resolution at 3.7:1 with some main colors.
        """
        colors = tokens.theme(accent, scheme)
        design_theme.apply(qapp, colors)
        heading = SectionHeading("Vérifications", "warning")
        blocked = SectionHeading("Vérifications", "danger")
        badge = QLabel("1080p")
        badge.setObjectName("resolutionBadge")
        for words, ground in (
            (heading.label, colors.dialog),
            (blocked.label, colors.dialog),
            (badge, colors.accent_soft),
        ):
            words.ensurePolished()
            ink_of_words = words.palette().color(QPalette.ColorRole.WindowText).name()
            assert tokens.contrast(ink_of_words, ground) >= 4.5, ink_of_words

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("outcome", ["success", "error"])
    def test_a_result_is_tinted_by_its_outcome(
        self, qapp: QApplication, outcome: str, scheme: str
    ) -> None:
        colors = tokens.theme(scheme=scheme)
        design_theme.apply(qapp, colors)
        result = QLabel("✓  Disque compilé")
        result.setObjectName("resultLabel")
        set_tone(result, outcome)
        result.resize(200, 40)
        ground = result.grab().toImage().pixelColor(100, 3).name()  # inside its border
        words = result.palette().color(QPalette.ColorRole.WindowText).name()
        assert ground not in (colors.card, colors.dialog)
        assert tokens.contrast(words, ground) >= 4.5

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize(
        "accent", [*ACCENT_COLORS, "#000000", "#ffffff", "#ffd400", "#00ff7f", "#7f7f7f"]
    )
    def test_what_a_main_color_of_ones_own_carries_reads_in_both_modes(
        self, accent: str, scheme: str
    ) -> None:
        colors = tokens.theme(accent, scheme)
        contrast = tokens.contrast
        assert colors.dark == (scheme == "dark")
        assert contrast(colors.accent, colors.panel) >= 3  # marks of selection, focus
        assert contrast(colors.accent, colors.toolbar) >= 3
        assert contrast(colors.accent_text, colors.accent_strong) >= 4.5  # primary buttons
        assert contrast(colors.accent_text, colors.accent) >= 3  # white on the main color
        assert contrast(colors.link, colors.panel) >= 4.5
        assert contrast(colors.text, colors.header) >= 6.9
        assert contrast(colors.text, colors.accent_soft) >= 4.5  # the chosen item of a list
        assert contrast(colors.text, colors.card_selected) >= 4.5  # the chosen card
        assert contrast(colors.text, colors.hover) >= 4.5

    def test_a_main_color_changes_what_it_carries_and_nothing_else(self) -> None:
        green = tokens.theme("green", "light")
        assert green != LIGHT and green.dark is False
        different = {
            field for field in COLOR_FIELDS if getattr(green, field) != getattr(LIGHT, field)
        }
        assert {"accent", "accent_strong", "accent_pressed", "accent_soft", "link"} <= different
        assert not different & {"canvas", "panel", "text", "muted", "danger", "success"}

    @pytest.mark.parametrize(
        ("accent", "green"),
        [("blue", False), ("graphite", False), ("red", True), ("orange", True)],
    )
    def test_a_fitting_disc_is_not_painted_as_an_alert_in_light_either(
        self, accent: str, green: bool
    ) -> None:
        colors = tokens.theme(accent, "light")
        assert tokens.fits_color(colors) == (colors.success if green else colors.accent)

    def test_an_unknown_mode_is_the_dark_one(self) -> None:
        assert tokens.theme("green", "sepia") == tokens.theme("green")


# --------------------------------------------------------------------------- #
# Where the keyboard is
# --------------------------------------------------------------------------- #
def push(text: str = "Bouton", variant: str = "", name: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(name)
    button.setProperty("variant", variant or None)
    button.setAutoDefault(False)
    return button


def tool(name: str = "", variant: str = "", checked: bool = False) -> QToolButton:
    button = QToolButton()
    button.setText("Outil")
    button.setObjectName(name)
    button.setProperty("variant", variant or None)
    button.setCheckable(checked)
    button.setChecked(checked)
    return button


def ticked(box: QAbstractButton) -> QAbstractButton:
    box.setChecked(True)
    return box


def held(button: QPushButton) -> QPushButton:
    button.setCheckable(True)
    return ticked(button)


def default(button: QPushButton) -> QPushButton:
    button.setDefault(True)
    return button


def asked_size(widget: QWidget) -> QSize:
    """The size that ``widget`` asks for in its state of now: a button keeps the one it first
    computed until its text changes, and would not show that a rule of a state moves it.
    """
    if isinstance(widget, QAbstractButton):
        text = widget.text()
        widget.setText(text + " ")
        widget.setText(text)
    return widget.sizeHint()


def entered(button: QPushButton) -> QPushButton:
    button.setAutoDefault(True)  # in a dialog, the one that Enter presses while it has the focus
    return button


def segment(key: str) -> tuple[QWidget, QWidget]:
    """A segment of the choice of the mode: (the control, the segment)."""
    control = SegmentedControl()
    for name, chosen in (("edit", True), ("simulation", False)):
        action = QAction(name, control)
        action.setCheckable(True)
        action.setChecked(chosen)
        control.add_action(name, action)
    return control, control.buttons[key]


def named(widget: QWidget, name: str) -> QWidget:
    widget.setObjectName(name)
    return widget


def chapter_slider() -> ChapterSlider:
    slider = ChapterSlider()
    slider.set_span(60_000)
    slider.set_chapters([0, 20_000, 40_000], selected=0)  # its mark is on the handle
    return slider


def tab_bar() -> QTabBar:
    bar = QTabBar()
    bar.addTab("Normal")
    bar.addTab("Sélectionné")
    return bar


def rows(widget: QListWidget | QTableWidget) -> QWidget:
    if isinstance(widget, QListWidget):
        widget.addItems(["un", "deux"])
    else:
        widget.setItem(0, 0, QTableWidgetItem("un"))
    return widget


#: Each control that takes the focus, and the object name of the part of the window it is in
#: (a part whose name ends with "Dialog" is a dialog).
CONTROLS: dict[str, tuple[Callable[[], QWidget | tuple[QWidget, QWidget]], str]] = {
    "button": (push, ""),
    "primary": (lambda: push(variant="primary"), ""),
    "default": (lambda: default(push()), ""),
    "ghost": (lambda: push(variant="ghost"), ""),
    "link": (lambda: push(variant="link"), ""),
    "compile": (lambda: push(variant="primary", name="compileButton"), "toolbar"),
    "create": (lambda: push(variant="primary", name="createButton"), ""),
    "file view": (lambda: push(variant="primary", name="fileButton"), ""),
    "inspector primary": (lambda: push(variant="primary"), "inspector"),
    "inspector link": (lambda: push(variant="link"), "inspector"),
    "footer secondary": (lambda: entered(push(variant="secondary")), "compileDialog"),
    "footer danger": (lambda: entered(push(variant="danger")), "compileDialog"),
    "held down": (lambda: held(push(variant="secondary")), "compileDialog"),  # the star
    "dialog link": (lambda: entered(push(variant="link")), "compileDialog"),
    "dialog secondary": (lambda: entered(push(variant="secondary")), "paletteDialog"),
    "dialog danger": (lambda: entered(push(variant="danger")), "paletteDialog"),
    "dialog danger, default": (
        lambda: default(entered(push(variant="danger"))),  # "Remplacer", of the templates
        "paletteDialog",
    ),
    "tool": (tool, ""),
    "checked tool": (lambda: tool(checked=True), ""),
    "box tool": (lambda: tool(variant="box"), ""),
    "inspector tab": (lambda: tool("inspectorTab"), ""),
    "checked inspector tab": (lambda: tool("inspectorTab", checked=True), ""),
    "swatch": (lambda: tool("paletteSwatch"), ""),
    "back": (lambda: tool("backButton"), "titleBar"),
    "segment": (lambda: segment("simulation"), ""),
    "chosen segment": (lambda: segment("edit"), ""),
    "check box": (lambda: QCheckBox("Visible"), ""),
    "ticked box": (lambda: ticked(QCheckBox("Visible")), ""),
    "radio": (lambda: QRadioButton("Choix"), ""),
    "ticked radio": (lambda: ticked(QRadioButton("Choix")), ""),
    "slider": (lambda: QSlider(Qt.Orientation.Horizontal), ""),
    "chapter slider": (chapter_slider, ""),
    "tabs": (tab_bar, ""),
    "list": (lambda: rows(QListWidget()), ""),
    "table": (lambda: rows(QTableWidget(1, 1)), ""),
    "actions": (lambda: rows(named(QListWidget(), "actionList")), ""),
    "checks": (lambda: rows(named(QListWidget(), "checkList")), ""),
    "variants": (lambda: rows(named(QListWidget(), "variantPicker")), ""),
    "log": (lambda: named(QPlainTextEdit(), "runLog"), ""),
    "report": (lambda: named(QTextBrowser(), "reportView"), ""),
    "search": (lambda: named(QLineEdit(), "commandSearch"), ""),
}


class TestFocus:
    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("name", CONTROLS)
    def test_the_keyboard_is_seen_on_every_control(
        self, qapp: QApplication, name: str, scheme: str
    ) -> None:
        """A primary button, a check box, a slider or a list showed nothing with the focus."""
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        make, part = CONTROLS[name]
        made = make()
        frame, control = made if isinstance(made, tuple) else (made, made)
        host = named(QDialog() if part.endswith("Dialog") else QWidget(), part)
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        row.addWidget(elsewhere)
        if part.endswith("Dialog"):
            row.addWidget(default(push("OK", "primary")))  # or Qt takes the button tested
        row.addWidget(frame)
        host.show()
        host.activateWindow()
        elsewhere.setFocus()
        QApplication.processEvents()
        before, hint = control.grab().toImage(), asked_size(control)

        control.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()

        assert control.hasFocus()
        after = control.grab().toImage()
        said = (colors.accent, colors.text) + ((colors.danger,) if "danger" in name else ())
        ring = sum(
            after.pixelColor(x, y).name() in said and after.pixel(x, y) != before.pixel(x, y)
            for x in range(after.width())
            for y in range(after.height())
        )
        assert ring >= 20
        assert (asked_size(control), after.size()) == (hint, before.size())  # nothing moves
        host.close()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("name", ["menu_list", "video_list"])
    def test_the_keyboard_is_seen_on_the_current_row_of_a_list_of_the_panel(
        self, qapp: QApplication, sample_project: Project, name: str, scheme: str
    ) -> None:
        """With a current row, the lists of the menus and of the videos showed nothing."""
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        host = QWidget()
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        panel = Sidebar(tokens.COMFORTABLE)
        panel.set_document(ProjectDocument(sample_project))
        row.addWidget(elsewhere)
        row.addWidget(panel)
        host.resize(600, 900)
        host.show()
        host.activateWindow()
        listed: QListWidget = getattr(panel, name)
        listed.setCurrentRow(0)
        elsewhere.setFocus()
        QApplication.processEvents()
        card = listed.visualItemRect(listed.item(0))
        before = listed.viewport().grab(card).toImage()

        listed.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()

        after = listed.viewport().grab(card).toImage()
        ring = sum(
            after.pixelColor(x, y).name() == colors.accent
            and after.pixel(x, y) != before.pixel(x, y)
            for x in range(after.width())
            for y in range(after.height())
        )
        assert listed.hasFocus() and ring >= 40
        host.close()

    @pytest.mark.parametrize("name", ["menu_list", "video_list", "layers_panel"])
    def test_the_frame_of_a_list_of_the_panel_goes_with_its_first_current_row(
        self, qapp: QApplication, sample_project: Project, name: str
    ) -> None:
        """Painted around the whole list, it stayed there once a row was current: Qt paints
        that row alone."""

        class Painted(QObject):
            region = QRegion()

            def eventFilter(self, watched: QObject, event: QEvent) -> bool:
                if event.type() == QEvent.Type.Paint:
                    self.region = self.region.united(event.region())  # type: ignore[attr-defined]
                return False

        design_theme.apply(qapp, tokens.theme("blue", "light"))
        document = ProjectDocument(sample_project)
        panel = Sidebar(tokens.COMFORTABLE)
        panel.set_document(document)
        scene = MenuScene(document, sample_project.menus[0].id)
        panel.layers_panel.set_document(document)
        panel.layers_panel.follow(scene)
        panel.resize(300, 900)
        panel.show()
        panel.activateWindow()
        listed: QAbstractItemView = getattr(panel, name)
        listed.setFocus(Qt.FocusReason.TabFocusReason)
        listed.setCurrentIndex(QModelIndex())
        QApplication.processEvents()
        assert listed.hasFocus() and not listed.currentIndex().isValid()
        painted = Painted()
        listed.viewport().installEventFilter(painted)

        QTest.keyClick(listed, Qt.Key.Key_Down)
        QApplication.processEvents()

        assert listed.currentIndex().isValid()
        assert painted.region.boundingRect() == listed.viewport().rect()
        panel.close()
        scene.dispose()

    def test_the_keyboard_is_seen_on_the_layers_whose_current_row_is_filtered_out(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        colors = tokens.theme("blue", "light")
        design_theme.apply(qapp, colors)
        document = ProjectDocument(sample_project)
        host = QWidget()
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        panel = Sidebar(tokens.COMFORTABLE)
        panel.set_document(document)
        scene = MenuScene(document, sample_project.menus[0].id)
        panel.layers_panel.set_document(document)
        panel.layers_panel.follow(scene)
        row.addWidget(elsewhere)
        row.addWidget(panel)
        host.resize(600, 900)
        host.show()
        host.activateWindow()
        listed = panel.layers_panel
        listed.setCurrentItem(listed.topLevelItem(0))
        listed.set_filter("zzz")
        elsewhere.setFocus()
        QApplication.processEvents()
        before = listed.viewport().grab().toImage()

        listed.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()

        after = listed.viewport().grab().toImage()
        frame = sum(
            after.pixelColor(x, y).name() == colors.accent
            and after.pixel(x, y) != before.pixel(x, y)
            for x in range(after.width())
            for y in range(after.height())
        )
        assert listed.hasFocus() and listed.currentItem() is not None
        assert frame >= 40
        host.close()
        scene.dispose()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("name", ["menu_list", "video_list", "layers_panel"])
    def test_the_keyboard_is_seen_on_a_list_of_the_panel_with_no_current_row(
        self, qapp: QApplication, sample_project: Project, name: str, scheme: str
    ) -> None:
        """An empty menu had no row for the layers to mark, and the videos none after Del."""
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        host = QWidget()
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        panel = Sidebar(tokens.COMFORTABLE)
        panel.set_document(ProjectDocument(sample_project))
        row.addWidget(elsewhere)
        row.addWidget(panel)
        host.resize(600, 900)
        host.show()
        host.activateWindow()
        listed: QAbstractItemView = getattr(panel, name)
        elsewhere.setFocus()
        listed.setCurrentIndex(QModelIndex())
        QApplication.processEvents()
        before = listed.viewport().grab().toImage()

        listed.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()

        after = listed.viewport().grab().toImage()
        ring = sum(
            after.pixelColor(x, y).name() == colors.accent
            and after.pixel(x, y) != before.pixel(x, y)
            for x in range(after.width())
            for y in range(after.height())
        )
        assert listed.hasFocus() and ring >= 100
        host.close()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("name", ["menu_list", "video_list", "layers_panel"])
    def test_the_keyboard_is_seen_on_a_list_scrolled_away_from_its_current_row(
        self, qapp: QApplication, sample_project: Project, name: str, scheme: str
    ) -> None:
        """Its current row out of sight, a list showed nothing with the focus."""
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        for number in range(12):
            film = Title(name=f"Film {number}", source_path=Path(f"films/{number}.mkv"))
            sample_project.add_title(film)
            sample_project.add_menu(Menu(name=f"Menu {number}"))
            sample_project.menus[0].elements.append(ShapeElement(rect=Rect(0, 0, 9, 9)))
        document = ProjectDocument(sample_project)
        host = QWidget()
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        panel = Sidebar(tokens.COMFORTABLE)
        panel.set_document(document)
        scene = MenuScene(document, sample_project.menus[0].id)
        panel.layers_panel.set_document(document)
        panel.layers_panel.follow(scene)
        row.addWidget(elsewhere)
        row.addWidget(panel)
        host.resize(600, 900)
        host.show()
        host.activateWindow()
        listed: QAbstractItemView = getattr(panel, name)
        listed.setMaximumHeight(90)  # a few rows of the many
        listed.setCurrentIndex(listed.model().index(0, 0))
        QApplication.processEvents()
        elsewhere.setFocus()
        listed.verticalScrollBar().setValue(listed.verticalScrollBar().maximum())
        QApplication.processEvents()
        current = listed.visualRect(listed.currentIndex())
        assert not listed.viewport().rect().intersects(current)
        before = listed.viewport().grab().toImage()

        listed.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()

        after = listed.viewport().grab().toImage()
        frame = sum(
            after.pixelColor(x, y).name() == colors.accent
            and after.pixel(x, y) != before.pixel(x, y)
            for x in range(after.width())
            for y in range(after.height())
        )
        assert listed.hasFocus() and frame >= 100
        host.close()
        scene.dispose()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("chosen", [True, False], ids=["chosen", "not chosen"])
    def test_the_keyboard_is_seen_on_the_current_row_of_the_layers(
        self, qapp: QApplication, sample_project: Project, chosen: bool, scheme: str
    ) -> None:
        """A shade a little darker than the panel marked it, and its border if it was chosen."""
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        document = ProjectDocument(sample_project)
        host = QWidget()
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        panel = Sidebar(tokens.COMFORTABLE)
        panel.set_document(document)
        scene = MenuScene(document, sample_project.menus[0].id)
        panel.layers_panel.set_document(document)
        panel.layers_panel.follow(scene)
        row.addWidget(elsewhere)
        row.addWidget(panel)
        host.resize(600, 900)
        host.show()
        host.activateWindow()
        listed = panel.layers_panel
        listed.setCurrentItem(listed.topLevelItem(1))
        if not chosen:
            listed.clearSelection()
        elsewhere.setFocus()
        QApplication.processEvents()
        current = listed.visualItemRect(listed.currentItem())
        area = QRect(0, current.top(), listed.viewport().width(), current.height())
        before = listed.viewport().grab(area).toImage()

        listed.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()

        after = listed.viewport().grab(area).toImage()
        ring = sum(
            after.pixelColor(x, y).name() == colors.accent
            and after.pixel(x, y) != before.pixel(x, y)
            for x in range(after.width())
            for y in range(after.height())
        )
        assert listed.hasFocus() and ring >= 100
        # the ring alone: the view's own square frame and darker fill do not lie under it
        inside = QRect(4, 5, 3, after.height() - 10)  # within the ring, left of what the row shows
        assert after.copy(inside) == before.copy(inside)
        host.close()
        scene.dispose()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    def test_the_arrows_of_a_number_field_are_seen(self, qapp: QApplication, scheme: str) -> None:
        """Their line, scaled down from a larger picture, stood at about 2:1 on the field."""
        design_theme.apply(qapp, tokens.theme("blue", scheme))
        box = QSpinBox()
        box.setValue(5)  # neither arrow is at its end
        box.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # or the line of the focus is measured
        box.resize(100, 30)
        box.show()
        QApplication.processEvents()
        image = box.grab().toImage()
        column = range(image.width() - 17, image.width() - 2)
        ground = image.pixelColor(column.start, image.height() // 2).name()
        for half in (range(2, image.height() // 2), range(image.height() // 2, image.height() - 2)):
            seen = max(
                tokens.contrast(image.pixelColor(x, y).name(), ground) for x in column for y in half
            )
            assert seen >= 3, half
        box.close()

    def test_the_arrow_of_a_number_field_at_its_end_is_fainter(self, qapp: QApplication) -> None:
        """The arrow that does nothing looked like the other one."""
        design_theme.apply(qapp, tokens.theme("blue", "light"))
        box = QSpinBox()
        box.setValue(box.minimum())
        box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        box.resize(100, 30)
        box.show()
        QApplication.processEvents()
        image = box.grab().toImage()
        column = range(image.width() - 17, image.width() - 2)
        ground = image.pixelColor(column.start, image.height() // 2).name()
        up, down = (
            max(
                tokens.contrast(image.pixelColor(x, y).name(), ground) for x in column for y in half
            )
            for half in (
                range(2, image.height() // 2),
                range(image.height() // 2, image.height() - 2),
            )
        )
        assert down < up / 2
        box.close()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    def test_a_button_held_down_stays_so_to_see_while_the_settings_are_locked(
        self, qapp: QApplication, scheme: str
    ) -> None:
        """The star of "Compile disc", locked while it compiles, looked like one never ticked."""
        design_theme.apply(qapp, tokens.theme("blue", scheme))
        area = QWidget()
        area.setProperty("locked", True)
        row = QHBoxLayout(area)
        buttons = [push(), held(push())]
        for button in buttons:
            button.setEnabled(False)
            row.addWidget(button)
        area.show()
        QApplication.processEvents()
        off, on = (button.grab().toImage() for button in buttons)
        middle = off.height() // 2  # the ground, beside the words
        assert off.pixelColor(5, middle) != on.pixelColor(5, middle)
        area.close()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("where", ["toolbar", "statusBar"])
    def test_the_chevron_of_a_button_that_opens_a_menu_is_seen(
        self, qapp: QApplication, where: str, scheme: str
    ) -> None:
        """Its line, scaled down from a larger picture, stood at less than 2:1 on its button."""
        design_theme.apply(qapp, tokens.theme("blue", scheme))
        host = QWidget()
        host.setObjectName(where)
        button = QToolButton(host)
        button.setProperty("variant", "tool")
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setMenu(QMenu(button))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # or the line of the focus is measured
        button.resize(40, 30)
        host.resize(60, 40)
        host.show()
        QApplication.processEvents()
        image = button.grab().toImage()
        ground = image.pixelColor(3, image.height() // 2).name()
        seen = max(
            tokens.contrast(image.pixelColor(x, y).name(), ground)
            for x in range(image.width() // 2, image.width() - 2)
            for y in range(2, image.height() - 2)
        )
        assert seen >= 3
        host.close()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    def test_the_keyboard_is_seen_on_the_chosen_card_of_a_gallery(
        self, qapp: QApplication, scheme: str
    ) -> None:
        """The glow around the chosen card was hardly stronger with the focus than without."""
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        host = QWidget()
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        gallery = QListWidget()
        cards = CardDelegate(gallery, preview=QSize(120, 68), gap=16)
        gallery.setViewMode(QListView.ViewMode.IconMode)
        gallery.setItemDelegate(cards)
        gallery.setGridSize(cards.cell_size())
        gallery.addItem("Film")
        gallery.setCurrentRow(0)
        row.addWidget(elsewhere)
        row.addWidget(gallery, 1)
        host.resize(500, 300)
        host.show()
        host.activateWindow()
        QApplication.processEvents()

        def around() -> str:
            """A pixel of the glow, just outside the left edge of the card."""
            QApplication.processEvents()
            card = gallery.visualItemRect(gallery.item(0))
            image = gallery.viewport().grab().toImage()
            left = card.left() + CardDelegate.MARGIN - 2
            return image.pixelColor(left, card.center().y()).name()

        elsewhere.setFocus()
        assert tokens.contrast(around(), colors.field) < 2
        gallery.setFocus(Qt.FocusReason.TabFocusReason)
        assert tokens.contrast(around(), colors.field) >= 3
        host.close()

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    @pytest.mark.parametrize("name", ["properties", "title", "canvas"])
    def test_the_keyboard_is_seen_on_what_scrolls_and_on_the_canvas(
        self, qapp: QApplication, sample_project: Project, name: str, scheme: str
    ) -> None:
        """The panels of the properties and of a title, which the keyboard scrolls, and the
        canvas of a menu are stops of the Tab key that showed nothing. A click shows nothing.
        """
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        document = ProjectDocument(sample_project)
        if name == "canvas":
            target: QWidget = MenuView(MenuScene(document, sample_project.menus[0].id))
        else:
            target = PropertiesPanel() if name == "properties" else TitlePanel()
        host = QWidget()
        row = QHBoxLayout(host)
        elsewhere = QLineEdit()
        row.addWidget(elsewhere)
        row.addWidget(target)
        host.resize(800, 600)
        host.show()
        host.activateWindow()
        QApplication.processEvents()

        def edge() -> int:
            """The pixels of the main color down the left edge of the target."""
            QApplication.processEvents()
            image = target.grab().toImage()
            return sum(
                image.pixelColor(0, y).name() == colors.accent for y in range(image.height())
            )

        def reach(reason: Qt.FocusReason) -> int:
            elsewhere.setFocus()
            target.setFocus(reason)
            assert target.hasFocus()
            return edge()

        assert reach(Qt.FocusReason.MouseFocusReason) == 0
        assert reach(Qt.FocusReason.TabFocusReason) >= target.height() - 2
        for kind in (QEvent.Type.FocusOut, QEvent.Type.FocusIn):  # the window left and back
            event = QFocusEvent(kind, Qt.FocusReason.ActiveWindowFocusReason)
            QApplication.sendEvent(target, event)
        assert edge() >= target.height() - 2
        elsewhere.setFocus()
        assert edge() == 0
        host.close()


# --------------------------------------------------------------------------- #
# Which mode an appearance is
# --------------------------------------------------------------------------- #
class TestSchemes:
    def test_the_system_decides_for_its_appearance_only(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for system in ("dark", "light"):
            monkeypatch.setattr(design_theme, "system_scheme", lambda system=system: system)
            assert design_theme.scheme_for("dark") == "dark"
            assert design_theme.scheme_for("light") == "light"
            assert design_theme.scheme_for("system") == system
            assert design_theme.scheme_for("sepia") == "dark"  # what is not known

    @pytest.mark.parametrize(
        ("reported", "scheme"),
        [
            (Qt.ColorScheme.Light, "light"),
            (Qt.ColorScheme.Dark, "dark"),
            (Qt.ColorScheme.Unknown, "dark"),  # nothing said: the dark one, which is the default
        ],
    )
    def test_the_system_scheme_is_read_from_qt(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        reported: Qt.ColorScheme,
        scheme: str,
    ) -> None:
        monkeypatch.setattr(QStyleHints, "colorScheme", lambda self: reported)
        assert design_theme.system_scheme() == scheme

    def test_the_appearances_have_what_the_lists_show(self) -> None:
        for table in (APPEARANCE_NAMES, APPEARANCE_COMMANDS, APPEARANCE_TIPS, APPEARANCE_ICONS):
            assert tuple(table) == APPEARANCES
        for name in APPEARANCE_ICONS.values():
            assert name in icons.ICONS


# --------------------------------------------------------------------------- #
# The window
# --------------------------------------------------------------------------- #
class TestWindow:
    def test_it_is_dark_where_the_system_says_nothing(
        self, qapp: QApplication, sample_project: Project, store: SettingsStore
    ) -> None:
        # Without a choice the window is the system's; offscreen the system says nothing, which is
        # the dark one, as the window always was.
        assert DEFAULT_APPEARANCE == "system"
        assert QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Unknown
        window = make_window(sample_project, store)
        assert tokens.current() == DARK
        assert checked(window) == ["system"]
        assert window.palette().color(QPalette.ColorRole.Window).lightness() < 80

    @pytest.mark.parametrize(("system", "colors"), [("light", LIGHT), ("dark", DARK)])
    def test_it_takes_the_mode_of_the_system_without_a_choice(
        self,
        qapp: QApplication,
        sample_project: Project,
        store: SettingsStore,
        monkeypatch: pytest.MonkeyPatch,
        system: str,
        colors: tokens.Theme,
    ) -> None:
        monkeypatch.setattr(design_theme, "system_scheme", lambda: system)
        assert store.settings.appearance is None  # nothing was chosen, and nothing is written
        window = make_window(sample_project, store)
        assert tokens.current() == colors
        assert checked(window) == ["system"]
        assert store.settings.appearance is None and not store.path.exists()

    def test_it_starts_in_the_mode_that_was_chosen(
        self, qapp: QApplication, sample_project: Project, store: SettingsStore
    ) -> None:
        store.set_appearance("light")
        window = make_window(sample_project, store)
        assert tokens.current() == LIGHT
        assert checked(window) == ["light"]
        assert window.palette().color(QPalette.ColorRole.Window).lightness() > 200
        assert LIGHT.accent_strong in qapp.styleSheet()
        assert DARK.canvas not in qapp.styleSheet()

    def test_choosing_a_mode_repaints_the_window_and_keeps_it(
        self, qapp: QApplication, window: MainWindow, store: SettingsStore
    ) -> None:
        window.appearance_actions["light"].trigger()
        assert tokens.current() == LIGHT
        assert window.palette().color(QPalette.ColorRole.Highlight).name() == LIGHT.accent_strong
        assert LIGHT.panel in qapp.styleSheet() and DARK.panel not in qapp.styleSheet()
        assert read_settings(store.path).appearance == "light"
        assert checked(window) == ["light"]
        view = window.current_view()
        assert view is not None  # the editor takes the ground of the mode
        for widget in (view, view.viewport()):
            assert widget.palette().color(QPalette.ColorRole.Base).name() == LIGHT.canvas
        window.appearance_actions["dark"].trigger()  # and back
        assert tokens.current() == DARK and checked(window) == ["dark"]
        assert read_settings(store.path).appearance == "dark"
        for widget in (view, view.viewport()):
            assert widget.palette().color(QPalette.ColorRole.Base).name() == DARK.canvas

    def test_the_grounds_are_painted_in_the_colors_of_the_mode(self, window: MainWindow) -> None:
        window.set_appearance("light")
        QApplication.processEvents()
        view = window.current_view()
        assert view is not None
        corner = view.viewport().grab().toImage().pixelColor(2, 2)
        assert corner.name() == LIGHT.canvas
        side = window._navigation.grab().toImage().pixelColor(2, 2)
        assert side.lightness() > 200

    def test_the_main_color_and_the_mode_go_together(self, window: MainWindow) -> None:
        window.set_accent("green")
        assert tokens.current() == tokens.theme("green")
        window.set_appearance("light")
        assert tokens.current() == tokens.theme("green", "light")
        window.set_accent("red")
        assert tokens.current() == tokens.theme("red", "light")
        window.set_appearance("dark")
        assert tokens.current() == tokens.theme("red")

    def test_a_mode_that_is_not_one_is_refused(self, window: MainWindow) -> None:
        with pytest.raises(ValueError):
            window.set_appearance("sepia")
        assert tokens.current() == DARK

    def test_the_modes_are_offered_in_the_list_of_the_view(self, window: MainWindow) -> None:
        assert window.act_appearance in view_button(window).menu().actions()
        listed = window.act_appearance.menu().actions()
        assert listed == list(window.appearance_actions.values())
        assert [action.text() for action in listed] == [
            tr(APPEARANCE_COMMANDS[key]) for key in APPEARANCES
        ]
        assert all(action.isCheckable() and action.statusTip() for action in listed)
        assert not window.act_appearance.icon().isNull()

    def test_the_modes_are_found_by_the_search_of_the_commands(self, window: MainWindow) -> None:
        search = window._header.findChild(CommandSearch)
        assert search is not None
        # The name comes first; the mode of the system follows, whose description says it too.
        assert search.search("mode clair")[0] == tr(APPEARANCE_COMMANDS["light"])
        assert search.search("sombre")[0] == tr(APPEARANCE_COMMANDS["dark"])
        assert tr(APPEARANCE_COMMANDS["system"]) in search.search("systeme")
        search.search("mode clair")  # the list that the name is chosen from
        search.run(tr(APPEARANCE_COMMANDS["light"]))
        QTest.qWait(50)  # the command runs once the list is closed
        assert tokens.current() == LIGHT

    def test_the_icons_of_the_modes_are_in_the_colors_of_the_mode(self, window: MainWindow) -> None:
        for mode, colors in (("dark", DARK), ("light", LIGHT)):
            window.set_appearance(mode)
            for key, action in window.appearance_actions.items():
                assert drawn_in(action.icon(), colors.text_soft, 24), (mode, key)

    def test_the_form_of_the_properties_is_not_built_again(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        QApplication.processEvents()
        fields = window._props.findChildren(QLineEdit)
        assert fields  # the name of the button, its colors…
        window.set_appearance("light")
        assert window._props.findChildren(QLineEdit) == fields  # what one types in stays

    def test_the_sentences_of_the_settings_of_a_track_follow_the_mode(
        self, window: MainWindow
    ) -> None:
        """What a PGS track or a sound that cannot be kept says is in the tone of warnings of the
        mode that is on: it was kept in the one of the mode at the time the panel was built."""
        subtitles, sound = SubtitleTrackBox(), AudioModeBox()
        sentences = (subtitles.reason, subtitles.forced_reason, sound.reason)
        seen = []
        for mode in ("dark", "light", "dark"):
            window.set_appearance(mode)
            seen.append(tone("warning"))
            for sentence in sentences:
                sentence.ensurePolished()
                ink_of_words = sentence.palette().color(QPalette.ColorRole.WindowText)
                assert ink_of_words.name() == tone("warning"), mode
        assert seen[0] != seen[1]  # the two modes do not share it: the test would prove nothing

    def test_the_titles_of_the_sections_of_all_dialogs_are_written_alike(
        self, qapp: QApplication
    ) -> None:
        """The dialogs of compiling and burning spaced their capitals, the others did not."""
        design_theme.apply(qapp, DARK)
        written = []
        for heading in (section_title("Interface"), SectionHeading("Sortie")):
            [caption] = heading.findChildren(QLabel)
            caption.ensurePolished()
            font = caption.font()
            ink_of_words = caption.palette().color(QPalette.ColorRole.WindowText).name()
            written.append(
                (
                    font.pixelSize(),
                    font.weight(),
                    font.capitalization(),
                    round(font.letterSpacing(), 1),  # Qt keeps sixty-fourths
                    ink_of_words,
                )
            )
        assert (
            written
            == [(11, QFont.Weight.Bold, QFont.Capitalization.AllUppercase, 0.8, DARK.link)] * 2
        )

    def test_the_informative_words_are_not_in_the_faint_color(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        """What follows the name of a title, the caption of a group of the toolbar and what an
        empty field says it wants were in colors of 2.8 to 3.8:1.
        """
        for scheme in tokens.SCHEMES:
            colors = tokens.theme("blue", scheme)
            design_theme.apply(qapp, colors)
            panel = Sidebar(tokens.COMFORTABLE)
            panel.set_document(ProjectDocument(sample_project))
            videos = panel.video_list
            index = videos.model().index(0, 0)
            metrics = QFontMetrics(videos.font())
            for state, expected in (
                (QStyle.StateFlag.State_Enabled, colors.subtle),
                (QStyle.StateFlag.State_Selected, colors.muted),
                (QStyle.StateFlag.State_MouseOver, colors.muted),
            ):
                option = QStyleOptionViewItem()
                option.font, option.fontMetrics = videos.font(), metrics
                option.rect = QRect(0, 0, 300, 28)
                option.state = state
                image = QImage(300, 28, QImage.Format.Format_ARGB32_Premultiplied)
                image.fill(QColor(colors.panel))
                painter, inks = QPainter(image), []

                def write(*args: object, painter: QPainter = painter, inks: list = inks) -> None:
                    inks.append(painter.pen().color().name())  # the ink, not the pixels of a font
                    QPainter.drawText(painter, *args)

                painter.drawText = write  # type: ignore[method-assign]
                videos.itemDelegate().paint(painter, option, index)
                painter.end()
                assert len(inks) == 2 and inks[1] == expected, (scheme, expected, inks)

            tools = [Tool(QAction("Texte"), "text", "Texte")]
            bar = Toolbar(
                add=tools,
                media=tools,
                organise=tools,
                compile_action=QAction("Compiler"),
                burn_actions=[],
                metrics=tokens.COMFORTABLE,
            )
            captions = bar.findChildren(QLabel, "toolbarCaption")
            assert captions
            for caption in captions:
                caption.ensurePolished()
                assert (
                    caption.palette().color(QPalette.ColorRole.WindowText).name() == colors.subtle
                )
                assert caption.font().pixelSize() >= 10

            field = QLineEdit()
            field.setPlaceholderText("Nom du modèle")
            field.ensurePolished()
            wanted = field.palette().color(QPalette.ColorRole.PlaceholderText)
            assert (wanted.name(), wanted.alpha()) == (colors.subtle, 255)
            assert tokens.contrast(wanted.name(), colors.field) >= 4.5

    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    def test_the_outline_of_an_unchecked_box_is_seen(self, qapp: QApplication, scheme: str) -> None:
        """It was the edge of a field: 1.3:1 in dark, 1.7:1 in light, and the boxes of a table
        those of Qt, all but unseen in dark.
        """
        colors = tokens.theme("blue", scheme)
        design_theme.apply(qapp, colors)
        table = QTableWidget(1, 1)
        item = QTableWidgetItem()
        item.setCheckState(Qt.CheckState.Unchecked)
        table.setItem(0, 0, item)
        listing = QListWidget()
        listing.addItem("")
        listing.item(0).setCheckState(Qt.CheckState.Unchecked)
        for widget in (QCheckBox(), QRadioButton(), listing, table):
            widget.resize(120, 60)
            image = widget.grab().toImage()
            drawn = {
                image.pixelColor(x, y).name()
                for x in range(image.width())
                for y in range(image.height())
            }
            assert colors.faint in drawn, type(widget).__name__
        assert tokens.contrast(colors.faint, colors.field) >= 3

    def test_a_refusal_stays_in_the_red_of_the_mode(self, window: MainWindow) -> None:
        """A message written in the dark mode stayed in its red once the light one was chosen."""
        tracks = TrackTable()
        tracks.show_message("Code de langue refusé", error=True)
        for mode, colors in (("dark", DARK), ("light", LIGHT), ("dark", DARK)):
            window.set_appearance(mode)
            tracks.message.ensurePolished()
            ink_of_words = tracks.message.palette().color(QPalette.ColorRole.WindowText)
            assert ink_of_words.name() == colors.danger, mode
        tracks.show_message("1 fichier de sous-titres ajouté.")
        tracks.message.ensurePolished()
        ink_of_words = tracks.message.palette().color(QPalette.ColorRole.WindowText)
        assert ink_of_words.name() == DARK.text  # no color of its own any more

    def test_the_note_of_a_menu_of_another_size_follows_the_style_sheet(
        self, qapp: QApplication, window: MainWindow
    ) -> None:
        notes = window._props.findChildren(QLabel, "menu-size-note")
        assert notes and notes[0].property("role") == "danger"
        assert not notes[0].styleSheet()  # no color of its own
        window.set_appearance("light")
        assert f'QLabel[role="danger"] {{ color: {LIGHT.danger}; }}' in qapp.styleSheet()

    def test_the_size_of_a_menu_does_not_look_like_a_field(self, window: MainWindow) -> None:
        """It is shown, not chosen: no frame, and no room left of the words that a frame needs."""
        size = window._props.findChildren(QLabel, "menu-size")[0]
        size.ensurePolished()
        assert size.contentsMargins().left() == 0

    def test_the_size_of_a_menu_stays_on_one_line_where_it_fits(self, window: MainWindow) -> None:
        """A label with a frame indents its words by itself: they wrapped to two lines where one
        holds them, and the value sat lower than its name."""
        size = window._props.findChildren(QLabel, "menu-size")[0]
        size.ensurePolished()
        metrics = size.fontMetrics()
        width = metrics.horizontalAdvance(size.text()) + 4
        assert size.heightForWidth(width) < 2 * metrics.lineSpacing()


# --------------------------------------------------------------------------- #
# Everything that is drawn again
# --------------------------------------------------------------------------- #
def drawings(window: MainWindow) -> dict[str, tuple[bool, bytes]]:
    """Every icon that the window shows, by where it is: whether it is the same in the two modes
    by design, and its pixels.
    """
    found: dict[str, tuple[bool, bytes]] = {}
    counts: dict[str, int] = {}

    def add(label: str, icon: QIcon, *, same: bool = False) -> None:
        counts[label] = counts.get(label, 0) + 1
        pixels = bytes(icon.pixmap(QSize(24, 24)).toImage().constBits())
        found[f"{label} #{counts[label]}"] = (same, pixels)

    for button in window.findChildren(QAbstractButton):
        if button.icon().isNull():
            continue
        parent = button.parentWidget()
        same = (
            button.property("variant") == "primary"  # white words on the main color, in both modes
            or button.objectName() == "paletteSwatch"  # the colors of the menu
            or isinstance(parent, QLineEdit)  # the cross that Qt draws in a field
        )
        name = button.objectName() or button.accessibleName() or button.toolTip()[:30]
        add(f"{type(button).__name__}[{name}] in {type(parent).__name__}", button.icon(), same=same)
    for field in window.findChildren(QLineEdit):
        for action in field.actions():
            add(f"field[{field.objectName() or field.placeholderText()[:20]}]", action.icon())
    swatches = set(window.accent_actions.values())  # the colors to choose from
    seen: set[int] = set()
    for menu in window.findChildren(QMenu):
        for action in menu.actions():
            if id(action) in seen or action.icon().isNull():
                continue
            seen.add(id(action))
            add(
                f"{menu.title() or menu.objectName()}/{action.text()}",
                action.icon(),
                same=action in swatches,
            )
    for action in window.actions():
        if not action.icon().isNull() and id(action) not in seen:
            add(f"action {action.text()}", action.icon())
    return found


class TestEverythingIsDrawnAgain:
    def unchanged(self, window: MainWindow) -> tuple[list[str], int]:
        """The icons that the switch to light left as they were (apart from those that are the
        same by design), and how many were compared.
        """
        window.set_appearance("dark")
        QApplication.processEvents()
        dark = drawings(window)
        window.set_appearance("light")
        QApplication.processEvents()
        light = drawings(window)
        assert dark.keys() == light.keys()
        stale = [
            name for name, (same, pixels) in dark.items() if not same and pixels == light[name][1]
        ]
        return stale, len(dark)

    def test_the_icons_of_the_window_follow_the_mode(self, window: MainWindow) -> None:
        stale, compared = self.unchanged(window)
        assert compared > 150  # the title bar, the toolbar, the panels, the lists, the commands
        assert stale == []

    def test_those_of_the_file_view_follow_it_too(self, window: MainWindow) -> None:
        window.open_backstage(HOME)
        QApplication.processEvents()
        stale, compared = self.unchanged(window)
        assert compared > 150
        assert stale == []

    def test_a_window_opened_in_light_has_the_icons_of_light(
        self, qapp: QApplication, sample_project: Project, store: SettingsStore
    ) -> None:
        first = make_window(sample_project, store)
        first.set_appearance("light")
        QApplication.processEvents()
        light = drawings(first)
        first.close()
        second = make_window(sample_project, store)  # opened in the mode that was kept
        again = drawings(second)
        assert tokens.current() == LIGHT
        assert {
            name for name in light if light[name][1] != again.get(name, (False, b""))[1]
        } == set()

    def test_every_widget_that_draws_itself_is_told(
        self, qapp: QApplication, window: MainWindow
    ) -> None:
        told: list[str] = []

        class Probe(QLabel):
            def restyle(self) -> None:
                told.append("probe")

        probe = Probe(window)
        window.set_appearance("light")
        assert told == ["probe"]
        probe.deleteLater()

    def test_the_close_button_of_a_dialog_turns_white_under_the_pointer(
        self, window: MainWindow
    ) -> None:
        button = window_button("window_close", "Fermer", close=True)
        other = window_button("minimize", "Réduire")  # the others stay as they are
        for each in (button, other):
            each.setParent(window)  # deleted with the window, and told of the colors meanwhile
        assert drawn_in(button.icon(), DARK.text_soft)
        window.set_appearance("light")
        assert drawn_in(button.icon(), LIGHT.text_soft)  # the cross is dark on the pale bar
        here = QPointF(5, 5)
        button.enterEvent(QEnterEvent(here, here, here))
        assert drawn_in(button.icon(), LIGHT.accent_text)  # white on the red of the button
        button.leaveEvent(QEvent(QEvent.Type.Leave))
        assert drawn_in(button.icon(), LIGHT.text_soft)
        other.enterEvent(QEnterEvent(here, here, here))
        assert drawn_in(other.icon(), LIGHT.text_soft)

    def test_a_switch_of_the_mode_keeps_the_text_of_the_search(self, window: MainWindow) -> None:
        search = window._header.findChild(CommandSearch)
        assert search is not None
        search.setText("zoom")
        window.set_appearance("light")
        assert search.text() == "zoom"


# --------------------------------------------------------------------------- #
# The mode of the system
# --------------------------------------------------------------------------- #
class TestSystem:
    def test_the_window_takes_the_mode_of_the_system(
        self,
        qapp: QApplication,
        sample_project: Project,
        store: SettingsStore,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(design_theme, "system_scheme", lambda: "light")
        store.set_appearance("system")
        window = make_window(sample_project, store)
        assert tokens.current() == LIGHT
        assert checked(window) == ["system"]

    def test_it_follows_the_system_when_that_changes(
        self, window: MainWindow, store: SettingsStore, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        system = ["dark"]
        monkeypatch.setattr(design_theme, "system_scheme", lambda: system[0])
        window.set_appearance("system")
        assert tokens.current() == DARK and read_settings(store.path).appearance == "system"
        hints = QGuiApplication.styleHints()
        system[0] = "light"
        hints.colorSchemeChanged.emit(Qt.ColorScheme.Light)
        assert tokens.current() == LIGHT
        system[0] = "dark"
        hints.colorSchemeChanged.emit(Qt.ColorScheme.Dark)
        assert tokens.current() == DARK

    @pytest.mark.parametrize("chosen", ["dark", "light"])
    def test_a_mode_that_was_chosen_does_not_follow_the_system(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch, chosen: str
    ) -> None:
        window.set_appearance(chosen)
        kept = tokens.current()
        other = "dark" if chosen == "light" else "light"
        monkeypatch.setattr(design_theme, "system_scheme", lambda: other)
        QGuiApplication.styleHints().colorSchemeChanged.emit(
            Qt.ColorScheme.Dark if other == "dark" else Qt.ColorScheme.Light
        )
        assert tokens.current() == kept

    def test_the_main_color_is_kept_when_the_system_changes(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window.set_accent("purple")
        monkeypatch.setattr(design_theme, "system_scheme", lambda: "light")
        window.set_appearance("system")
        assert tokens.current() == tokens.theme("purple", "light")


# --------------------------------------------------------------------------- #
# The Preferences
# --------------------------------------------------------------------------- #
class TestPreferences:
    @pytest.fixture
    def dialog_of(self, monkeypatch: pytest.MonkeyPatch) -> None:
        dialog_class = partial(PreferencesDialog, inspect=lambda folder: [])  # no ffmpeg run
        monkeypatch.setattr(main_window_module, "PreferencesDialog", dialog_class)

    def test_the_dialog_offers_the_three_appearances(
        self, qapp: QApplication, store: SettingsStore
    ) -> None:
        dialog = PreferencesDialog(store, inspect=lambda folder: [])
        combo = dialog.appearance_combo
        assert [combo.itemData(row) for row in range(combo.count())] == list(APPEARANCES)
        assert [combo.itemText(row) for row in range(combo.count())] == [
            tr(APPEARANCE_NAMES[key]) for key in APPEARANCES
        ]
        assert dialog.chosen_appearance() == "system"  # what the window is without a choice
        store.set_appearance("dark")
        again = PreferencesDialog(store, inspect=lambda folder: [])
        assert again.chosen_appearance() == "dark"

    def test_accepting_keeps_the_choice_and_nothing_else_changes(
        self, qapp: QApplication, store: SettingsStore
    ) -> None:
        dialog = PreferencesDialog(store, inspect=lambda folder: [])
        dialog.appearance_combo.setCurrentIndex(dialog.appearance_combo.findData("light"))
        dialog.accept()
        assert read_settings(store.path).appearance == "light"
        assert store.settings.accent is None  # the main color was not asked about

    def test_leaving_the_choice_as_it_is_writes_nothing(
        self, qapp: QApplication, store: SettingsStore
    ) -> None:
        dialog = PreferencesDialog(store, inspect=lambda folder: [])
        dialog.accept()
        assert store.settings.appearance is None

    @pytest.mark.usefixtures("dialog_of")
    def test_the_window_changes_at_once(self, window: MainWindow) -> None:
        dialog = window.edit_preferences()
        assert isinstance(dialog, PreferencesDialog)
        dialog.appearance_combo.setCurrentIndex(dialog.appearance_combo.findData("light"))
        dialog.accept()
        assert tokens.current() == LIGHT
        assert checked(window) == ["light"]


def test_the_widgets_are_listed_with_the_collector_off(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    # before Python 3.12 it could start while the list is made and destroy a widget still to be
    # listed, which corrupted the memory of the application
    asked: list[bool] = []

    def every_widget() -> list[QWidget]:
        asked.append(gc.isenabled())
        return []

    monkeypatch.setattr(design_theme, "QApplication", SimpleNamespace(allWidgets=every_widget))
    design_theme.restyle_all()
    assert asked == [False]
    assert gc.isenabled()
