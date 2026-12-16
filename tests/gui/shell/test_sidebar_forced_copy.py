"""A forced copy in the list of titles of the panel on the left (issue #30, ported to 2.0).

The list says what the line "Analysis" of the "Title" tab says, and what the lists of 1.4.1 said:
a copy that the user forces is a warning (the amber mark, a square, with its words first), and a
forced copy that the disc cannot take is a failure (the red mark, a triangle, with its words),
judged against the disc of the project. So the rows are made again when the encoding or the box of
a title, or the frame rate or the video format of the disc, change. The engine decides what a state
is (``tests/core/test_media_import_copy.py``); this is what the panel draws of it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import shiboken6
from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QApplication, QListWidgetItem, QStyleOptionViewItem, QWidget

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell import sidebar
from bdstyler.gui.shell.sidebar import Sidebar
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    EncodingMode,
    FrameRate,
    MediaInfo,
    Project,
    Title,
    VideoFormat,
    VideoStreamInfo,
)

Listing = Callable[[], Sidebar]

#: A row is painted in an image of this size, which puts the mark of the title at (32, 14).
ROW = QRect(0, 0, 300, 28)
MARK = QPointF(32, 14)
#: Where the mark is, with nothing else of the row in it (the icon of the video ends before, the
#: name starts after).
AROUND_THE_MARK = QRect(26, 8, 14, 12)
#: What the amber mark covers: a square of six pixels a side, centered on the mark and aligned
#: on the pixels, so that none of them is half covered (a square one pixel too high or too
#: small is another mark).
AMBER_SQUARE = frozenset((x, y) for x in range(29, 35) for y in range(11, 17))


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    """The first title of the sample project, whose disc is 1080p at 23.976 pictures a second."""
    return doc.project.titles[0]


@pytest.fixture
def listing(doc: ProjectDocument) -> Iterator[Listing]:
    """``listing()``: the panel on the left on ``doc``, alone and not shown, its list of titles
    made now from the project as it is.
    """
    hosts: list[QWidget] = []

    def make() -> Sidebar:
        host = QWidget()
        hosts.append(host)
        panel = Sidebar(tokens.COMFORTABLE, host)
        panel.set_document(doc)
        return panel

    yield make
    for host in hosts:
        shiboken6.delete(host)


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.show_information = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


def media_of(*, width: int = 1920, height: int = 1080, rate: FrameRate = FPS_23_976) -> MediaInfo:
    """What the analysis says of an H.264 video of that size and rate, an hour long. The disc of
    the sample project is 1080p at 23.976 pictures a second: a video of 1920 × 1080 at that rate
    is its format.
    """
    return MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", profile="High", level="4.1", width=width, height=height,
            frame_rate=rate, average_frame_rate=rate, pixel_format="yuv420p",
        ),
    )  # fmt: skip


def analyse(title: Title, *, forced: bool = False, **video: Any) -> Title:
    """``title`` with the analysis of a video (``media_of``), asked to be copied (and forced to,
    or not).
    """
    title.media = media_of(**video)
    title.encoding = EncodingMode.REMUX
    title.copy_unchecked = forced
    return title


def row_of(panel: Sidebar, title: Title) -> QListWidgetItem:
    """The row of ``title`` in the list of the panel."""
    videos = panel.video_list
    row = videos.row_of(title.id)
    assert row >= 0, f"{title.name} is not in the list"
    return videos.item(row)


def state(panel: Sidebar, title: Title) -> str:
    """The symbol of the state of ``title``, as its row holds it."""
    return str(row_of(panel, title).data(sidebar._SYMBOL))


def words(panel: Sidebar, title: Title) -> str:
    """What follows the name of ``title`` in its row."""
    return str(row_of(panel, title).data(sidebar._DETAIL))


def painted(panel: Sidebar, title: Title) -> QImage:
    """The row of ``title`` as the list paints it, on black."""
    videos = panel.video_list
    option = QStyleOptionViewItem()
    option.font = videos.font()
    option.fontMetrics = QFontMetrics(videos.font())
    option.rect = ROW
    image = QImage(ROW.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.black)
    painter = QPainter(image)
    videos.itemDelegate().paint(painter, option, videos.indexFromItem(row_of(panel, title)))
    painter.end()
    return image


def color(panel: Sidebar, title: Title) -> str:
    """The color of the mark that the list draws before the name of ``title``."""
    return painted(panel, title).pixelColor(int(MARK.x()), int(MARK.y())).name()


def footprint(image: QImage) -> frozenset[tuple[int, int]]:
    """The pixels around the mark that it covers by half or more: ``image`` shows it on black,
    and its center is covered whole, whatever its color (a pixel that it covers by a sliver
    would make a disc and a square one shape).
    """

    def light(x: int, y: int) -> int:
        return max(image.pixelColor(x, y).getRgb()[:3])

    whole = light(int(MARK.x()), int(MARK.y()))
    assert whole > 0, "nothing is painted at the center of the mark"
    return frozenset(
        (x, y)
        for x in range(AROUND_THE_MARK.left(), AROUND_THE_MARK.right() + 1)
        for y in range(AROUND_THE_MARK.top(), AROUND_THE_MARK.bottom() + 1)
        if 2 * light(x, y) >= whole
    )


def shape(panel: Sidebar, title: Title) -> frozenset[tuple[int, int]]:
    """The shape of the mark that the list draws before the name of ``title``."""
    return footprint(painted(panel, title))


def shape_of(symbol: str) -> frozenset[tuple[int, int]]:
    """The shape that the list draws for ``symbol``, whatever the color."""
    image = QImage(ROW.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.black)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(tokens.current().warning))
    painter.drawPath(sidebar._state_mark(symbol, MARK))
    painter.end()
    return footprint(image)


def set_title(doc: ProjectDocument, title: Title, field: str, value: object) -> None:
    """A change of ``title`` that the panels and the undo stack make."""
    doc.undo_stack.push(SetFieldCommand.for_title(doc, title.id, field, value, "Titre"))


def set_disc(doc: ProjectDocument, field: str, value: object) -> None:
    """A change of the disc that the "Compile disc" dialog makes through the window."""
    doc.undo_stack.push(SetFieldCommand.for_project(doc, f"disc.{field}", value, "Disque"))


class TestAForcedCopy:
    """The row of a title whose copy is forced, on the disc of the sample project."""

    def test_it_is_a_warning_drawn_as_the_amber_square_with_its_words_first(
        self, listing: Listing, film: Title
    ) -> None:
        analyse(film, forced=True)
        panel = listing()
        assert state(panel, film) == "⚠"
        assert color(panel, film) == tokens.current().warning
        assert shape(panel, film) == shape_of("⚠") == AMBER_SQUARE
        # amber like the diamond of a conversion, but no other state has its shape
        assert shape_of("⚠") not in [shape_of(other) for other in "✓↻✗?"]
        assert words(panel, film) == "copie forcée · 1:00:00 · 2 chapitres"
        assert row_of(panel, film).toolTip().startswith("<qt>Film — copie forcée<br>")
        assert "impossible" not in row_of(panel, film).toolTip()

    def test_the_same_video_that_is_not_forced_is_ready_and_says_nothing(
        self, listing: Listing, film: Title
    ) -> None:
        analyse(film)
        panel = listing()
        assert state(panel, film) == "✓"
        assert color(panel, film) == tokens.current().success
        assert words(panel, film) == "1:00:00 · 2 chapitres"

    def test_the_other_rows_keep_their_own_marks(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        bonus = doc.project.titles[1]
        analyse(film, forced=True)
        panel = listing()
        assert (state(panel, bonus), words(panel, bonus)) == ("?", "non analysé")
        assert color(panel, bonus) == tokens.current().faint

    def test_a_forced_copy_that_the_disc_cannot_take_is_a_failure_with_its_words(
        self, listing: Listing, film: Title
    ) -> None:
        """A video of 720p at 50 pictures a second on a disc of 1080p at 23.976: the compilation
        would stop. The row says so before it is tried: red, the triangle, and the words.
        """
        analyse(film, width=1280, height=720, rate=FPS_50, forced=True)
        panel = listing()
        assert state(panel, film) == "✗"
        assert color(panel, film) == tokens.current().danger
        assert shape(panel, film) == shape_of("✗")
        # red like nothing else of the list, and no other state has its shape
        assert shape_of("✗") not in [shape_of(other) for other in "✓↻⚠?"]
        assert words(panel, film) == "copie forcée impossible · 1:00:00 · 2 chapitres"
        assert row_of(panel, film).toolTip().startswith("<qt>Film — copie forcée impossible<br>")

    def test_it_is_no_failure_for_a_video_that_would_only_be_encoded(
        self, listing: Listing, film: Title
    ) -> None:
        """The same video, its copy not forced: the plan encodes it, nothing stops."""
        analyse(film, width=1280, height=720, rate=FPS_50)
        panel = listing()
        assert state(panel, film) != "✗"
        assert "impossible" not in words(panel, film)

    def test_a_video_without_a_picture_keeps_its_red_mark_and_its_words(
        self, listing: Listing, film: Title
    ) -> None:
        film.media = MediaInfo(path=Path("films/sound.mka"), duration_ms=60_000)
        film.encoding, film.copy_unchecked = EncodingMode.REMUX, True  # nothing to force
        panel = listing()
        assert state(panel, film) == "✗"
        assert color(panel, film) == tokens.current().danger
        assert words(panel, film).startswith("aucune piste vidéo · ")

    @pytest.mark.parametrize(
        ("video_format", "rate", "expected"),
        [
            (VideoFormat.HD_1080, FPS_23_976, "⚠"),  # its own disc
            (VideoFormat.HD_1080, FPS_25, "✗"),  # the rate of the disc alone: it is at 25
            (VideoFormat.HD_720, FPS_23_976, "✗"),  # the format alone: a 1080 video, a 720p disc
        ],
    )
    def test_the_disc_is_judged_by_its_rate_and_by_its_format(
        self,
        listing: Listing,
        doc: ProjectDocument,
        film: Title,
        video_format: VideoFormat,
        rate: FrameRate,
        expected: str,
    ) -> None:
        """Both are asked of the disc of the project: without its format the video is judged
        against some disc, without its rate against any rate.
        """
        analyse(film, forced=True)
        doc.project.disc.video_format, doc.project.disc.frame_rate = video_format, rate
        assert state(listing(), film) == expected

    def test_the_video_of_a_720p_disc_is_a_warning_on_that_disc(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        analyse(film, width=1280, height=720, rate=FPS_50, forced=True)
        doc.project.disc.video_format, doc.project.disc.frame_rate = VideoFormat.HD_720, FPS_50
        panel = listing()
        assert state(panel, film) == "⚠"
        assert color(panel, film) == tokens.current().warning


class TestTheListFollowsWhatChangesTheState:
    """A row is made again when the encoding or the box of its title, or the frame rate or the
    video format of the disc, change: through the undo stack, as the panels and the dialogs do,
    and back again by undo and redo.
    """

    def test_the_box_of_the_title(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        analyse(film)
        panel = listing()
        assert state(panel, film) == "✓"
        set_title(doc, film, "copy_unchecked", True)
        assert state(panel, film) == "⚠"
        assert color(panel, film) == tokens.current().warning
        assert words(panel, film).startswith("copie forcée · ")
        doc.undo_stack.undo()
        assert state(panel, film) == "✓"
        assert color(panel, film) == tokens.current().success
        doc.undo_stack.redo()
        assert state(panel, film) == "⚠"

    @pytest.mark.parametrize("mode", [EncodingMode.AUTO, EncodingMode.TRANSCODE])
    def test_the_encoding_of_the_title(
        self, listing: Listing, doc: ProjectDocument, film: Title, mode: EncodingMode
    ) -> None:
        """Only a video that is copied is forced: the box stays ticked, but the list stops saying
        it once the video is encoded, and says it again when the copy is chosen again.
        """
        analyse(film, forced=True)
        panel = listing()
        assert state(panel, film) == "⚠"
        set_title(doc, film, "encoding", mode)
        assert film.copy_unchecked
        assert state(panel, film) == "✓" and "forcée" not in words(panel, film)
        assert color(panel, film) == tokens.current().success
        doc.undo_stack.undo()
        assert state(panel, film) == "⚠"
        doc.undo_stack.redo()
        assert state(panel, film) == "✓"
        set_title(doc, film, "encoding", EncodingMode.REMUX)
        assert state(panel, film) == "⚠"

    def test_the_frame_rate_of_the_disc(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        analyse(film, forced=True)
        panel = listing()
        assert state(panel, film) == "⚠"
        set_disc(doc, "frame_rate", FPS_25)  # a video at 23.976 is not copied onto a disc at 25
        assert state(panel, film) == "✗"
        assert color(panel, film) == tokens.current().danger
        assert words(panel, film).startswith("copie forcée impossible · ")
        doc.undo_stack.undo()
        assert state(panel, film) == "⚠"
        assert color(panel, film) == tokens.current().warning
        doc.undo_stack.redo()
        assert state(panel, film) == "✗"

    def test_the_video_format_of_the_disc_makes_a_forced_copy_a_failure(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        analyse(film, forced=True)
        panel = listing()
        assert state(panel, film) == "⚠"
        assert ops.set_video_format(doc, VideoFormat.HD_720) is not None  # the rate stays
        assert doc.project.disc.frame_rate == FPS_23_976
        assert state(panel, film) == "✗"
        assert color(panel, film) == tokens.current().danger
        doc.undo_stack.undo()  # the whole change of the format is one step
        assert doc.project.disc.video_format is VideoFormat.HD_1080
        assert state(panel, film) == "⚠"

    def test_the_video_format_of_the_disc_makes_it_a_warning_again(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        """A video of 720p at 23.976 cannot be copied onto the 1080 disc; it can onto a 720p disc,
        which keeps the rate.
        """
        analyse(film, width=1280, height=720, forced=True)
        panel = listing()
        assert state(panel, film) == "✗"
        assert ops.set_video_format(doc, VideoFormat.HD_720) is not None
        assert state(panel, film) == "⚠"
        assert color(panel, film) == tokens.current().warning
        doc.undo_stack.undo()
        assert state(panel, film) == "✗"
        doc.undo_stack.redo()
        assert state(panel, film) == "⚠"

    def test_a_video_at_another_rate_wants_the_disc_set_to_it_too(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        analyse(film, width=1280, height=720, rate=FPS_50, forced=True)
        panel = listing()
        assert state(panel, film) == "✗"
        ops.set_video_format(doc, VideoFormat.HD_720)  # the rate stays at 23.976
        assert state(panel, film) == "✗"
        set_disc(doc, "frame_rate", FPS_50)
        assert state(panel, film) == "⚠"
        assert color(panel, film) == tokens.current().warning

    def test_the_analysis_of_the_video(
        self, listing: Listing, doc: ProjectDocument, film: Title
    ) -> None:
        """What an analysis finds is a change of the title too: the row goes from "not analyzed"
        to the state that the forced copy has on this disc.
        """
        film.encoding, film.copy_unchecked = EncodingMode.REMUX, True
        panel = listing()
        assert state(panel, film) == "?"
        ops.apply_analysis(doc, film.id, media_of(width=1280, height=720, rate=FPS_50))
        assert state(panel, film) == "✗"
        ops.apply_analysis(doc, film.id, media_of())
        assert state(panel, film) == "⚠"
        doc.undo_stack.undo()
        assert state(panel, film) == "✗"


class TestTheWindow:
    """The list and the "Title" tab are one story, whoever changes it: the box of the tab, or the
    choices of the disc that the "Compile disc" dialog makes through the window.
    """

    @staticmethod
    def visible_dot(window: MainWindow, row: int) -> str:
        """The color that the user sees before the name of the title of ``row``."""
        videos = window._navigation.video_list
        area = videos.visualItemRect(videos.item(row))
        shot = videos.viewport().grab().toImage()
        ratio = shot.devicePixelRatio()
        x, y = int((area.left() + MARK.x()) * ratio), int(area.center().y() * ratio)
        return shot.pixelColor(x, y).name()

    @staticmethod
    def line(window: MainWindow) -> str:
        """What the line "Analysis" of the "Title" tab says."""
        return window._title_panel.status_label.text()

    def test_the_box_of_the_title_tab_changes_the_row_of_the_list(self, window: MainWindow) -> None:
        film = analyse(window.document.project.titles[0])
        window.document.projectChanged.emit()
        window.show_title(film.id)
        colors, videos = tokens.current(), window._navigation.video_list
        assert videos.item(0).data(sidebar._SYMBOL) == "✓"
        assert self.visible_dot(window, 0) == colors.success
        assert self.line(window).startswith("✓ conforme")
        window._title_panel.unchecked_check.click()
        assert videos.item(0).data(sidebar._SYMBOL) == "⚠"
        assert self.visible_dot(window, 0) == colors.warning
        assert self.line(window).startswith("⚠ copie forcée")
        window.act_undo.trigger()
        assert videos.item(0).data(sidebar._SYMBOL) == "✓"
        assert self.visible_dot(window, 0) == colors.success
        assert self.line(window).startswith("✓ conforme")

    def test_a_choice_of_the_disc_changes_the_list_and_the_tab_together(
        self, window: MainWindow
    ) -> None:
        film = analyse(window.document.project.titles[0], forced=True)
        window.document.projectChanged.emit()
        window.show_title(film.id)
        colors, videos = tokens.current(), window._navigation.video_list
        assert videos.item(0).data(sidebar._SYMBOL) == "⚠"
        assert self.line(window).startswith("⚠ copie forcée")
        window._set_disc_field("frame_rate", FPS_25)  # what the dialog does for the rate
        assert videos.item(0).data(sidebar._SYMBOL) == "✗"
        assert self.visible_dot(window, 0) == colors.danger
        assert self.line(window).startswith("✗ copie forcée impossible")
        window.act_undo.trigger()
        assert videos.item(0).data(sidebar._SYMBOL) == "⚠"
        assert self.visible_dot(window, 0) == colors.warning
        assert self.line(window).startswith("⚠ copie forcée")
        window._set_disc_field("video_format", VideoFormat.HD_720)  # and for the format
        assert videos.item(0).data(sidebar._SYMBOL) == "✗"
        assert self.visible_dot(window, 0) == colors.danger
        assert self.line(window).startswith("✗ copie forcée impossible")
        window.act_undo.trigger()
        assert videos.item(0).data(sidebar._SYMBOL) == "⚠"
        assert self.line(window).startswith("⚠ copie forcée")
