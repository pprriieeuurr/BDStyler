"""Qt utilities: whether a picture of the menus can be read, as it will be to draw them, the label
that keeps the room for all its text, and the one that wraps the name of a file."""

from __future__ import annotations

import random
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6 import QtGui
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QClipboard, QColor, QContextMenuEvent, QImage, QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFormLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from bdstyler.gui import qt_utils
from bdstyler.gui.design.widgets import ElidedLabel
from bdstyler.gui.qt_utils import (
    BreakableLabel,
    WrappedLabel,
    breakable,
    load_pixmap,
    picture_readable,
    plain_tooltip,
)


def save_picture(path: Path, image_format: str) -> bytes:
    """A picture of noise, so that its data is not tiny: returns the bytes written."""
    noise = random.Random(7)
    image = QImage(64, 48, QImage.Format.Format_RGB32)
    for y in range(image.height()):
        for x in range(image.width()):
            image.setPixelColor(x, y, QColor.fromRgb(noise.randrange(0x1000000)))
    assert image.save(str(path), image_format)
    return path.read_bytes()


@pytest.mark.parametrize(("name", "image_format"), [("fond.png", "PNG"), ("fond.jpg", "JPG")])
def test_a_picture_can_be_read(tmp_path: Path, name: str, image_format: str) -> None:
    path = tmp_path / name
    save_picture(path, image_format)
    assert picture_readable(path)


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(lambda png: png[: len(png) // 2], id="cut in half"),
        pytest.param(lambda png: b"factice", id="not a picture"),
        pytest.param(lambda png: b"", id="empty"),
    ],
)
def test_a_damaged_file_cannot(tmp_path: Path, damage: Callable[[bytes], bytes]) -> None:
    path = tmp_path / "fond.png"
    png = save_picture(path, "PNG")
    path.write_bytes(damage(png))
    assert not picture_readable(path)


def test_nor_a_missing_one(tmp_path: Path) -> None:
    assert not picture_readable(tmp_path / "absente.png")


def test_nor_a_name_that_cannot_be_one(qapp: QApplication, tmp_path: Path) -> None:
    """A project file edited by hand can hold a null character in a path; it names no file."""
    path = tmp_path / "ab\0sente.png"
    assert not picture_readable(path)
    assert load_pixmap(path) is None


