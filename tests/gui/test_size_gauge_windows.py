"""The size gauges in the two windows: where they are, what they show, how they follow the
project, what choosing in them does and when they cannot choose.

The gauge on its own is in ``test_size_gauge.py``. Never click a gauge (its menu opens at once and
waits for a choice): the choices are the actions of its menu, triggered.
"""

from __future__ import annotations

import copy
import math
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QFontMetricsF, QImage, QStatusTipEvent
from PySide6.QtWidgets import QApplication, QLabel, QSizePolicy, QStatusBar, QWidget

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, PlanError, WriteOptions, WriteResult, compile_project
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core import pipeline
from bdstyler.core.media_import import Analysis
from bdstyler.core.pipeline import DiscUsage, UsageLevel, usage_lines
from bdstyler.core.settings import LEGACY_INTERFACE, MODERN_INTERFACE, SettingsStore
from bdstyler.core.slots import empty_slots
from bdstyler.core.templates import templates
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.project_tree import ProjectTree
from bdstyler.gui.size_gauge import SizeGauge, StatusRoom
from bdstyler.gui.switching import InterfaceSwitcher
from bdstyler.i18n import format_size, tr
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    DiscType,
    MediaInfo,
    MenuMusic,
    Project,
    Rect,
    VideoQuality,
    VideoStreamInfo,
)
from bdstyler.tasks import CancelCheck, ProgressCallback, TaskContext

# The sample project cites videos and a picture: the dialog that checks them finds them.
pytestmark = pytest.mark.usefixtures("sample_media")

BD25, BD50 = DiscType.BD25, DiscType.BD50
STANDARD, HIGH, FIT = VideoQuality.STANDARD, VideoQuality.HIGH, VideoQuality.FIT
#: The caution that goes with a disc nearly full.
CAUTION = "Aucun disque rempli presque à sa capacité n'a encore été gravé : gardez de la marge."
LOCK = "Le disque et la vidéo ne se changent pas pendant que la fenêtre de compilation est ouverte."
HINT = "Cliquez pour choisir le disque et la qualité de la vidéo."
LANGUAGES = ("fr", "en", "de", "es", "it")
#: Widths to give a window, from one that no window can have to one that holds everything.
WIDTHS = (300, 700, 760, 800, 850, 900, 950, 1000, 1100, 1400)


