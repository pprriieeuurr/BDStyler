"""The picture of a title at an instant, with what it takes to move through it.

:class:`FramePreview` is a picture, a slider over the video (:class:`ChapterSlider`, the chapters
marked on it), six buttons to step by ten seconds, one second or one picture and the instant in
``HH:MM:SS.mmm``. The chapter editor puts it above its table and the thumbnail picker in a dialog;
each one reads the instant from :attr:`FramePreview.time_ms` and listens to
:attr:`FramePreview.timeChanged`.

* **Every instant is a picture.** With a video, :meth:`~FramePreview.seek` snaps the instant to
  the picture shown at it and keeps it within the video (``core.frames``), so what the owner reads
  is the instant that extraction was asked for, and a good start for a chapter.
* **Nothing blocks.** The pictures come from a :class:`~bdstyler.gui.frame_loader.FrameLoader`
  (one extraction at a time, the latest instant wanted). Seeks are debounced, so a held key or a
  dragged handle asks once, and the previous picture stays until the new one is there.
* **Only what is seen is asked.** A hidden preview asks for nothing and cancels what runs (a
  window keeps its panes hidden in tabs): showing it asks for the current instant.
* **Every state keeps typing possible.** Without a picture to show (a template's slot, a video not
  analysed or without images, a file that is gone, ffmpeg missing or failing) a message replaces
  the picture; the instant is still kept and announced, so that the owner can use a typed
  timecode.

The widget is deleted safely while an extraction runs: the loader is its child.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from fractions import Fraction
from pathlib import Path

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QHideEvent,
    QImage,
    QPainter,
    QPaintEvent,
    QPalette,
    QPixmap,
    QShowEvent,
    QTextOption,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.chapters import format_timecode
from bdstyler.core.frames import (
    Frame,
    FrameCache,
    FrameKey,
    FrameSource,
    NoFrameError,
    Unavailable,
    frame_index,
    frame_key,
    frame_source,
    keep_offset,
    last_frame_ms,
    snap,
    step_frames,
    step_seconds,
    unavailable_text,
)
from bdstyler.i18n import tr
from bdstyler.models import Deinterlace, MediaInfo, Slideshow, Title

from .chapter_slider import MAX_MS, PAGE_SECONDS, ChapterSlider
from .frame_loader import FrameLoader

__all__ = ["DEBOUNCE_MS", "PREVIEW_WIDTH", "FramePreview", "PreviewState", "unavailable_text"]

#: Width (px) of the pictures asked of ffmpeg, whatever the width of the widget: sharp enough for
#: a panel on a high-density screen, quick to decode (640x360 RGBA is 921,600 bytes).
PREVIEW_WIDTH = 640
#: Quiet time (ms) after the last seek before a picture is asked for.
DEBOUNCE_MS = 150

#: Size (px) of the picture area when the panel is very narrow.
_MIN_HEIGHT, _MIN_WIDTH = 100, 120
#: Limits of the aspect of the picture area: a portrait video is pillarboxed in a square, an
#: ultra-wide one letterboxed, instead of making a panel taller than the window.
_MIN_ASPECT, _MAX_ASPECT = 1.0, 2.5
_DEFAULT_ASPECT = 16 / 9
#: A picture whose aspect differs from the reserved one by more than this (a fraction) takes
#: over, so that a rounding of a few pixels does not move the controls under the picture.
_ASPECT_TOLERANCE = 0.01
#: Share of the text colour in the colour of the message (the rest is the background).
_MESSAGE_WEIGHT = 0.75
#: Longest cause of a failure shown in the picture area (characters).
_DETAIL_LIMIT = 160
#: The step buttons repeat while held: delay and period (ms).
_REPEAT_DELAY_MS, _REPEAT_PERIOD_MS = 400, 100
#: Space between the step buttons and the instant (px): the row of the fine steps is the widest of
#: the preview, and a font wider than the usual ones (DejaVu Sans) would push it past the panel.
_STEP_SPACING = 2
_RGBA = QImage.Format.Format_RGBA8888


class PreviewState(StrEnum):
    """What the picture area shows."""

    #: Nothing is asked: no title, or the preview is hidden (the picture shown, if any, is kept).
    IDLE = "idle"
    #: A picture is being extracted; the previous one is kept meanwhile.
    LOADING = "loading"
    #: The picture of the current instant.
    SHOWN = "shown"
    #: The title cannot show a picture (see :class:`~bdstyler.core.frames.Unavailable`).
    UNAVAILABLE = "unavailable"
    #: The extraction failed (ffmpeg missing, failing, no picture at this instant).
    FAILED = "failed"


def _message_colour(palette: QPalette) -> QColor:
    """The colour of the message in place of the picture: the text colour a little toned down
    towards the background. The disabled text colour of the palette (about 2:1 on white) is too
    faint for what is the whole content of the area, and the text colour itself would pass for a
    picture.
    """
    text, base = palette.color(QPalette.ColorRole.Text), palette.color(QPalette.ColorRole.Base)
    weight = _MESSAGE_WEIGHT
    return QColor(
        round(text.red() * weight + base.red() * (1 - weight)),
        round(text.green() * weight + base.green() * (1 - weight)),
        round(text.blue() * weight + base.blue() * (1 - weight)),
    )


def _limited(aspect: float) -> float:
    return min(max(aspect, _MIN_ASPECT), _MAX_ASPECT)


def _display_aspect(title: Title) -> float:
    """Width over height that the picture of ``title`` will have, from the analysis: the display
    aspect, which counts the shape of the pixels, else the size of the picture.
    """
    video = title.media.video if title.media is not None else None
    if video is None:
        return _DEFAULT_ASPECT
    width, _, height = (video.display_aspect_ratio or "").partition(":")
    if width.isdecimal() and height.isdecimal() and int(width) > 0 and int(height) > 0:
        return _limited(int(width) / int(height))
    if video.width > 0 and video.height > 0:
        return _limited(video.width / video.height)
    return _DEFAULT_ASPECT


def _failure_text(error: BaseException) -> str:
    """The words for a failure: one line of the cause, not the whole report of ffmpeg."""
    if isinstance(error, NoFrameError):
        return tr("Pas d'image à cet instant.")
    detail = " ".join(str(error).split())
    if len(detail) > _DETAIL_LIMIT:
        detail = detail[: _DETAIL_LIMIT - 1].rstrip() + "…"
    return tr("L'image n'a pas pu être lue : {detail}").format(detail=detail)


class _Picture(QWidget):
    """The picture, scaled smoothly to the width of the widget, or a message in its place.

    Its height follows its width (``heightForWidth``) from an aspect that is reserved when the
    title is known, so that the controls below do not move when the first picture arrives.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._image: QImage | None = None
        self._text = ""
        self._aspect = _DEFAULT_ASPECT
        #: The picture scaled for the last paint, with what it was scaled for.
        self._scaled: tuple[tuple[int, int, int, float], QPixmap] | None = None
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setAccessibleName(tr("Image de la vidéo"))

    # ------------------------------------------------------------------ what it shows
    @property
    def message(self) -> str:
        return self._text

    def reserve(self, aspect: float) -> None:
        """The area has this width over height from now on (until a picture says otherwise)."""
        aspect = _limited(aspect)
        if aspect != self._aspect:
            self._aspect = aspect
            self.updateGeometry()
            self.update()

    def show_image(self, image: QImage) -> None:
        self._image, self._text = image, ""
        self.setAccessibleDescription("")
        shape = _limited(image.width() / max(image.height(), 1))
        if abs(shape - self._aspect) > self._aspect * _ASPECT_TOLERANCE:
            self.reserve(shape)
        self.update()

    def show_message(self, text: str) -> None:
        """``text`` in place of the picture (``""``: an empty area)."""
        self._image, self._text, self._scaled = None, text, None
        self.setAccessibleDescription(text)
        self.update()

    # ------------------------------------------------------------------ size
    def heightForWidth(self, width: int) -> int:
        return max(_MIN_HEIGHT, round(width / self._aspect))

    def sizeHint(self) -> QSize:
        return QSize(PREVIEW_WIDTH // 2, self.heightForWidth(PREVIEW_WIDTH // 2))

    def minimumSizeHint(self) -> QSize:
        return QSize(_MIN_WIDTH, _MIN_HEIGHT)

    # ------------------------------------------------------------------ painting
    def paintEvent(self, event: QPaintEvent) -> None:
        palette = self.palette()
        painter = QPainter(self)
        painter.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        inner = self.rect().adjusted(1, 1, -1, -1)
        if self._image is not None:
            pixmap = self._pixmap(inner.size())
            size = pixmap.deviceIndependentSize()
            painter.drawPixmap(
                QPoint(
                    inner.x() + (inner.width() - round(size.width())) // 2,
                    inner.y() + (inner.height() - round(size.height())) // 2,
                ),
                pixmap,
            )
        elif self._text:
            painter.setPen(_message_colour(palette))
            painter.drawText(
                QRectF(inner.adjusted(8, 8, -8, -8)),
                self._text,
                QTextOption(Qt.AlignmentFlag.AlignCenter),
            )
        painter.setPen(palette.color(QPalette.ColorRole.Mid))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.end()

    def _pixmap(self, room: QSize) -> QPixmap:
        """The picture scaled to fit ``room``, kept until the picture or the room changes (a
        repaint costs a draw, not a rescale).
        """
        image = self._image
        assert image is not None
        ratio = self.devicePixelRatioF()
        key = (image.cacheKey(), room.width(), room.height(), ratio)
        if self._scaled is None or self._scaled[0] != key:
            fitted = image.size().scaled(room, Qt.AspectRatioMode.KeepAspectRatio)
            pixmap = QPixmap.fromImage(
                image.scaled(
                    fitted * ratio,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            pixmap.setDevicePixelRatio(ratio)
            self._scaled = (key, pixmap)
        return self._scaled[1]


class FramePreview(QWidget):
    """A title's picture at an instant, and the controls to move the instant."""

    #: The instant (ms) changed, by the user or by the owner (:meth:`seek`): emitted at each seek.
    timeChanged = Signal(int)
    #: The source was read again and is not what it was (another title, a file that went, an
    #: analysis that changed): what the owner may ask of the preview (``can_seek``) may differ.
    sourceChanged = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        cache: FrameCache | None = None,
        debounce_ms: int = DEBOUNCE_MS,
    ) -> None:
        super().__init__(parent)
        self._title: Title | None = None
        #: What the source was read for: the id and path of the title, its analysis (compared
        #: with ``is``: a new analysis replaces the object) and its deinterlacing, which decides
        #: whether the pictures are deinterlaced.
        self._title_id: str | None = None
        self._path: Path | None = None
        self._media: MediaInfo | None = None
        self._deinterlace: Deinterlace | None = None
        self._slideshow: Slideshow | None = None  # compared with ``is``, as the analysis
        self._source: FrameSource | None = None
        self._reason: Unavailable | None = None
        self._time_ms = 0
        self._state = PreviewState.IDLE
        self._image: QImage | None = None
        #: The key of ``_image``; ``None`` when no picture is shown.
        self._shown: FrameKey | None = None
        #: When the picture of ``_image`` shows (:attr:`~bdstyler.encoders.ffmpeg.Frame.time`).
        self._shown_time: Fraction | None = None
        #: The instant of the last step and when the picture there is expected to show, for a
        #: step taken before that picture is read.
        self._expected: tuple[int, Fraction] | None = None
        #: The key of the picture being extracted.
        self._wanted: FrameKey | None = None

        self._picture = _Picture()
        self.slider = ChapterSlider()
        self.slider.seekRequested.connect(self.seek)
        self.slider.stepRequested.connect(self._step)
        self._time_label = QLabel(format_timecode(0))
        self._time_label.setAccessibleName(tr("Instant"))
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        digits = self._time_label.fontMetrics().horizontalAdvance("00:00:00.000")
        self._time_label.setMinimumWidth(digits + 8)
        # the keys of the slider: Page up goes forward, Page down back ("Page précédente" is the
        # name of Page up on a French keyboard)
        self.back_ten = self._step_button(
            "−10 s", tr("Reculer de dix secondes"), tr("Page suivante"), 0, -PAGE_SECONDS
        )
        self.back_second = self._step_button(
            "−1 s", tr("Reculer d'une seconde"), tr("Maj + ←"), 0, -1
        )
        self.back_frame = self._step_button("‹", tr("Image précédente"), "←", -1, 0)
        self.forward_frame = self._step_button("›", tr("Image suivante"), "→", 1, 0)
        self.forward_second = self._step_button(
            "+1 s", tr("Avancer d'une seconde"), tr("Maj + →"), 0, 1
        )
        self.forward_ten = self._step_button(
            "+10 s", tr("Avancer de dix secondes"), tr("Page précédente"), 0, PAGE_SECONDS
        )
        #: The six step buttons, from the farthest back to the farthest forward.
        self.step_buttons = (
            self.back_ten,
            self.back_second,
            self.back_frame,
            self.forward_frame,
            self.forward_second,
            self.forward_ten,
        )
        self.note_label = QLabel(
            tr(
                "Si ce titre est copié sans réencodage, le chapitre commencera à l'image "
                "clé la plus proche, qui peut différer de l'image affichée."
            )
        )
        self.note_label.setWordWrap(True)
        self.note_label.setEnabled(False)  # grayed-out text: just information
        self.note_label.setVisible(False)

        # The coarse steps flank the slider; the fine ones and the instant are under it: a panel
        # of 310 px has no room for six buttons and the instant in one row.
        moving = QHBoxLayout()
        moving.setSpacing(_STEP_SPACING)
        moving.addWidget(self.back_ten)
        moving.addWidget(self.slider, 1)
        moving.addWidget(self.forward_ten)
        controls = QHBoxLayout()
        controls.setSpacing(_STEP_SPACING)
        controls.addWidget(self.back_second)
        controls.addWidget(self.back_frame)
        controls.addStretch(1)
        controls.addWidget(self._time_label)
        controls.addStretch(1)
        controls.addWidget(self.forward_frame)
        controls.addWidget(self.forward_second)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._picture)
        layout.addLayout(moving)
        layout.addLayout(controls)
        layout.addWidget(self.note_label)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(debounce_ms)
        self._timer.timeout.connect(self._request)
        # a child: deleting the preview ends the loader, and the extraction that runs for it
        self._loader = FrameLoader(cache, parent=self)
        self._loader.loaded.connect(self._on_loaded)
        self._loader.failed.connect(self._on_failed)
        self._show_nothing()
        self._sync_controls()

    def _step_button(
        self, text: str, name: str, keys: str, frames: int, seconds: int
    ) -> QToolButton:
        """A button that steps by ``frames`` pictures or ``seconds`` seconds, again and again
        while it is held (the seeks are debounced, so the picture follows the last one).
        """
        button = QToolButton()
        button.setProperty("variant", "step")  # a short text: no room for the padding of the others
        button.setText(text)
        button.setToolTip(f"{name} ({keys})")
        button.setAccessibleName(name)
        button.setAutoRepeat(True)
        button.setAutoRepeatDelay(_REPEAT_DELAY_MS)
        button.setAutoRepeatInterval(_REPEAT_PERIOD_MS)
        button.clicked.connect(lambda _checked=False: self._step(frames, seconds))
        return button

    # ------------------------------------------------------------------ what the owner reads
    @property
    def time_ms(self) -> int:
        """The instant shown (or to be shown), in ms: that of a picture when there is a video."""
        return self._time_ms

    @property
    def state(self) -> PreviewState:
        return self._state

    @property
    def can_seek(self) -> bool:
        """The title has pictures to move through (otherwise only the instant is kept)."""
        return self._source is not None

    @property
    def message(self) -> str:
        """What stands in the place of the picture, ``""`` while a picture is shown."""
        return self._picture.message

    def current_image(self) -> QImage | None:
        """The picture shown, as extracted (not scaled to the widget), ``None`` if none."""
        return self._image

    # ------------------------------------------------------------------ what it is given
    def set_source(self, title: Title | None) -> None:
        """Shows the pictures of ``title`` (``None``: nothing).

        Asking again for the same title, path, analysis, deinterlacing and slideshow changes
        nothing (the editor does at each refresh). Another title starts at 0; the same one,
        analysed again, deinterlaced otherwise or with other photos, keeps its instant within its
        new video.
        """
        title_id = None if title is None else title.id
        path = None if title is None else title.source_path
        media = None if title is None else title.media
        deinterlace = None if title is None else title.deinterlace
        slideshow = None if title is None else title.slideshow
        if (
            title_id == self._title_id
            and path == self._path
            and media is self._media
            and deinterlace is self._deinterlace
            and slideshow is self._slideshow
        ):
            self._title = title  # the model may hand another object for the same title (undo)
            return
        new_title = title_id != self._title_id
        self._title, self._title_id, self._path, self._media = title, title_id, path, media
        self._deinterlace, self._slideshow = deinterlace, slideshow
        self._load_source(new_title=new_title)

    def set_chapters(self, times_ms: Iterable[int], selected: int | None = None) -> None:
        """Marks the chapters on the slider (``selected``: the instant of the one to stress)."""
        self.slider.set_chapters(times_ms, selected)

    def set_copy_note(self, shown: bool) -> None:
        """Tells, or not, that a copied video starts its chapters at key pictures."""
        self.note_label.setVisible(shown)

    def hide_instant(self) -> None:
        """For a window that shows the instant in a field of its own, as the frame picker."""
        self._time_label.hide()

    def seek(self, ms: int, *, now: bool = False, exact: bool = False) -> None:
        """Moves to ``ms``: the instant of the picture shown there, within the video (without a
        video, ``ms`` as it is, from 0 to ``MAX_MS``: the signal and the slider count in 32 bits).
        ``exact``: ``ms`` itself, kept within the video, as a chapter has it: on a video whose
        picture starts after its sound, the pictures fall between the instants of the grid, and
        that of the grid shows the next one. ``timeChanged`` follows; the picture comes after a
        quiet time, or at once with ``now``.
        """
        source = self._source
        if source is None:
            ms = max(ms, 0)
        else:
            shown = snap(source, ms)
            ms = min(max(ms, 0), shown) if exact else shown
        ms = min(ms, MAX_MS)
        self._time_ms = ms
        self.slider.set_time(ms)
        self._time_label.setText(format_timecode(ms))
        self.timeChanged.emit(ms)
        self._timer.stop()
        if source is not None:
            if now:
                self._request()
            else:
                self._timer.start()

    def stop(self) -> None:
        """Asks for nothing and drops what runs; the picture shown stays."""
        self._timer.stop()
        self._loader.cancel()
        self._wanted = None
        if self._state is PreviewState.LOADING:
            self._state = PreviewState.IDLE

    # ------------------------------------------------------------------ source
    def _load_source(self, *, new_title: bool) -> None:
        """Reads the source of the title (one ``stat``) and brings every part up to date."""
        title = self._title
        found = None if title is None else frame_source(title)
        source = found if isinstance(found, FrameSource) else None
        reason = found if isinstance(found, Unavailable) else None
        if source == self._source and reason == self._reason and not new_title:
            return
        self.stop()
        self._source, self._reason = source, reason
        self._image = self._shown = None
        self._shown_time = self._expected = None
        self._sync_controls()
        if title is not None:
            self._picture.reserve(_display_aspect(title))
        self._show_nothing()
        self.sourceChanged.emit()
        if new_title:
            self.seek(0, now=True)
        elif source is not None:
            self.seek(self._time_ms, now=True)

    def _sync_controls(self) -> None:
        """The slider and the step buttons move through the video, if there is one."""
        source = self._source
        self.slider.set_span(None if source is None else last_frame_ms(source))
        for button in self.step_buttons:
            button.setEnabled(source is not None)

    def _show_nothing(self) -> None:
        """The picture area without a picture: the message of the reason, if there is one."""
        if self._reason is None:
            self._picture.show_message("")
            self._state = PreviewState.IDLE
        else:
            self._picture.show_message(unavailable_text(self._reason))
            self._state = PreviewState.UNAVAILABLE

    # ------------------------------------------------------------------ requests
    def _step(self, frames: int, seconds: int) -> None:
        source = self._source
        if source is None:
            return
        if frames:
            target = step_frames(source, self._time_ms, frames)
        elif seconds:
            target = step_seconds(source, self._time_ms, seconds)
        else:
            return
        shown = self._picture_time()
        instant = keep_offset(source, self._time_ms, target, shown)
        if shown is not None and instant != self._time_ms and not source.irregular:
            # (a step that the grid cannot count is one forward, at the end of a late picture's)
            moved = frame_index(source, target) - frame_index(source, self._time_ms)
            self._expected = (instant, shown + (moved or 1) / source.fps)
        self.seek(instant, exact=True)

    def _picture_time(self) -> Fraction | None:
        """When the picture of the current instant shows: as read, else as the step that came
        here expects it; ``None``: not told.
        """
        if self._shown is not None and self._shown.time_ms == self._time_ms:
            return self._shown_time
        if self._expected is not None and self._expected[0] == self._time_ms:
            return self._expected[1]
        return None

    def _request(self) -> None:
        """Asks for the picture of the current instant, if it is seen and not there already."""
        source = self._source
        if source is None or not self.isVisible():
            return
        key = frame_key(source, self._time_ms, PREVIEW_WIDTH)
        if key == self._shown:  # the picture on show is the right one (or is again)
            self._loader.cancel()
            self._wanted = None
            self._state = PreviewState.SHOWN
            return
        self._wanted = key
        self._state = PreviewState.LOADING
        if self._image is None:
            self._picture.show_message(tr("Lecture de l'image…"))
        self._loader.request(key)  # may deliver at once: the state is set before

    def _on_loaded(self, key: FrameKey, frame: Frame) -> None:
        if key != self._wanted:
            return  # the picture of an instant that is not the one wanted any more
        self._wanted = None
        image = QImage(frame.rgba, frame.width, frame.height, frame.width * 4, _RGBA).copy()
        self._image, self._shown, self._shown_time = image, key, frame.time
        self._picture.show_image(image)
        self._state = PreviewState.SHOWN

    def _on_failed(self, key: FrameKey, error: BaseException) -> None:
        if key != self._wanted:
            return
        self._wanted = None
        self._image = self._shown = None
        self._picture.show_message(_failure_text(error))
        self._state = PreviewState.FAILED

    # ------------------------------------------------------------------ visibility
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._title is not None:
            self._load_source(new_title=False)  # the file may have changed while hidden
        self._request()

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self.stop()