def test_the_answer_follows_the_file(tmp_path: Path) -> None:
    path = tmp_path / "fond.png"
    path.write_bytes(b"factice")
    assert not picture_readable(path)
    png = save_picture(path, "PNG")  # replaced by a picture: read again
    assert picture_readable(path)
    path.write_bytes(png[: len(png) // 2])
    assert not picture_readable(path)


def test_as_the_menus_draw_it(qapp: QApplication, tmp_path: Path) -> None:
    """What ``picture_readable`` announces is what ``load_pixmap`` will get."""
    good = tmp_path / "bonne.png"
    png = save_picture(good, "PNG")
    cut = tmp_path / "coupee.png"
    cut.write_bytes(png[: len(png) // 2])
    fake = tmp_path / "fausse.png"
    fake.write_bytes(b"factice")
    for path in (good, cut, fake, tmp_path / "absente.png"):
        assert picture_readable(path) == (load_pixmap(path) is not None), path.name


class TestWrappedLabel:
    TEXT = "Un texte assez long pour passer à la ligne dans une fenêtre étroite, " * 3

    @staticmethod
    def hosted(label: QLabel, width: int, height: int) -> QWidget:
        host = QWidget()
        QVBoxLayout(host).addWidget(label)
        host.resize(width, height)
        host.show()
        QApplication.processEvents()
        return host

    def test_it_wraps_and_asks_for_the_height_of_its_text_at_its_width(
        self, qapp: QApplication
    ) -> None:
        label = WrappedLabel(self.TEXT)
        host = self.hosted(label, 300, 400)
        assert label.wordWrap()
        wide = label.minimumSizeHint().height()
        assert wide == label.heightForWidth(label.width()) > label.fontMetrics().height()
        host.resize(150, 400)  # narrower: more lines
        QApplication.processEvents()
        assert label.minimumSizeHint().height() == label.heightForWidth(label.width()) > wide
        host.resize(600, 400)  # wider: the room is given back
        QApplication.processEvents()
        assert label.minimumSizeHint().height() < label.heightForWidth(150)

    def test_a_window_shorter_than_its_text_is_made_as_high_as_it_needs(
        self, qapp: QApplication
    ) -> None:
        label = WrappedLabel(self.TEXT)
        host = self.hosted(label, 300, 20)  # asks for less than the label needs
        assert host.height() >= label.heightForWidth(label.width())
        assert label.height() >= label.heightForWidth(label.width())  # none of it is cut

    def test_a_label_of_qt_is_cut_in_the_same_window(self, qapp: QApplication) -> None:
        # what this label is for: the label of Qt, in the same too-short window, is given less
        plain = QLabel(self.TEXT)
        plain.setWordWrap(True)
        host = self.hosted(plain, 300, 20)
        assert plain.height() < plain.heightForWidth(plain.width()) and host.isVisible()


class TestBreakableLabel:
    """It breaks the name of a file, one long word, at places that no copy of the name may keep."""

    NAME = "Vacances.En.Bretagne.2026.Episode.03.Le.Phare.1080p.BluRay.x265.10bit.DTS.mkv"
    LEFT = Qt.MouseButton.LeftButton
    NO_KEYS = Qt.KeyboardModifier.NoModifier
    SHIFT = Qt.KeyboardModifier.ShiftModifier

    @pytest.fixture
    def label(self, qapp: QApplication) -> Iterator[BreakableLabel]:
        """On several lines, and its text can be selected."""
        label = BreakableLabel()
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setText(self.NAME)
        label.resize(160, label.heightForWidth(160))
        label.show()
        qapp.processEvents()
        yield label
        label.close()

    @staticmethod
    def on_line(label: QLabel, line: int) -> QPoint:
        """A place of the line of that number, the first one being 0."""
        height = label.fontMetrics().lineSpacing()
        return QPoint(30, line * height + height // 2)

    @staticmethod
    def right_click(label: QLabel) -> dict[str, Callable[[], None]]:
        """The entries that can be chosen in the menu that opens, and what chooses each."""
        at = label.rect().center()
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, at, label.mapToGlobal(at))
        QApplication.sendEvent(label, event)
        menu = label.findChildren(QMenu)[-1]
        entries = {action.text(): action.trigger for action in menu.actions() if action.isEnabled()}
        menu.close()
        return entries

    def test_it_wraps_where_a_label_of_qt_does_not(self, label: BreakableLabel) -> None:
        plain = QLabel(self.NAME)
        plain.setWordWrap(True)
        assert label.minimumSizeHint().width() < plain.minimumSizeHint().width() / 2
        assert label.text() == label.accessibleName() == self.NAME

    def test_every_line_has_its_room_when_the_name_changes(self, qapp: QApplication) -> None:
        """In the form of a panel that scrolls, that of a title: another title is chosen."""
        content, form = QWidget(), QWidget()
        label = BreakableLabel()
        QFormLayout(form).addRow("Fichier", label)
        column = QVBoxLayout(content)
        column.addWidget(form)
        column.addStretch()
        panel = QScrollArea()
        panel.setWidgetResizable(True)
        panel.setWidget(content)
        panel.show()
        cut, hints_too_low = [], 0
        for width in range(180, 420, 20):
            panel.resize(width, 400)
            for name in ("Film.mkv", self.NAME * 2):
                label.setText(name)
                for _ in range(6):  # the height goes up from a layout to the one that holds it
                    qapp.processEvents()
            needed = label.heightForWidth(label.width())
            hints_too_low += label.sizeHint().height() < needed
            if label.height() < needed:
                cut.append(f"{width} px: {label.height()} of {needed}")
        assert hints_too_low  # what the form goes by: or this test would show nothing
        assert not cut

    @pytest.mark.parametrize(
        "name",
        [
            NAME,
            "\U0001f3ac" * 30 + ".mkv",  # each is two for Qt
            "Un\u200bdeux" + "V" * 30 + ".mkv",  # one of those places is in the name itself
            "Un\ndeux.mkv",  # Linux accepts it
            "Le film\xa0: la suite.mkv",  # a space that a label of Qt would copy as another one
        ],
        ids=["long", "emoji", "zero-width space", "line break", "no-break space"],
    )
    def test_the_menu_of_the_right_button_copies_the_name_as_it_is_written(
        self, label: BreakableLabel, offscreen_clipboard: QClipboard, name: str
    ) -> None:
        label.setText(name)
        entries = self.right_click(label)
        assert list(entries) == ["&Tout sélectionner"]  # nothing to copy yet
        entries["&Tout sélectionner"]()
        self.right_click(label)["&Copier"]()
        assert offscreen_clipboard.text() == name

    def test_it_selects_all_of_a_name_that_python_could_not_decode(
        self, label: BreakableLabel
    ) -> None:
        label.setText("\udce9t\udce9.mkv")  # "été.mkv", from a disk written long ago, on Linux
        self.right_click(label)["&Tout sélectionner"]()
        assert QLabel.selectedText(label) == QLabel.text(label) != ""

    def test_a_part_of_it_is_copied_as_it_is_written_too(
        self, label: BreakableLabel, offscreen_clipboard: QClipboard
    ) -> None:
        label.setSelection(0, len("Vacances.") + 1 + len("En"))  # 1: where a line may end
        label.copy()
        assert offscreen_clipboard.text() == label.selectedText() == "Vacances.En"

    def test_so_is_what_the_middle_button_pastes(
        self, label: BreakableLabel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Linux: a text can be pasted as soon as it is selected."""
        offered: list[tuple[str, QClipboard.Mode]] = []
        clipboard = SimpleNamespace(
            supportsSelection=lambda: True, setText=lambda *said: offered.append(said)
        )
        application = SimpleNamespace(clipboard=lambda: clipboard)
        monkeypatch.setattr(qt_utils, "QGuiApplication", application)
        QTest.keyClick(label, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        assert offered == [(self.NAME, QClipboard.Mode.Selection)]
        label.setSelection(0, 1)
        QTest.mouseClick(label, self.LEFT, self.SHIFT, self.on_line(label, 1))
        part = label.selectedText()
        assert part.startswith("Vacances.En.") and part in self.NAME
        assert offered[1:] == [(part, QClipboard.Mode.Selection)]
        QTest.mouseClick(label, self.LEFT, self.NO_KEYS, self.on_line(label, 1))
        assert not label.hasSelectedText()
        assert len(offered) == 2  # with nothing selected, what was there is still to paste

    def test_a_press_on_what_is_selected_starts_another_selection(
        self, label: BreakableLabel
    ) -> None:
        """A label of Qt would drag it, with the places where it breaks."""
        label.select_all()
        QTest.mousePress(label, self.LEFT, self.NO_KEYS, self.on_line(label, 1))
        assert not label.hasSelectedText()
        QTest.mouseRelease(label, self.LEFT, self.NO_KEYS, self.on_line(label, 1))

    def test_shift_and_a_press_extend_it(self, label: BreakableLabel) -> None:
        label.setSelection(4, 1)
        QTest.mouseClick(label, self.LEFT, self.SHIFT, self.on_line(label, 1))
        assert label.selectedText().startswith("nces.En.")

    def test_one_whose_text_cannot_be_selected_has_no_menu(self, qapp: QApplication) -> None:
        label = BreakableLabel()
        label.setText(self.NAME)
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(5, 5), QPoint(5, 5))
        label.contextMenuEvent(event)
        assert not event.isAccepted()  # it is for what holds the label
        assert not label.findChildren(QMenu)


def shown(tooltip: str) -> list[str]:
    """The lines that Qt shows for ``tooltip``, as it reads it."""
    document = QTextDocument()
    document.setHtml(tooltip)
    return re.split("[\n\u2028]", document.toPlainText())


@pytest.mark.parametrize(
    "lines",
    [
        ["Film — analysé", "Vidéo : H.264 High@4.1"],
        ["<b>Film</b> — analysé", "Vidéo : H.264"],
        ["Film <1> — vidéo absente", "a & b", "l'un « ou » l'autre"],
        ["<img src='x.png'>", "</qt><h1>Titre</h1>"],
    ],
)
def test_a_tooltip_shows_its_lines_as_they_are_written(
    qapp: QApplication, lines: list[str]
) -> None:
    tooltip = plain_tooltip(*lines)
    assert QtGui.Qt.mightBeRichText(tooltip)  # said to be rich text: Qt need not guess
    assert shown(tooltip) == lines


@pytest.mark.parametrize("start", ["Film", "Film <1>", "<b>Film</b>", "<img src='x.png'>"])
def test_the_tooltip_of_a_label_cut_short_shows_its_text_as_written(
    qapp: QApplication, start: str
) -> None:
    text = " ".join([start, *["long"] * 40])
    label = ElidedLabel()
    label.resize(60, 20)
    label.setText(text)
    assert QLabel.text(label).endswith("…")
    if QtGui.Qt.mightBeRichText(text):
        assert shown(label.toolTip()) == [text]
    else:
        assert label.toolTip() == text


def test_only_the_long_words_of_a_text_get_places_to_break(qapp: QApplication) -> None:
    short = "Il manque C:\\Videos\\a.mkv"
    assert breakable(short) == short
    long = "D:\\Photos\\" + "VacancesEnBretagne" * 3 + "\\vignette.png"
    assert breakable(long).replace("\u200b", "") == long
    assert "\u200b" in breakable(long)


def test_a_line_break_inside_a_line_of_a_tooltip_stays_one(qapp: QApplication) -> None:
    assert shown(plain_tooltip("un\ndeux", "trois")) == ["un", "deux", "trois"]
