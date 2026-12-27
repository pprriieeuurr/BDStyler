"""The size gauge in the window: where it is, what it shows, how it follows the project, what
choosing in it does and when it cannot choose; and the room that the bars of the window give what
they hold, at every width.

The gauge on its own is in ``test_size_gauge.py``. Never click a gauge (its menu opens at once and
waits for a choice): the choices are the actions of its menu, triggered.
"""

from __future__ import annotations

import copy
import math
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QImage, QStatusTipEvent
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QSizePolicy,
    QStatusBar,
    QToolButton,
    QWidget,
)

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, PlanError, WriteOptions, WriteResult, compile_project
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core import pipeline
from bdstyler.core.media_import import Analysis
from bdstyler.core.pipeline import DiscUsage, UsageLevel, usage_lines
from bdstyler.core.settings import SettingsStore
from bdstyler.core.slots import empty_slots
from bdstyler.core.templates import templates
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.design.widgets import ElidedLabel
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.status_bar import ViewButton
from bdstyler.gui.shell.toolbar import DiscGauge
from bdstyler.gui.size_gauge import SizeGauge, StatusRoom
from bdstyler.i18n import format_size, tr
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    DiscType,
    MediaInfo,
    MenuMusic,
    Project,
    Rect,
    VideoFormat,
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
#: Widths to give the window, from one that it cannot have to a wide screen.
WIDTHS = (300, 700, 760, 800, 850, 900, 950, 1000, 1100, 1280, 1400, 1920)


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


