"""The preview of the look of the subtitles, in the Compile dialog: a sample of two lines drawn
the way the disc will have it, on a picture that stands for a film.

The sample goes through the real chain, only smaller: the style that the project asks for
(:func:`~bdstyler.core.subtitle_look.subtitle_style`, for the 1080 or the 720 picture of the
disc), the renderer of the desktop (:func:`~bdstyler.gui.subtitle_raster.render_screen`, about
3 to 8 ms for two lines: on the interface thread, no worker), then the pixels as the PGS stream
shows them (:func:`~bdstyler.bdmv.pgs_preview.displayed`: the palette gives the colors and the
steps of opacity), laid over a neutral 16:9 background — a dark half and a light half, so that the
outline can be judged on both — and scaled down. A dotted line marks the title safe area (5 %
of each side), the one that the margins of the subtitles stay inside.

What it shows is the look of the disc, the box behind the text included (the box is part of the
picture that the renderer draws, and of the palette that the preview applies). A subtitle track
that has a look of its own is not previewed.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QWidget

from bdstyler.bdmv.pgs_preview import displayed
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.gui.subtitle_raster import RasterError, render_screen
from bdstyler.i18n import tr
from bdstyler.models import DiscSettings
from bdstyler.subtitles import Block, SubtitleStyle, parse_srt, screens

__all__ = ["SubtitlePreview", "preview_image", "sample_blocks"]

#: Width of the preview, in logical pixels.
PREVIEW_WIDTH = 336
#: What the film is in the preview: a dark half and a light half.
_DARK, _LIGHT = QColor("#2f3b4a"), QColor("#c3ccd5")
#: The title safe area: 5 % of the width and of the height, on each side.
_SAFE = 0.05


def sample_blocks() -> tuple[Block, ...]:
    """The two lines of the sample, the second with one word in italics, in the language of the
    interface.
    """
    text = tr("Voici un exemple de sous-titre,\navec un mot en <i>italique</i>.")
    parsed = parse_srt(f"1\n00:00:00,000 --> 00:00:05,000\n{text}\n")
    (shot,) = screens(parsed.cues)
    return shot.blocks


def preview_image(disc: DiscSettings, width: int, ratio: float = 1.0) -> QImage:
    """The preview of the look of ``disc``: ``width`` logical pixels wide (``ratio`` device
    pixels to each), as high as the picture of the disc says. ``RasterError`` if Qt has no font
    to draw with.
    """
    style = subtitle_style(disc)
    picture = render_screen(sample_blocks(), style)
    shown = None if picture is None else displayed(picture, style.fill, style.outline)
    pixel_width = max(1, round(width * ratio))
    pixel_height = max(1, round(pixel_width * style.frame_height / style.frame_width))
    image = QImage(pixel_width, pixel_height, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    try:
        painter.fillRect(0, 0, pixel_width // 2, pixel_height, _DARK)
        painter.fillRect(pixel_width // 2, 0, pixel_width - pixel_width // 2, pixel_height, _LIGHT)
        _safe_area(painter, pixel_width, pixel_height)
        if shown is not None:
            scale = pixel_width / style.frame_width
            layer = QImage(
                shown.rgba, shown.width, shown.height, QImage.Format.Format_RGBA8888
            ).convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
            layer = layer.scaled(
                max(1, round(shown.width * scale)),
                max(1, round(shown.height * scale)),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawImage(QPointF(shown.x * scale, shown.y * scale), layer)
    finally:
        painter.end()
    image.setDevicePixelRatio(ratio)
    return image


def _safe_area(painter: QPainter, width: int, height: int) -> None:
    pen = QPen(QColor(128, 128, 128, 170))
    pen.setStyle(Qt.PenStyle.DotLine)
    painter.setPen(pen)
    painter.drawRect(
        QRectF(
            width * _SAFE,
            height * _SAFE,
            width * (1 - 2 * _SAFE) - 1,
            height * (1 - 2 * _SAFE) - 1,
        )
    )


class SubtitlePreview(QLabel):
    """The preview as a widget: :meth:`show_look` draws the look of a disc. It reads the disc
    settings and changes nothing.
    """

    def __init__(self, disc: DiscSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        #: The style that the picture shows, ``None`` while it shows none.
        self.shown_style: SubtitleStyle | None = None
        self.show_look(disc)

    def show_look(self, disc: DiscSettings) -> None:
        """Draws the sample with the look of ``disc``. A machine without a font to draw with
        gets a sentence in its place: the dialog is not to fail for a preview.
        """
        style = subtitle_style(disc)
        try:
            image = preview_image(disc, PREVIEW_WIDTH, self.devicePixelRatioF())
        except RasterError as error:
            self.shown_style = None
            self.setPixmap(QPixmap())
            self.setText(tr("Aperçu indisponible : {error}").format(error=error))
            self.setFixedWidth(PREVIEW_WIDTH)
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
            return
        self.shown_style = style
        self.setPixmap(QPixmap.fromImage(image))
        self.setFixedSize(
            round(image.width() / image.devicePixelRatio()) + 2 * self.frameWidth(),
            round(image.height() / image.devicePixelRatio()) + 2 * self.frameWidth(),
        )