# --------------------------------------------------------------------------- #
# Helpers and fixtures
# --------------------------------------------------------------------------- #
def info(seconds: float, path: Path = Path("film.mkv")) -> MediaInfo:
    """The analysis of a compliant video of that many seconds."""
    return MediaInfo(
        path=path,
        duration_ms=round(seconds * 1000),
        video=VideoStreamInfo(
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
    )


def analyze(project: Project, *seconds: float) -> None:
    for title, length in zip(project.titles, seconds, strict=True):
        title.media = info(length, title.source_path or Path("film.mkv"))


class BlockingWriter:
    """The sizes of the real writer; writing lasts until it is stopped."""

    name = "bloquant"

    def __init__(self) -> None:
        self._sizes = BdmvkitWriter()

    def missing_requirements(self) -> list[str]:
        return []

    def unsupported(self, plan: DiscPlan) -> list[str]:
        return []

    def size_bound(self, plan: DiscPlan) -> int | None:
        return self._sizes.size_bound(plan)

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return self._sizes.video_rates(plan)

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        (out_dir / "BDMV").mkdir(parents=True)
        context = TaskContext(progress, cancel)
        deadline = time.monotonic() + 20  # safety net: a test never stays blocked
        while time.monotonic() < deadline:
            context.report("Encodage", 0.1)  # raises when the compilation is stopped
            time.sleep(0.005)
        return WriteResult(disc_dir=out_dir, clips=())


def process_until(condition: Callable[[], bool], timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timeout exceeded"
        QApplication.processEvents()
        time.sleep(0.005)


def checks(dialog: CompileDialog) -> list[str]:
    return [dialog.checks_list.item(row).text() for row in range(dialog.checks_list.count())]


def make_window(cls: type[MainWindow], project: Project, tmp_path: Path) -> MainWindow:
    """A window on ``project``, shown, which asks nothing and keeps nothing on the system."""
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    window = cls(ProjectDocument(project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


def settle(window: MainWindow) -> None:
    """Lets the pause after the last change end, as the timer does, without waiting for it."""
    assert window._size_timer.isActive(), "nothing asked for the gauges to be computed again"
    window._size_timer.timeout.emit()
    assert not window._size_timer.isActive()


def fresh(window: MainWindow) -> DiscUsage:
    return pipeline.disc_usage(window.document.project, writer=window.disc_writer())


def checked(gauge: SizeGauge) -> dict[tuple[str, str], bool]:
    return {key: action.isChecked() for key, action in gauge.choice_actions.items()}


def assert_shows_the_project(window: MainWindow) -> None:
    """Every gauge of the window shows what a gauge shows of the usage of the project now."""
    usage = fresh(window)
    assert window._disc_usage == usage
    reference = SizeGauge()
    reference.set_usage(usage)
    assert len(window._size_gauges) == 2
    for gauge in window._size_gauges:
        assert (gauge.text(), gauge.toolTip()) == (reference.text(), reference.toolTip())
        assert checked(gauge) == checked(reference)
    reference.deleteLater()


def squeezed(status: QStatusBar) -> list[str]:
    """What the status bar gives less than the minimum it asks for: a button whose text is cut,
    a zoom slider that overlaps its buttons.
    """
    return [
        f"{type(each).__name__} {each.objectName()}: {each.width()} < {minimum}"
        for each in status.findChildren(QWidget)
        if each.isVisible() and each.width() < (minimum := each.minimumSizeHint().width())
    ]


def on_the_right(status: QStatusBar, *, but: QWidget | None = None) -> list[QWidget]:
    """The widgets of the bar that stay while it shows a message (the permanent ones), but one."""
    return [
        each
        for each in status.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
        if each is not but and each.isVisibleTo(status) and not each.isWindow()
    ]


def message_width(status: QStatusBar, message: str) -> int:
    """What the bar needs to say ``message`` whole: its text, 6 px on its left and 2 px before the
    first widget on its right (``test_the_room_of_a_message_is_what_the_bar_paints`` checks the 8).
    """
    return math.ceil(QFontMetricsF(status.font()).horizontalAdvance(message)) + 8


def message_is_whole(status: QStatusBar) -> bool:
    """The message of the bar is shown whole: it ends before the first widget on its right."""
    return message_width(status, status.currentMessage()) <= min(
        each.x() for each in on_the_right(status)
    )


def a_message_of(status: QStatusBar, width: int) -> str:
    """The longest message of letters that the bar shows whole in ``width`` pixels."""
    message = "W"
    while message_width(status, message + "W") <= width:
        message += "W"
    return message


def ink_right(image: QImage, limit: int) -> int:
    """The last column before ``limit`` where something other than the background is painted,
    below and above the edges of the bar (a style may draw a line there)."""
    background = image.pixel(2, image.height() // 2)
    for x in range(limit - 1, -1, -1):
        if any(image.pixel(x, y) != background for y in range(4, image.height() - 4)):
            return x
    return -1


def takes_of(window: MainWindow) -> int:
    """What the gauge of the status bar takes in it: its width and the space beside it."""
    return window._status_gauge.sizeHint().width() + window.statusBar().layout().spacing()


def y_in(widget: QWidget, parent: QWidget) -> int:
    """Where ``widget`` starts, from the top of ``parent``."""
    return widget.mapTo(parent, QPoint(0, 0)).y()


def assert_locked_shows_the_project(window: MainWindow) -> None:
    """Locked or not, the gauges show the numbers of the project; only the choice is taken away."""
    usage = fresh(window)
    reference = SizeGauge()
    reference.set_usage(usage)
    for gauge in window._size_gauges:
        assert gauge.text() == reference.text()
        assert gauge.tip_lines()[:-1] == reference.tip_lines()[:-1]
    reference.deleteLater()


@pytest.fixture
def project(sample_project: Project) -> Project:
    """The sample project, its two titles analysed: 1 h 30 and 20 min."""
    analyze(sample_project, 5400, 1200)
    return sample_project


@pytest.fixture
def legacy(qapp: QApplication, project: Project, tmp_path: Path) -> MainWindow:
    return make_window(MainWindow, project, tmp_path)


@pytest.fixture
def modern(qapp: QApplication, project: Project, tmp_path: Path) -> ModernWindow:
    window = make_window(ModernWindow, project, tmp_path)
    assert isinstance(window, ModernWindow)
    return window


@pytest.fixture(params=["legacy", "modern"])
def window(request: pytest.FixtureRequest) -> MainWindow:
    """Each window in turn: what both must do."""
    found: MainWindow = request.getfixturevalue(request.param)
    return found


# --------------------------------------------------------------------------- #
class TestPlace:
    def test_each_window_has_two_gauges_it_feeds(self, window: MainWindow) -> None:
        assert len(window._size_gauges) == 2
        assert len({id(gauge) for gauge in window._size_gauges}) == 2
        for gauge in window._size_gauges:
            assert gauge.isVisible() and gauge.text().startswith("≤")
        assert_shows_the_project(window)

    def test_the_legacy_status_bar_has_one_before_its_labels(self, legacy: MainWindow) -> None:
        status = legacy.statusBar()
        assert status.findChildren(SizeGauge) == [legacy._status_gauge]
        gauge = legacy._status_gauge
        assert gauge.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Fixed
        x = gauge.mapTo(status, QPoint(0, 0)).x()
        for label in (legacy._selection_label, legacy._cursor_label, legacy._zoom_label):
            assert x + gauge.width() <= label.mapTo(status, QPoint(0, 0)).x()

    def test_the_legacy_project_dock_has_one_above_the_tree(self, legacy: MainWindow) -> None:
        dock = legacy._tree_dock
        assert dock.objectName() == "dock-project"  # the layouts that were saved keep working
        [gauge] = dock.findChildren(SizeGauge)
        assert isinstance(legacy._tree, ProjectTree) and gauge is not legacy._status_gauge
        assert gauge.parentWidget() is legacy._tree.parentWidget() is dock.widget()
        assert y_in(gauge, dock) + gauge.height() <= y_in(legacy._tree, dock)
        assert gauge.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
        toggle = dock.toggleViewAction()  # the View menu still hides and shows the dock
        toggle.trigger()
        assert not dock.isVisible() and not gauge.isVisible()
        toggle.trigger()
        assert dock.isVisible() and gauge.isVisible()

    def test_the_modern_status_bar_has_one_left_of_the_zoom_controls(
        self, modern: ModernWindow
    ) -> None:
        status = modern.statusBar()
        assert status.findChildren(SizeGauge) == [modern._status_gauge]
        gauge, controls = modern._status_gauge, modern._zoom_controls
        assert gauge.mapTo(status, QPoint(0, 0)).x() + gauge.width() <= (
            controls.mapTo(status, QPoint(0, 0)).x()
        )
        # What the status bar must not do when a status tip comes stays: the controls are as
        # wide as their contents, never stretched.
        policy = controls.sizePolicy()
        assert (policy.horizontalPolicy(), policy.verticalPolicy()) == (
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Preferred,
        )

    def test_the_modern_pane_has_one_in_the_titles_section(self, modern: ModernWindow) -> None:
        pane = modern._navigation
        gauge = pane.size_gauge
        assert gauge in modern._size_gauges and gauge is not modern._status_gauge
        assert gauge.isVisible() and pane.isAncestorOf(gauge)
        assert y_in(pane.titles_label, pane) < y_in(gauge, pane) < y_in(pane.video_list, pane)
        assert y_in(pane.menu_list, pane) < y_in(pane.titles_label, pane)
        assert modern._tree is pane  # the pane is still what the window treats as its tree


class TestStatusBarRoom:
    """The gauge of the status bar has a width of its own: where the bar has no room for it beside
    the other widgets, it leaves (the one of the titles pane says the same) instead of squeezing
    their buttons, and the window is never narrower than what the bar needs without it.
    """

    @pytest.mark.parametrize("language_code", LANGUAGES)
    @pytest.mark.parametrize("cls", [MainWindow, ModernWindow], ids=["legacy", "modern"])
    def test_nothing_is_squeezed_at_any_width_in_any_language(
        self,
        qapp: QApplication,
        project: Project,
        tmp_path: Path,
        language: None,
        cls: type[MainWindow],
        language_code: str,
    ) -> None:
        i18n.install(language_code)
        window = make_window(cls, project, tmp_path)
        status, gauge = window.statusBar(), window._status_gauge
        for width in WIDTHS:
            window.resize(width, 700)  # a window is never narrower than its minimum
            for _ in range(3):
                QApplication.processEvents()
            where = (language_code, width, window.width())
            assert squeezed(status) == [], where
            takes = gauge.sizeHint().width() + status.layout().spacing()
            if gauge.isVisible():
                assert gauge.width() == gauge.sizeHint().width(), where
                assert window.width() >= status.minimumSizeHint().width(), where
            else:  # it left for want of room, not for nothing (a few pixels of play apart)
                assert window.width() < status.minimumSizeHint().width() + takes + 5, where

    def test_it_leaves_the_bar_that_has_no_room_and_comes_back_with_it(
        self, modern: ModernWindow
    ) -> None:
        status, gauge = modern.statusBar(), modern._status_gauge
        asked = status.minimumSizeHint().width()  # with the gauge, which is there
        assert gauge.isVisible() and asked > modern.minimumWidth()

        def widen(width: int) -> None:
            modern.resize(width, 700)
            for _ in range(3):
                QApplication.processEvents()
            assert modern.width() == width

        widen(asked - 1)
        assert not gauge.isVisible() and squeezed(status) == []
        modern._set_disc_field("disc_type", BD50)  # it keeps showing the project, hidden or not
        modern.update_size_gauge()
        widen(asked + 20)
        assert gauge.isVisible() and squeezed(status) == []
        assert_shows_the_project(modern)
        assert BD50.label in gauge.text()

    def test_the_window_is_never_narrower_than_the_bar_without_the_gauge(
        self, modern: ModernWindow
    ) -> None:
        status, gauge = modern.statusBar(), modern._status_gauge
        takes = gauge.sizeHint().width() + status.layout().spacing()
        assert gauge.isVisible()
        assert status.minimumWidth() == status.minimumSizeHint().width() - takes > 0
        modern.resize(10, 700)  # as narrow as it may be
        QApplication.processEvents()
        assert modern.width() >= status.minimumWidth() > 0
        assert not gauge.isVisible() and squeezed(status) == []

    @pytest.mark.parametrize("offset", [-60, -10, 5, 40])
    def test_a_status_tip_makes_it_neither_come_nor_go(
        self, modern: ModernWindow, offset: int
    ) -> None:
        """A tip hides the widgets on the left of the bar, which then asks for less: measured
        then, the gauge would come and go with every button that the pointer crosses. It goes
        for a tip only when the tip would be cut by it and is whole without it, and moves
        nothing else.
        """
        status, gauge, controls = modern.statusBar(), modern._status_gauge, modern._zoom_controls
        asked = status.minimumSizeHint().width()
        modern.resize(asked + offset, 700)
        for _ in range(3):
            QApplication.processEvents()
        watched = [gauge, *controls.findChildren(QWidget), modern._zoom_label]
        watched += [modern._cursor_label, modern._selection_label]

        def places() -> list[tuple[int, int, bool]]:
            QApplication.processEvents()
            return [
                (each.mapTo(status, QPoint(0, 0)).x(), each.width(), each.isVisible())
                for each in watched
            ]

        before = places()
        assert gauge.isVisible() == (offset >= 0)
        tip = modern.act_edit_view.statusTip()
        takes = gauge.sizeHint().width() + status.layout().spacing()
        # The tip is cut by the gauge, not by the bar, if it needs more than the room up to the
        # gauge but not more than the room that the gauge would leave.
        sent_away = (
            gauge.isVisible()
            and gauge.x() < message_width(status, tip) <= gauge.x() + takes  # the room up to it
        )
        QApplication.sendEvent(controls.edit_button, QStatusTipEvent(tip))  # as hovering does
        assert tip and status.currentMessage() == tip
        during = places()
        assert during[1:] == before[1:]  # nothing else moves
        assert during[0][:2] == before[0][:2]  # nor does the gauge, whether it shows or not
        assert during[0][2] == (before[0][2] and not sent_away)
        status.clearMessage()
        assert places() == before

    def test_the_room_of_a_message_is_what_the_bar_paints(self, qapp: QApplication) -> None:
        """What a bar keeps free around its message (6 px, then 2 px before its first widget on
        the right) is not something Qt tells: the bar paints a message, the gauge gives way to
        any that it would cut and that would be whole without it, and no message is shown cut
        when it could have been whole.
        """
        bar, reference = QStatusBar(), QStatusBar()  # the reference has room for any message
        gauge, beside = SizeGauge(), QLabel("0123456789")
        beside.setFixedWidth(160)
        bar.addPermanentWidget(gauge)
        bar.addPermanentWidget(beside)
        StatusRoom(bar, gauge)
        bar.resize(640, 28)
        reference.resize(1600, 28)
        for each in (bar, reference):
            each.show()
        QApplication.processEvents()
        takes = gauge.sizeHint().width() + bar.layout().spacing()
        room = beside.x() - 3  # the last column of a message that is not cut, without the gauge
        assert gauge.isVisible() and 0 < room - takes < bar.width()

        seen = set()
        letters = "iljt"  # narrow ones: the message grows by less than 4 pixels at a time
        for length in range(1, 400):
            message = "W" + "".join(letters[at % len(letters)] for at in range(length))
            if message_width(bar, message) < room - takes - 30:
                continue
            if message_width(bar, message) > room + 40:
                break
            bar.showMessage(message)
            reference.showMessage(message)
            QApplication.processEvents()
            whole_ink = ink_right(reference.grab().toImage(), reference.width() - 12)
            first = min(each.x() for each in on_the_right(bar))
            shown_ink = ink_right(bar.grab().toImage(), first - 2)
            whole = shown_ink == whole_ink
            where = (message_width(bar, message), first, whole_ink, shown_ink)
            if message_width(bar, message) <= first:
                assert whole, where  # what the bar says it keeps free, it keeps free
            if whole_ink <= room - 2:  # whole without the gauge, with two pixels to spare
                assert whole, where
            if whole_ink <= room - takes - 2:  # whole with it too: it stays
                assert gauge.isVisible(), where
            if not gauge.isVisible():
                assert whole, where  # it left to show the message whole
            seen.add((gauge.isVisible(), whole))
        assert seen == {(True, True), (False, True), (True, False)}
        bar.clearMessage()
        QApplication.processEvents()
        assert gauge.isVisible()
        for each in (bar, reference):
            each.deleteLater()

    @pytest.mark.parametrize("width", [1280, 1366])
    @pytest.mark.parametrize("language_code", LANGUAGES)
    @pytest.mark.parametrize("cls", [MainWindow, ModernWindow], ids=["legacy", "modern"])
    def test_the_keys_of_the_simulation_are_shown_whole(
        self,
        qapp: QApplication,
        project: Project,
        tmp_path: Path,
        language: None,
        cls: type[MainWindow],
        language_code: str,
        width: int,
    ) -> None:
        """The message of the simulation lasts as long as it does and ends with the key that leaves
        it: the gauge, beside the message, does not cut it where the bar has the room for it.
        """
        i18n.install(language_code)
        window = make_window(cls, project, tmp_path)
        window.resize(width, 800)
        QApplication.processEvents()
        window.act_simulation.setChecked(True)
        for _ in range(3):
            QApplication.processEvents()
        status = window.statusBar()
        assert status.currentMessage() == window._simulation_keys()
        assert message_is_whole(status), (language_code, width, window.width())
        assert squeezed(status) == []
        window.act_simulation.setChecked(False)
        for _ in range(3):
            QApplication.processEvents()
        assert not status.currentMessage() and window._status_gauge.isVisible()

    def test_a_message_that_it_cuts_sends_it_away_while_it_lasts(self, window: MainWindow) -> None:
        status, gauge = window.statusBar(), window._status_gauge
        takes = gauge.sizeHint().width() + status.layout().spacing()
        room = gauge.x()  # where the gauge starts: what a message may take is that and no more
        assert gauge.isVisible() and room > 0

        short = a_message_of(status, room)
        cut = a_message_of(status, room + takes)  # whole if the gauge were not there
        long = cut + "W"  # not whole whether it is there or not
        assert message_width(status, short) <= room < message_width(status, cut)
        assert room + takes < message_width(status, long)

        status.showMessage(short)  # what stays in the bar while it says something
        QApplication.processEvents()
        watched = [gauge, *on_the_right(status, but=gauge)]

        def places() -> list[tuple[int, int, bool]]:
            QApplication.processEvents()
            return [(each.x(), each.width(), each.isVisible()) for each in watched]

        before = places()
        assert gauge.isVisible() and message_is_whole(status)
        status.showMessage(cut)
        QApplication.processEvents()
        assert not gauge.isVisible() and message_is_whole(status)
        assert places()[1:] == before[1:]  # it is the first on the right: nothing else moves
        status.showMessage(short)  # another tip, without the pointer having left the buttons
        assert places() == before and gauge.isVisible()
        status.showMessage(cut)
        QApplication.processEvents()
        assert not gauge.isVisible()
        status.showMessage(long)  # hiding it would not show the message whole: it stays
        assert places() == before and gauge.isVisible() and not message_is_whole(status)
        status.showMessage(cut)
        QApplication.processEvents()
        assert not gauge.isVisible()
        status.clearMessage()
        assert places()[0] == before[0] and gauge.isVisible()
        status.showMessage(long)
        assert places() == before and gauge.isVisible()
        status.clearMessage()
        assert gauge.isVisible()

    @pytest.mark.parametrize("how", ["simulation", "message"])
    def test_a_window_narrowed_during_a_message_squeezes_nothing(
        self, modern: ModernWindow, how: str
    ) -> None:
        """The bar needs the same room whether it shows a message or not: a window that is
        narrowed while one is shown has no room for the gauge either, and the buttons and the
        zoom must not pay for it (as long as the message lasts, which can be the whole
        simulation).

        Where the gauge would cut the message, it leaves even with the room (``StatusRoom``): which
        widths those are depends on the font, down to its hinting, and so does whether the
        keys of the simulation are such a message. The gauge is only required never to be there
        without the room, and to be there with the room that any font leaves for the message.
        """
        status, gauge = modern.statusBar(), modern._status_gauge
        if how == "simulation":
            modern.act_simulation.setChecked(True)
        else:
            status.showMessage("Projet enregistré.")
        QApplication.processEvents()
        assert status.currentMessage()
        for width in (*reversed(WIDTHS), *WIDTHS):  # down to the narrowest, then up again
            modern.resize(width, 700)
            for _ in range(3):
                QApplication.processEvents()
            assert squeezed(status) == [], (how, width, modern.width())
            if modern.width() < status.minimumWidth() + takes_of(modern):
                assert not gauge.isVisible(), (how, width, modern.width())
        modern.resize(3000, 700)  # the room for the message and the gauge, in any font
        for _ in range(3):
            QApplication.processEvents()
        assert gauge.isVisible() and status.currentMessage() and squeezed(status) == []
        modern.resize(status.minimumWidth() + takes_of(modern) - 10, 700)
        for _ in range(3):
            QApplication.processEvents()
        assert not gauge.isVisible() and squeezed(status) == []
        status.clearMessage()
        for _ in range(3):
            QApplication.processEvents()
        assert not gauge.isVisible() and squeezed(status) == []

    def test_a_window_widened_during_a_message_has_the_gauge_back(
        self, modern: ModernWindow
    ) -> None:
        status, gauge = modern.statusBar(), modern._status_gauge
        modern.resize(status.minimumWidth() + takes_of(modern) - 30, 700)
        for _ in range(3):
            QApplication.processEvents()
        assert not gauge.isVisible()
        status.showMessage("Disque compilé.", 15000)
        QApplication.processEvents()
        assert not gauge.isVisible()
        modern.resize(1400, 850)  # the room is there, message or not
        for _ in range(3):
            QApplication.processEvents()
        assert gauge.isVisible() and squeezed(status) == []
        status.clearMessage()
        for _ in range(3):
            QApplication.processEvents()
        assert gauge.isVisible() and squeezed(status) == []


class TestWhatTheyShow:
    @pytest.mark.parametrize("disc", [BD25, BD50], ids=lambda disc: disc.value)
    @pytest.mark.parametrize("quality", [STANDARD, HIGH, FIT], ids=lambda quality: quality.value)
    def test_the_gauge_says_what_the_compile_dialog_says(
        self, window: MainWindow, disc: DiscType, quality: VideoQuality
    ) -> None:
        window.document.project.disc.disc_type = disc
        window.document.project.disc.video_quality = quality
        window.update_size_gauge()
        assessment = pipeline.assess(window.document.project, writer=window.disc_writer())
        assert assessment.size_bound is not None
        usage = window._disc_usage
        assert usage is not None
        for gauge in window._size_gauges:
            assert gauge.text() == f"≤ {format_size(assessment.size_bound, 1)} / {disc.label}"
        tip = window._status_gauge.tip_lines()
        assert tip == [*usage_lines(usage), HINT]

        dialog = window.compile_disc()
        try:
            lines = checks(dialog)
        finally:
            dialog.reject()
        said = {line[3:] for line in lines}  # a symbol and two spaces, then the sentence
        size = next(line for line in said if line.startswith("Taille :"))
        video = next(line[3:] for line in lines if line.startswith("•  Vidéo"))
        assert size in tip and video in tip
        # Past 90 % of the room the gauge and the dialog both caution, and none cautions below.
        tight = usage.level is UsageLevel.TIGHT
        # A video fitted to a BD-25 fills it to 97 %; a BD-50 is more than 110 minutes at the
        # peak rate (40 Mbit/s) need, so there it is the cap and not the disc that counts.
        assert tight == (quality is FIT and disc is BD25)
        assert (CAUTION in tip) is (CAUTION in said) is tight
        symbol = next(line[0] for line in lines if line[3:] == size)
        assert symbol == ("✓" if usage.fits and not tight else "⚠")

    def test_a_length_not_known_is_told_as_unknown(self, window: MainWindow) -> None:
        window.document.project.titles[1].media = None
        window.update_size_gauge()
        for gauge in window._size_gauges:
            assert gauge.text() == "Taille inconnue"
            assert "Analysez les vidéos." in "\n".join(gauge.tip_lines())
        assert_shows_the_project(window)

    def test_a_project_that_cannot_be_compiled_tells_what_blocks(self, window: MainWindow) -> None:
        project = next(
            built
            for built in (template.build() for template in templates())
            if empty_slots(built)  # a template whose slots wait for their video
        )
        with pytest.raises(PlanError) as blocked:
            compile_project(project)
        window.set_document(ProjectDocument(project))  # the new project shows at once
        for gauge in window._size_gauges:
            assert gauge.text() == "Taille inconnue"
            assert blocked.value.issues[0].message in "\n".join(gauge.tip_lines())
        assert window._disc_usage is not None
        assert window._disc_usage.level is UsageLevel.INCOMPLETE
        assert_shows_the_project(window)

    def test_the_menu_shows_the_disc_and_the_quality_of_the_project(
        self, window: MainWindow
    ) -> None:
        window.document.project.disc.disc_type = BD50
        window.document.project.disc.video_quality = FIT
        window.update_size_gauge()
        for gauge in window._size_gauges:
            on = sorted(key for key, action in checked(gauge).items() if action)
            assert on == [("disc_type", "bd50"), ("video_quality", "fit")]


class TestFollowing:
    def test_the_gauges_follow_every_change_of_the_size(
        self, window: MainWindow, sample_media: Path
    ) -> None:
        doc = window.document
        stack = doc.undo_stack
        project = doc.project
        before = window._status_gauge.text()

        path = Path("films/long.mkv")
        title_id = ops.add_title(doc, path, Analysis(path, info=info(10_800, path)))
        settle(window)
        assert_shows_the_project(window)
        longer = window._status_gauge.text()
        assert longer != before

        ops.delete_title(doc, title_id)
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() == before

        stack.undo()  # the title is back
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() == longer
        stack.redo()
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() == before

        ops.apply_analysis(doc, project.titles[1].id, info(5400))  # the bonus lasts 1 h 30 now
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() != before
        stack.undo()  # one step for the whole analysis
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() == before

        (sample_media / "musique.mp3").write_bytes(b"x")
        music = Path("musique.mp3")
        menu_id = project.menus[0].id
        for value in (MenuMusic(path=music), MenuMusic(path=music, duration_ms=90_000)):
            stack.push(SetFieldCommand.for_menu(doc, menu_id, "music", value, "Musique"))
            settle(window)
            assert_shows_the_project(window)
        assert window._status_gauge.text() != "Taille inconnue"
        stack.undo()  # a music whose length is not known: nothing can be counted
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() == "Taille inconnue"

        stack.push(SetFieldCommand.for_project(doc, "disc.frame_rate", FPS_25, "Cadence"))
        settle(window)
        assert_shows_the_project(window)

    def test_an_element_that_leaves_its_menu_leaves_no_size_to_show(
        self, window: MainWindow
    ) -> None:
        """An element edit never changes the size, but it can make the project impossible to
        compile, and fixing it makes the size come back: the gauge must see both.
        """
        doc, stack = window.document, window.document.undo_stack
        menu = doc.project.menus[0]
        before = window._status_gauge.text()
        assert before.startswith("≤")
        outside = Rect(5000, 400, 480, 90)
        stack.push(SetFieldCommand.for_element(doc, menu.id, "btn-play", "rect", outside, "Bouger"))
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() == "Taille inconnue"
        assert "ne peut pas encore être compilé" in "\n".join(window._status_gauge.tip_lines())
        stack.undo()
        settle(window)
        assert_shows_the_project(window)
        assert window._status_gauge.text() == before

    def test_the_timer_runs_by_itself_once_the_changes_stop(self, window: MainWindow) -> None:
        window.document.project.titles[1].media = None
        window.document.titleChanged.emit(window.document.project.titles[1].id)
        assert window._size_timer.isActive() and window._status_gauge.text().startswith("≤")
        process_until(lambda: not window._size_timer.isActive())
        assert window._status_gauge.text() == "Taille inconnue"
        assert_shows_the_project(window)

    def test_the_windows_wait_for_a_pause(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Ten changes make one computation, once they stop, for both gauges."""
        asked: list[Project] = []
        real = pipeline.compile_project

        def counting(project: Project) -> DiscPlan:
            asked.append(project)
            return real(project)

        monkeypatch.setattr(pipeline, "compile_project", counting)
        doc = window.document
        title_id, menu_id = doc.project.titles[0].id, doc.project.menus[0].id
        assert not window._size_timer.isActive()
        for _ in range(5):
            doc.elementChanged.emit(menu_id, "btn-play")
            doc.titleChanged.emit(title_id)
        assert window._size_timer.isActive() and asked == []
        assert window._size_timer.isSingleShot()
        assert 0 < window._size_timer.interval() <= 500  # a pause, which a drag does not outrun
        settle(window)
        assert len(asked) == 1  # not one for each gauge, not one for each change
        doc.projectChanged.emit()  # a change after the pause starts the next one
        assert window._size_timer.isActive() and len(asked) == 1
        settle(window)
        assert len(asked) == 2
        assert_shows_the_project(window)  # (which computes the usage again, to compare)

    @pytest.mark.parametrize(
        ("signal", "arguments"),
        [
            ("titleAdded", ("t",)),
            ("titleRemoved", ("t",)),
            ("titleChanged", ("t",)),
            ("menuAdded", ("m",)),
            ("menuRemoved", ("m",)),
            ("menuChanged", ("m",)),
            ("projectChanged", ()),
            ("elementAdded", ("m", "e")),
            ("elementRemoved", ("m", "e")),
            ("elementChanged", ("m", "e")),
        ],
    )
    def test_each_signal_of_the_project_asks_for_a_new_computation(
        self, window: MainWindow, signal: str, arguments: tuple[str, ...]
    ) -> None:
        assert not window._size_timer.isActive()
        getattr(window.document, signal).emit(*arguments)
        assert window._size_timer.isActive()

    @pytest.mark.parametrize("giving_way", ["release_document", "retire"])
    def test_a_window_that_gives_way_computes_nothing_more(
        self, window: MainWindow, giving_way: str
    ) -> None:
        window.document.projectChanged.emit()
        assert window._size_timer.isActive()
        getattr(window, giving_way)()
        assert not window._size_timer.isActive()
        QCoreApplication.sendPostedEvents(None, int(QEvent.Type.DeferredDelete.value))

    def test_a_new_document_shows_at_once(self, window: MainWindow) -> None:
        window._size_timer.start()
        other = copy.deepcopy(window.document.project)
        analyze(other, 7200, 660)
        other.disc.disc_type = BD50
        window.set_document(ProjectDocument(other))
        assert not window._size_timer.isActive()  # nothing is left to be computed
        assert_shows_the_project(window)
        assert all("BD-50" in gauge.text() for gauge in window._size_gauges)


class TestChoosing:
    @pytest.mark.parametrize("index", [0, 1], ids=["first-gauge", "second-gauge"])
    def test_the_disc_and_the_quality_are_chosen_in_the_gauge(
        self, window: MainWindow, index: int
    ) -> None:
        gauge = window._size_gauges[index]
        doc = window.document
        stack, disc = doc.undo_stack, doc.project.disc
        assert (disc.disc_type, disc.video_quality) == (BD25, STANDARD) and stack.count() == 0

        gauge.choice_actions[("disc_type", BD50.value)].trigger()
        assert stack.count() == 1 and stack.undoText() == "Type de disque"
        assert disc.disc_type is BD50 and doc.is_modified
        assert not window._size_timer.isActive()  # shown at once, not after the pause
        assert_shows_the_project(window)
        assert all("/ BD-50" in each.text() for each in window._size_gauges)

        gauge.choice_actions[("video_quality", FIT.value)].trigger()
        assert stack.count() == 2 and stack.undoText() == "Qualité de la vidéo"
        assert disc.video_quality is FIT
        assert_shows_the_project(window)
        assert not window._status_gauge.look().hatched  # a fitted video: the size, not a bound

        window.act_undo.trigger()
        assert disc.video_quality is STANDARD and disc.disc_type is BD50
        settle(window)
        assert_shows_the_project(window)
        window.act_undo.trigger()
        assert disc.disc_type is BD25 and not doc.is_modified
        settle(window)
        assert_shows_the_project(window)
        assert all("/ BD-25" in each.text() for each in window._size_gauges)
        window.act_redo.trigger()
        window.act_redo.trigger()
        assert (disc.disc_type, disc.video_quality) == (BD50, FIT)
        settle(window)
        assert_shows_the_project(window)

    def test_the_choice_already_made_pushes_nothing(self, window: MainWindow) -> None:
        stack, disc = window.document.undo_stack, window.document.project.disc
        for gauge in window._size_gauges:
            gauge.choice_actions[("disc_type", BD25.value)].trigger()
            gauge.choice_actions[("video_quality", STANDARD.value)].trigger()
        window._on_gauge_choice("disc_type", BD25)  # and the window does not take it either
        window._on_gauge_choice("video_quality", STANDARD)
        assert stack.count() == 0 and not window.document.is_modified
        assert (disc.disc_type, disc.video_quality) == (BD25, STANDARD)

    def test_the_dialog_shows_what_the_gauge_chose(self, window: MainWindow) -> None:
        window._status_gauge.choice_actions[("video_quality", FIT.value)].trigger()
        dialog = window.compile_disc()
        try:
            assert dialog.quality_combo.currentData() == FIT.value
            assert any("Vidéo ajustée au BD-25" in line for line in checks(dialog))
        finally:
            dialog.reject()

    def test_the_gauge_follows_the_dialog(self, window: MainWindow) -> None:
        dialog = window.compile_disc()
        try:
            dialog.disc_combo.setCurrentIndex(1)  # the dialog's own choice, undoable as ever
            assert window.document.project.disc.disc_type is BD50
            settle(window)
            assert_locked_shows_the_project(window)  # (the dialog is open: no choosing)
        finally:
            dialog.reject()
        assert_shows_the_project(window)
        assert all("/ BD-50" in gauge.text() for gauge in window._size_gauges)
        window.act_undo.trigger()
        settle(window)
        assert all("/ BD-25" in gauge.text() for gauge in window._size_gauges)


class TestLock:
    def test_the_gauges_cannot_choose_while_the_dialog_is_open(self, window: MainWindow) -> None:
        stack, disc = window.document.undo_stack, window.document.project.disc
        assert all(gauge.isEnabled() for gauge in window._size_gauges)
        dialog = window.compile_disc()
        for gauge in window._size_gauges:
            assert not gauge.isEnabled()
            assert gauge.tip_lines()[-1] == LOCK
            assert HINT not in gauge.tip_lines()
            gauge.choice_actions[("video_quality", FIT.value)].trigger()  # nothing takes it
        window._on_gauge_choice("video_quality", FIT)  # and the window refuses it itself
        window._on_gauge_choice("disc_type", BD50)
        assert stack.count() == 0 and disc.video_quality is STANDARD and disc.disc_type is BD25
        # The numbers stay up to date meanwhile: what the dialog chooses shows in the gauges.
        dialog.quality_combo.setCurrentIndex(2)
        settle(window)
        assert all(not gauge.isEnabled() for gauge in window._size_gauges)
        assert_locked_shows_the_project(window)
        dialog.reject()
        for gauge in window._size_gauges:
            assert gauge.isEnabled()
            assert gauge.tip_lines()[-1] == HINT
        window._size_gauges[0].choice_actions[("disc_type", BD50.value)].trigger()
        assert disc.disc_type is BD50

    def test_they_cannot_choose_while_a_disc_is_compiled(self, window: MainWindow) -> None:
        window.disc_writer = BlockingWriter
        window.iso_backend = lambda: None
        stack, disc = window.document.undo_stack, window.document.project.disc
        dialog = window.compile_disc()
        try:
            assert dialog.start() and window._compiling()
            for gauge in window._size_gauges:
                assert not gauge.isEnabled()
            window._on_gauge_choice("disc_type", BD50)
            assert stack.count() == 0 and disc.disc_type is BD25
        finally:
            dialog.request_cancel()
            assert dialog.wait()
        assert not window._compiling()
        # Compiled or stopped, the dialog is still open: the project is still not changed.
        assert all(not gauge.isEnabled() for gauge in window._size_gauges)
        window._on_gauge_choice("disc_type", BD50)
        assert stack.count() == 0
        dialog.reject()
        assert all(gauge.isEnabled() for gauge in window._size_gauges)
        window._on_gauge_choice("disc_type", BD50)
        assert disc.disc_type is BD50 and stack.count() == 1

    def test_a_dialog_opened_again_locks_again(self, window: MainWindow) -> None:
        for _ in range(2):
            dialog = window.compile_disc()
            assert all(not gauge.isEnabled() for gauge in window._size_gauges)
            dialog.reject()
            assert all(gauge.isEnabled() for gauge in window._size_gauges)

    @pytest.mark.parametrize("language_code", ["en", "de", "es", "it"])
    def test_the_reason_is_told_in_the_language_of_the_interface(
        self, window: MainWindow, language: None, language_code: str
    ) -> None:
        i18n.install(language_code)
        dialog = window.compile_disc()
        try:
            reason = window._size_gauges[0].tip_lines()[-1]
        finally:
            dialog.reject()
        assert reason == tr(LOCK) != LOCK
        if language_code == "en":
            assert "disc" in reason and "compile" in reason


class TestSwitching:
    @pytest.fixture
    def switcher(
        self, qapp: QApplication, project: Project, tmp_path: Path
    ) -> Iterator[InterfaceSwitcher]:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        classes: dict[str, type[MainWindow]] = {
            MODERN_INTERFACE: ModernWindow,
            LEGACY_INTERFACE: MainWindow,
        }

        def create(interface: str) -> MainWindow:
            window = classes[interface](
                restore_state=False, settings=store, recovery_dir=tmp_path / "recovery"
            )
            window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
            return window

        made = InterfaceSwitcher(create)
        first = made.open(MODERN_INTERFACE)
        first.set_document(ProjectDocument(project))
        first.resize(760, 640)
        first.show()
        qapp.processEvents()
        yield made
        made.window.retire()
        QCoreApplication.sendPostedEvents(None, int(QEvent.Type.DeferredDelete.value))

    @pytest.mark.parametrize(
        "target", [LEGACY_INTERFACE, MODERN_INTERFACE], ids=["to-legacy", "to-modern"]
    )
    def test_the_window_that_takes_over_shows_the_gauge_at_once(
        self, switcher: InterfaceSwitcher, target: str
    ) -> None:
        if target == MODERN_INTERFACE:
            switcher.switch(LEGACY_INTERFACE)
        old = switcher.window
        old._set_disc_field("disc_type", BD50)  # a change the pause has not shown yet
        assert old._size_timer.isActive()
        assert "BD-25" in old._status_gauge.text()

        new = switcher.switch(target)

        assert new is not old and target == new.INTERFACE
        assert not old._size_timer.isActive()  # the window that gave way computes nothing more
        assert not new._size_timer.isActive()
        assert_shows_the_project(new)
        assert all("/ BD-50" in gauge.text() for gauge in new._size_gauges)
        # …and keeps choosing, in the new window, as undoable steps of the same history.
        new._size_gauges[0].choice_actions[("disc_type", BD25.value)].trigger()
        assert new.document.undo_stack.count() == 2 and "BD-25" in new._status_gauge.text()