def make_window(project: Project, tmp_path: Path) -> MainWindow:
    """A window on ``project``, shown, which asks nothing and keeps nothing on the system."""
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    window = MainWindow(ProjectDocument(project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


def gauge_of(window: MainWindow) -> DiscGauge:
    """The gauge of the toolbar."""
    return window._toolbar.gauge


def resize(window: MainWindow, width: int, height: int = 700) -> None:
    window.resize(width, height)  # a window is never narrower than its minimum
    for _ in range(3):
        QApplication.processEvents()


def point_and_select(window: MainWindow, *ids: str) -> None:
    """Selects the elements ``ids`` (all of them: none given) and moves the pointer over the menu:
    the status bar then shows both.
    """
    scene = window.current_scene()
    assert scene is not None
    if ids:
        scene.select_ids(list(ids))
    else:
        scene.select_all()
    window._on_cursor_moved(1920, 1080)
    for _ in range(3):  # the labels, then the widget that holds them, then the bar
        QApplication.processEvents()


def settle(window: MainWindow) -> None:
    """Lets the pause after the last change end, as the timer does, without waiting for it."""
    assert window._size_timer.isActive(), "nothing asked for the gauge to be computed again"
    window._size_timer.timeout.emit()
    assert not window._size_timer.isActive()


def fresh(window: MainWindow) -> DiscUsage:
    return pipeline.disc_usage(window.document.project, writer=window.disc_writer())


def checked(gauge: SizeGauge) -> dict[tuple[str, str], bool]:
    return {key: action.isChecked() for key, action in gauge.choice_actions.items()}


def assert_shows_the_project(window: MainWindow) -> None:
    """The gauge of the window shows what a gauge shows of the usage of the project now, and
    paints the disc and the sizes of it.
    """
    usage = fresh(window)
    assert window._disc_usage == usage
    reference = SizeGauge()
    reference.set_usage(usage)
    gauge = gauge_of(window)
    assert window._size_gauges == [gauge]
    assert (gauge.text(), gauge.toolTip()) == (reference.text(), reference.toolTip())
    assert checked(gauge) == checked(reference)
    reference.deleteLater()
    assert usage.disc_type.label in gauge.title()
    room = format_size(usage.room, 1)
    if usage.size_bound is None:
        assert gauge.amounts() == tr("— / {room}").format(room=room)
    else:
        size = format_size(usage.size_bound, 1)
        assert gauge.amounts() == tr("≤ {size} / {room}").format(size=size, room=room)


def squeezed(bar: QWidget) -> list[str]:
    """What ``bar`` gives less than the minimum it asks for, or cuts at its right: a button whose
    text is cut, a zoom slider that overlaps its buttons. A label that cuts its text short with
    "…" may take any width.
    """
    found = []
    for each in bar.findChildren(QWidget):
        if not each.isVisible() or each.isWindow() or isinstance(each, ElidedLabel):
            continue
        minimum = each.minimumSizeHint().width()
        right = each.mapTo(bar, QPoint(0, 0)).x() + each.width()
        if each.width() < minimum or right > bar.width():
            found.append(f"{type(each).__name__} {each.objectName()}: {each.width()} < {minimum}")
    return found


def cut_short(bar: QWidget) -> list[str]:
    """What ``bar`` gives less height than it asks for: a button whose label loses the tails of
    its letters under its icon, a caption of a group.
    """
    return [
        f"{type(each).__name__} {each.objectName() or each.text()}: {each.height()} < {asked}"
        for each in bar.findChildren(QWidget)
        if each.isVisible()
        and not each.isWindow()
        and isinstance(each, (QToolButton, QLabel))
        and each.height() < (asked := each.sizeHint().height())
    ]


def short_title_fits(gauge: DiscGauge) -> bool:
    """The disc and the format of the video are painted whole beside the sizes: in 11 px, 8 px
    from the sides of the gauge and from each other.
    """
    font = QFont(gauge.font())
    font.setPixelSize(11)
    metrics = QFontMetricsF(font)
    room = gauge.width() - 16 - metrics.horizontalAdvance(gauge.amounts()) - 8
    return metrics.horizontalAdvance(gauge.short_title()) <= room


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
    """What the selection and the pointer take in the status bar, the space beside included."""
    return window._position.sizeHint().width() + window.statusBar().layout().spacing()


def assert_locked_shows_the_project(window: MainWindow) -> None:
    """Locked or not, the gauge shows the numbers of the project; only the choice is taken away."""
    usage = fresh(window)
    reference = SizeGauge()
    reference.set_usage(usage)
    gauge = gauge_of(window)
    assert gauge.text() == reference.text()
    assert gauge.tip_lines()[:-1] == reference.tip_lines()[:-1]
    reference.deleteLater()


@pytest.fixture
def project(sample_project: Project) -> Project:
    """The sample project, its two titles analysed: 1 h 30 and 20 min."""
    analyze(sample_project, 5400, 1200)
    return sample_project


@pytest.fixture
def window(qapp: QApplication, project: Project, tmp_path: Path) -> MainWindow:
    return make_window(project, tmp_path)


@pytest.fixture
def crowded(window: MainWindow) -> MainWindow:
    """A window whose status bar holds more than it can give the position at its narrowest, as a
    bar with longer words or a larger font would: a block of that width stands for them.
    """
    filler = QWidget()
    filler.setFixedWidth(200)
    window.statusBar().addPermanentWidget(filler)
    QApplication.processEvents()
    return window


# --------------------------------------------------------------------------- #
class TestPlace:
    def test_the_window_has_one_gauge_that_it_feeds(self, window: MainWindow) -> None:
        gauge = gauge_of(window)
        assert window._size_gauges == [gauge]
        assert window.findChildren(SizeGauge) == [gauge]  # none in the status bar or the panels
        assert gauge.isVisible() and gauge.text().startswith("≤")
        assert_shows_the_project(window)

    def test_the_toolbar_has_it_before_compile_and_burn(self, window: MainWindow) -> None:
        toolbar, gauge = window._toolbar, gauge_of(window)
        assert gauge.parentWidget() is toolbar
        assert gauge.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Fixed
        assert gauge.x() + gauge.width() <= toolbar.compile_button.x() < toolbar.burn_button.x()

    def test_a_narrow_toolbar_folds_the_arrangement_into_one_list(self, window: MainWindow) -> None:
        """As the groups of the ribbon of 1.x folded: nothing is squeezed, every command stays."""
        toolbar = window._toolbar
        arrangement = [
            window._align_menu.menuAction(),
            window.act_front,
            window.act_back,
            window.act_forward,
            window.act_backward,
            window.act_group,
            window.act_ungroup,
        ]
        group, buttons = toolbar._groups[-1]
        assert [button.defaultAction() for button in buttons] == arrangement
        assert all(button.isVisible() for button in buttons)
        assert not group.folded_button.isVisible()

        resize(window, 10)
        assert group.folded_button.isVisible() and not any(b.isVisible() for b in buttons)
        assert group.folded_button.menu().actions() == arrangement
        assert group.folded_button.toolTip() == "Organiser"
        point_and_select(window, "btn-play")
        assert window.act_front.isEnabled()  # the list follows the selection as the buttons do

        resize(window, 1400)
        assert all(button.isVisible() for button in buttons)
        assert not group.folded_button.isVisible()


class TestRoom:
    """The bars give up what they can do without (the labels of the toolbar, then the selection
    and the pointer of the status bar) instead of squeezing what they hold.
    """

    @pytest.mark.parametrize("wide", [False, True], ids=["usual-font", "wider-font"])
    @pytest.mark.parametrize("language_code", LANGUAGES)
    def test_nothing_is_squeezed_at_any_width_in_any_language(
        self,
        request: pytest.FixtureRequest,
        qapp: QApplication,
        project: Project,
        tmp_path: Path,
        language: None,
        language_code: str,
        wide: bool,
    ) -> None:
        if wide:
            request.getfixturevalue("wider_font")  # the font of DejaVu Sans, the CI on Linux's
        i18n.install(language_code)
        window = make_window(project, tmp_path)
        status, toolbar, gauge = window.statusBar(), window._toolbar, gauge_of(window)
        point_and_select(window)  # the selection and the pointer take room in the status bar
        position = window._position
        for width in WIDTHS:
            resize(window, width)
            where = (language_code, width, window.width(), toolbar.level())
            assert squeezed(status) == [], where
            assert squeezed(toolbar) == [], where
            assert cut_short(toolbar) == [], where
            assert gauge.isVisible() and gauge.width() == gauge.sizeHint().width(), where
            assert short_title_fits(gauge), where
            if not position.isVisible():  # it left for want of room, not for nothing
                asked = status.minimumSizeHint().width()
                assert window.width() < asked + takes_of(window) + 5, where
        assert position.isVisible() and toolbar.level() == 0  # the widest holds everything

    @pytest.mark.parametrize("wide", [False, True], ids=["usual-font", "wider-font"])
    @pytest.mark.parametrize("language_code", LANGUAGES)
    def test_the_window_is_never_narrower_than_the_toolbar_at_its_narrowest(
        self,
        request: pytest.FixtureRequest,
        qapp: QApplication,
        project: Project,
        tmp_path: Path,
        language: None,
        language_code: str,
        wide: bool,
    ) -> None:
        """The window asks for what the bar needs once it has given up everything: the panels
        alone left it, with a font a little wider than Segoe UI, a few pixels short, and the gauge
        was squeezed.
        """
        if wide:
            request.getfixturevalue("wider_font")
        i18n.install(language_code)
        window = make_window(project, tmp_path)
        toolbar = window._toolbar
        toolbar._apply(5)  # the narrowest level, measured as the bar measures it
        layout = toolbar.layout()
        assert layout is not None
        narrowest = layout.minimumSize().width()
        toolbar._fit()
        assert toolbar.minimumWidth() == narrowest > 0
        resize(window, 10)  # as narrow as it may be
        assert window.width() >= narrowest and toolbar.width() == window.width()
        assert (
            squeezed(toolbar) == []
            and gauge_of(window).width() == gauge_of(window).sizeHint().width()
        )

    def test_the_toolbar_follows_the_room_that_its_gauge_asks_for(self, window: MainWindow) -> None:
        toolbar, gauge = window._toolbar, gauge_of(window)
        usual, asked = toolbar.minimumWidth(), gauge.sizeHint().width()
        font = QFont(gauge.font())
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
        gauge.setFont(font)
        for _ in range(3):
            QApplication.processEvents()
        more = gauge.sizeHint().width() - asked
        assert more > 0 and toolbar.minimumWidth() == usual + more
        assert window.minimumWidth() >= toolbar.minimumWidth()

    @pytest.mark.parametrize("compact", [True, False], ids=["compact", "comfortable"])
    def test_the_chevron_of_the_gauge_takes_no_room_from_the_toolbar(
        self, window: MainWindow, compact: bool
    ) -> None:
        """It widened the gauge by 16 px, and every width at which the toolbar gives something up
        with it: at 1280 px, German and Italian lost the labels under the commands. The gauge is
        as wide as its words ask, or 212 (240) px, as it was without a chevron.
        """
        gauge = gauge_of(window)
        gauge.set_compact(compact)
        font = QFont(gauge.font())
        font.setPixelSize(11)
        metrics = QFontMetricsF(font)
        widest = tr("≤ {size} / {room}").format(
            size=format_size(99_900_000_000, 1), room=format_size(50_000_000_000, 1)
        )
        title = metrics.horizontalAdvance(gauge.short_title())
        words = 16 + title + 8 + metrics.horizontalAdvance(widest)
        assert gauge.sizeHint().width() == max(212 if compact else 240, math.ceil(words))

    @pytest.mark.parametrize("compact", [True, False])
    def test_the_gauge_asks_for_the_room_its_texts_need_in_a_wider_font(
        self, qapp: QApplication, project: Project, tmp_path: Path, language: None, compact: bool
    ) -> None:
        """A font wider than Segoe UI (DejaVu Sans, on Linux) widens the disc, the format and the
        sizes that the gauge paints: it asks for the room they take, as it asks for no more than
        its own width where they fit (two more pixels a letter stand for such a font).
        """
        window = make_window(project, tmp_path)
        gauge = gauge_of(window)
        gauge.set_compact(compact)
        QApplication.processEvents()
        usual = gauge.sizeHint().width()
        font = QFont(gauge.font())
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
        gauge.setFont(font)
        for _ in range(3):
            QApplication.processEvents()
        assert gauge.sizeHint().width() > usual
        assert gauge.width() == gauge.sizeHint().width() and short_title_fits(gauge)

    def test_the_position_leaves_the_bar_that_has_no_room_and_comes_back_with_it(
        self, crowded: MainWindow
    ) -> None:
        window = crowded
        point_and_select(window, "btn-play", "btn-scenes")
        status, position = window.statusBar(), window._position
        asked = status.minimumSizeHint().width()  # with the position, which is there
        assert position.isVisible() and asked > window.minimumWidth()

        resize(window, asked - 1)
        assert window.width() == asked - 1
        assert not position.isVisible() and squeezed(status) == []
        point_and_select(window, "btn-scenes")  # it keeps following the menu, hidden or not
        window._on_cursor_moved(10, 20)
        resize(window, asked + 20)
        assert position.isVisible() and squeezed(status) == []
        assert window._selection_label.isVisible() and window._cursor_label.isVisible()
        assert window._selection_label.text() == "1 sélectionné"
        assert window._cursor_label.text() == "10, 20"

    def test_the_window_is_never_narrower_than_the_bar_without_the_position(
        self, crowded: MainWindow
    ) -> None:
        window = crowded
        point_and_select(window)
        status, position = window.statusBar(), window._position
        assert position.isVisible()
        assert status.minimumWidth() == status.minimumSizeHint().width() - takes_of(window) > 0
        resize(window, 10)  # as narrow as it may be
        assert window.width() >= status.minimumWidth() > 0
        assert not position.isVisible() and squeezed(status) == []

    @pytest.mark.parametrize("offset", [-60, -10, 5, 40])
    def test_a_status_tip_makes_the_position_neither_come_nor_go(
        self, crowded: MainWindow, offset: int
    ) -> None:
        """A tip hides the widgets on the left of the bar, which then asks for less: measured
        then, the position would come and go with every button that the pointer crosses. It goes
        for a tip only when the tip would be cut by it and is whole without it, and moves
        nothing else.
        """
        window = crowded
        point_and_select(window, "btn-play")
        status, position, controls = window.statusBar(), window._position, window._zoom_controls
        asked = status.minimumSizeHint().width()
        resize(window, asked + offset)
        watched = [position, *controls.findChildren(QWidget), window._zoom_label]
        watched += status.findChildren(ViewButton)

        def places() -> list[tuple[int, int, bool]]:
            QApplication.processEvents()
            return [
                (each.mapTo(status, QPoint(0, 0)).x(), each.width(), each.isVisible())
                for each in watched
            ]

        before = places()
        assert position.isVisible() == (offset >= 0)
        tip = window.act_edit_view.statusTip()
        takes = takes_of(window)
        # The tip is cut by the position, not by the bar, if it needs more than the room up to it
        # but not more than the room that it would leave.
        sent_away = (
            position.isVisible()
            and position.x() < message_width(status, tip) <= position.x() + takes
        )
        QApplication.sendEvent(controls.fit_button, QStatusTipEvent(tip))  # as hovering does
        assert tip and status.currentMessage() == tip
        during = places()
        assert during[1:] == before[1:]  # nothing else moves
        assert during[0][:2] == before[0][:2]  # nor does the position, whether it shows or not
        assert during[0][2] == (before[0][2] and not sent_away)
        status.clearMessage()
        assert places() == before

    def test_the_room_of_a_message_is_what_the_bar_paints(self, qapp: QApplication) -> None:
        """What a bar keeps free around its message (6 px, then 2 px before its first widget on
        the right) is not something Qt tells: the bar paints a message, the widget that
        ``StatusRoom`` keeps gives way to any that it would cut and that would be whole without
        it, and no message is shown cut when it could have been whole.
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
    def test_the_keys_of_the_simulation_are_shown_whole(
        self,
        qapp: QApplication,
        project: Project,
        tmp_path: Path,
        language: None,
        language_code: str,
        width: int,
    ) -> None:
        """The message of the simulation lasts as long as it does and ends with the key that leaves
        it: nothing beside the message cuts it where the bar has the room for it.
        """
        i18n.install(language_code)
        window = make_window(project, tmp_path)
        resize(window, width, 800)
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
        assert not status.currentMessage() and window._position.isVisible()

    def test_a_message_that_the_position_cuts_sends_it_away_while_it_lasts(
        self, window: MainWindow
    ) -> None:
        status, position = window.statusBar(), window._position
        takes = takes_of(window)
        room = position.x()  # where it starts: what a message may take is that and no more
        assert position.isVisible() and room > 0

        short = a_message_of(status, room)
        cut = a_message_of(status, room + takes)  # whole if the position were not there
        long = cut + "W"  # not whole whether it is there or not
        assert message_width(status, short) <= room < message_width(status, cut)
        assert room + takes < message_width(status, long)

        status.showMessage(short)  # what stays in the bar while it says something
        QApplication.processEvents()
        watched = [position, *on_the_right(status, but=position)]

        def places() -> list[tuple[int, int, bool]]:
            QApplication.processEvents()
            return [(each.x(), each.width(), each.isVisible()) for each in watched]

        before = places()
        assert position.isVisible() and message_is_whole(status)
        status.showMessage(cut)
        QApplication.processEvents()
        assert not position.isVisible() and message_is_whole(status)
        assert places()[1:] == before[1:]  # it is the first on the right: nothing else moves
        status.showMessage(short)  # another tip, without the pointer having left the buttons
        assert places() == before and position.isVisible()
        status.showMessage(cut)
        QApplication.processEvents()
        assert not position.isVisible()
        status.showMessage(long)  # hiding it would not show the message whole: it stays
        assert places() == before and position.isVisible() and not message_is_whole(status)
        status.showMessage(cut)
        QApplication.processEvents()
        assert not position.isVisible()
        status.clearMessage()
        assert places()[0] == before[0] and position.isVisible()
        status.showMessage(long)
        assert places() == before and position.isVisible()
        status.clearMessage()
        assert position.isVisible()

    @pytest.mark.parametrize("how", ["simulation", "message"])
    def test_a_window_narrowed_during_a_message_squeezes_nothing(
        self, crowded: MainWindow, how: str
    ) -> None:
        """The bar needs the same room whether it shows a message or not: a window that is
        narrowed while one is shown has no room for the position either, and the buttons and the
        zoom must not pay for it (as long as the message lasts, which can be the whole
        simulation).

        Where the position would cut the message, it leaves even with the room (``StatusRoom``):
        which widths those are depends on the font, down to its hinting, and so does whether the
        keys of the simulation are such a message. The position is only required never to be
        there without the room, and to be there with the room that any font leaves for the
        message.
        """
        window = crowded
        point_and_select(window)
        status, position = window.statusBar(), window._position
        if how == "simulation":
            window.act_simulation.setChecked(True)
        else:
            status.showMessage("Projet enregistré.")
        QApplication.processEvents()
        assert status.currentMessage()
        for width in (*reversed(WIDTHS), *WIDTHS):  # down to the narrowest, then up again
            resize(window, width)
            assert squeezed(status) == [], (how, width, window.width())
            if window.width() < status.minimumWidth() + takes_of(window):
                assert not position.isVisible(), (how, width, window.width())
        resize(window, 3000)  # the room for the message and the position, in any font
        assert position.isVisible() and status.currentMessage() and squeezed(status) == []
        resize(window, status.minimumWidth() + takes_of(window) - 10)
        if how == "message":  # a selection makes it wider than the narrowest window has room for
            assert window.width() < status.minimumWidth() + takes_of(window)
            assert not position.isVisible()
        assert squeezed(status) == []
        status.clearMessage()
        for _ in range(3):
            QApplication.processEvents()
        assert squeezed(status) == []
        if how == "message":
            assert not position.isVisible()

    def test_a_window_widened_during_a_message_has_the_position_back(
        self, crowded: MainWindow
    ) -> None:
        window = crowded
        point_and_select(window)
        status, position = window.statusBar(), window._position
        resize(window, status.minimumWidth() + takes_of(window) - 30)
        assert not position.isVisible()
        status.showMessage("Disque compilé.", 15000)
        QApplication.processEvents()
        assert not position.isVisible()
        resize(window, 1400, 850)  # the room is there, message or not
        assert position.isVisible() and squeezed(status) == []
        status.clearMessage()
        for _ in range(3):
            QApplication.processEvents()
        assert position.isVisible() and squeezed(status) == []


class TestWhatItShows:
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
        gauge = gauge_of(window)
        assert gauge.text() == f"≤ {format_size(assessment.size_bound, 1)} / {disc.label}"
        assert gauge.amounts() == (
            f"≤ {format_size(assessment.size_bound, 1)} / {format_size(usage.room, 1)}"
        )
        tip = gauge.tip_lines()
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
        gauge = gauge_of(window)
        assert gauge.text() == "Taille inconnue"
        assert gauge.amounts().startswith("— / ")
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
        gauge = gauge_of(window)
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
        on = sorted(key for key, action in checked(gauge_of(window)).items() if action)
        assert on == [("disc_type", "bd50"), ("video_quality", "fit")]

    def test_it_names_the_disc_and_the_format_of_its_video(self, window: MainWindow) -> None:
        gauge = gauge_of(window)
        assert (gauge.title(), gauge.short_title()) == ("Disque : BD-25 (1080p)", "BD-25 (1080p)")
        window.document.project.disc.frame_rate = FPS_25  # 1080 lines at 25: interlaced
        window.update_size_gauge()
        assert gauge.title() == "Disque : BD-25 (1080i)"
        window._set_disc_field("video_format", VideoFormat.HD_720)
        window.update_size_gauge()
        assert gauge.title() == "Disque : BD-25 (720p)"


class TestFollowing:
    def test_the_gauge_follows_every_change_of_the_size(
        self, window: MainWindow, sample_media: Path
    ) -> None:
        doc = window.document
        stack = doc.undo_stack
        project = doc.project
        gauge = gauge_of(window)
        before = gauge.text()

        path = Path("films/long.mkv")
        title_id = ops.add_title(doc, path, Analysis(path, info=info(10_800, path)))
        settle(window)
        assert_shows_the_project(window)
        longer = gauge.text()
        assert longer != before

        ops.delete_title(doc, title_id)
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() == before

        stack.undo()  # the title is back
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() == longer
        stack.redo()
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() == before

        ops.apply_analysis(doc, project.titles[1].id, info(5400))  # the bonus lasts 1 h 30 now
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() != before
        stack.undo()  # one step for the whole analysis
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() == before

        (sample_media / "musique.mp3").write_bytes(b"x")
        music = Path("musique.mp3")
        menu_id = project.menus[0].id
        for value in (MenuMusic(path=music), MenuMusic(path=music, duration_ms=90_000)):
            stack.push(SetFieldCommand.for_menu(doc, menu_id, "music", value, "Musique"))
            settle(window)
            assert_shows_the_project(window)
        assert gauge.text() != "Taille inconnue"
        stack.undo()  # a music whose length is not known: nothing can be counted
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() == "Taille inconnue"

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
        gauge = gauge_of(window)
        before = gauge.text()
        assert before.startswith("≤")
        outside = Rect(5000, 400, 480, 90)
        stack.push(SetFieldCommand.for_element(doc, menu.id, "btn-play", "rect", outside, "Bouger"))
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() == "Taille inconnue"
        assert "ne peut pas encore être compilé" in "\n".join(gauge.tip_lines())
        stack.undo()
        settle(window)
        assert_shows_the_project(window)
        assert gauge.text() == before

    def test_the_timer_runs_by_itself_once_the_changes_stop(self, window: MainWindow) -> None:
        gauge = gauge_of(window)
        window.document.project.titles[1].media = None
        window.document.titleChanged.emit(window.document.project.titles[1].id)
        assert window._size_timer.isActive() and gauge.text().startswith("≤")
        process_until(lambda: not window._size_timer.isActive())
        assert gauge.text() == "Taille inconnue"
        assert_shows_the_project(window)

    def test_the_window_waits_for_a_pause(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Ten changes make one computation, once they stop."""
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
        assert len(asked) == 1  # not one for each change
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

    def test_a_new_document_shows_at_once(self, window: MainWindow) -> None:
        window._size_timer.start()
        other = copy.deepcopy(window.document.project)
        analyze(other, 7200, 660)
        other.disc.disc_type = BD50
        window.set_document(ProjectDocument(other))
        assert not window._size_timer.isActive()  # nothing is left to be computed
        assert_shows_the_project(window)
        assert "BD-50" in gauge_of(window).text()


class TestChoosing:
    def test_the_disc_and_the_quality_are_chosen_in_the_gauge(self, window: MainWindow) -> None:
        gauge = gauge_of(window)
        doc = window.document
        stack, disc = doc.undo_stack, doc.project.disc
        assert (disc.disc_type, disc.video_quality) == (BD25, STANDARD) and stack.count() == 0

        gauge.choice_actions[("disc_type", BD50.value)].trigger()
        assert stack.count() == 1 and stack.undoText() == "Type de disque"
        assert disc.disc_type is BD50 and doc.is_modified
        assert not window._size_timer.isActive()  # shown at once, not after the pause
        assert_shows_the_project(window)
        assert "/ BD-50" in gauge.text()

        gauge.choice_actions[("video_quality", FIT.value)].trigger()
        assert stack.count() == 2 and stack.undoText() == "Qualité de la vidéo"
        assert disc.video_quality is FIT
        assert_shows_the_project(window)
        assert not gauge.look().hatched  # a fitted video: the size, not a bound

        window.act_undo.trigger()
        assert disc.video_quality is STANDARD and disc.disc_type is BD50
        settle(window)
        assert_shows_the_project(window)
        window.act_undo.trigger()
        assert disc.disc_type is BD25 and not doc.is_modified
        settle(window)
        assert_shows_the_project(window)
        assert "/ BD-25" in gauge.text()
        window.act_redo.trigger()
        window.act_redo.trigger()
        assert (disc.disc_type, disc.video_quality) == (BD50, FIT)
        settle(window)
        assert_shows_the_project(window)

    def test_the_choice_already_made_pushes_nothing(self, window: MainWindow) -> None:
        stack, disc = window.document.undo_stack, window.document.project.disc
        gauge = gauge_of(window)
        gauge.choice_actions[("disc_type", BD25.value)].trigger()
        gauge.choice_actions[("video_quality", STANDARD.value)].trigger()
        window._on_gauge_choice("disc_type", BD25)  # and the window does not take it either
        window._on_gauge_choice("video_quality", STANDARD)
        assert stack.count() == 0 and not window.document.is_modified
        assert (disc.disc_type, disc.video_quality) == (BD25, STANDARD)

    def test_the_dialog_shows_what_the_gauge_chose(self, window: MainWindow) -> None:
        gauge_of(window).choice_actions[("video_quality", FIT.value)].trigger()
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
        assert "/ BD-50" in gauge_of(window).text()
        window.act_undo.trigger()
        settle(window)
        assert "/ BD-25" in gauge_of(window).text()


class TestLock:
    def test_the_gauge_cannot_choose_while_the_dialog_is_open(self, window: MainWindow) -> None:
        stack, disc = window.document.undo_stack, window.document.project.disc
        gauge = gauge_of(window)
        assert gauge.isEnabled()
        dialog = window.compile_disc()
        assert not gauge.isEnabled()
        assert gauge.tip_lines()[-1] == LOCK
        assert HINT not in gauge.tip_lines()
        gauge.choice_actions[("video_quality", FIT.value)].trigger()  # nothing takes it
        window._on_gauge_choice("video_quality", FIT)  # and the window refuses it itself
        window._on_gauge_choice("disc_type", BD50)
        assert stack.count() == 0 and disc.video_quality is STANDARD and disc.disc_type is BD25
        # The numbers stay up to date meanwhile: what the dialog chooses shows in the gauge.
        dialog.quality_combo.setCurrentIndex(2)
        settle(window)
        assert not gauge.isEnabled()
        assert_locked_shows_the_project(window)
        dialog.reject()
        assert gauge.isEnabled()
        assert gauge.tip_lines()[-1] == HINT
        gauge.choice_actions[("disc_type", BD50.value)].trigger()
        assert disc.disc_type is BD50

    def test_it_cannot_choose_while_a_disc_is_compiled(self, window: MainWindow) -> None:
        window.disc_writer = BlockingWriter
        window.iso_backend = lambda: None
        stack, disc = window.document.undo_stack, window.document.project.disc
        gauge = gauge_of(window)
        dialog = window.compile_disc()
        try:
            assert dialog.start() and window._compiling()
            assert not gauge.isEnabled()
            window._on_gauge_choice("disc_type", BD50)
            assert stack.count() == 0 and disc.disc_type is BD25
        finally:
            dialog.request_cancel()
            assert dialog.wait()
        assert not window._compiling()
        # Compiled or stopped, the dialog is still open: the project is still not changed.
        assert not gauge.isEnabled()
        window._on_gauge_choice("disc_type", BD50)
        assert stack.count() == 0
        dialog.reject()
        assert gauge.isEnabled()
        window._on_gauge_choice("disc_type", BD50)
        assert disc.disc_type is BD50 and stack.count() == 1

    def test_a_dialog_opened_again_locks_again(self, window: MainWindow) -> None:
        for _ in range(2):
            dialog = window.compile_disc()
            assert not gauge_of(window).isEnabled()
            dialog.reject()
            assert gauge_of(window).isEnabled()

    @pytest.mark.parametrize("language_code", ["en", "de", "es", "it"])
    def test_the_reason_is_told_in_the_language_of_the_interface(
        self, window: MainWindow, language: None, language_code: str
    ) -> None:
        i18n.install(language_code)
        dialog = window.compile_disc()
        try:
            reason = gauge_of(window).tip_lines()[-1]
        finally:
            dialog.reject()
        assert reason == tr(LOCK) != LOCK
        if language_code == "en":
            assert "disc" in reason and "compile" in reason
