"""The picture of a video in a button, and the hole that it leaves, as Qt draws them.

A button that shows a video (``Button.thumbnail_title_id``) has, in the box that
:func:`bdstyler.core.thumbnail_area.thumbnail_layout` gives it, one of three things:

* the play sign, where the picture is not known (what :func:`painting.paint_button` draws);
* the picture of the video, in the editor and in the previews (:func:`paint_frame`);
* nothing, on the disc: the picture is in the background of the menu and the three pictures of the
  button are transparent where it is (:func:`punch_hole`).

The picture was extracted at the size of the box and goes in it one pixel on one pixel; it is cut
to the rounded outline of the fill of the button as it is with the widest border of its three
states (``widest_border``), so that a button with big round corners and a thick border does not
show the corners of its picture beyond that border, in any of the states. Experimental: not tried
on a player yet (since 2.2.0).
"""

from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QPainterPath

from bdstyler.core.thumbnail_area import Box, widest_border
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import Button

__all__ = ["paint_frame", "punch_hole"]


def paint_frame(painter: QPainter, button: Button, frame: Frame, box: Box) -> None:
    """Draws ``frame`` at the corner of ``box`` (from the corner of ``button``), opaque, only
    inside the rounded outline of its fill with the widest border of its states (the same for the
    three, which share the picture of the background), whatever clip the painter already has.
    """
    # The fourth byte is no opacity (the picture of a video has none), but Qt reads it as one when
    # an image of an "X" format is drawn over a picture that has an alpha channel: converting to
    # RGB32 sets it to 255.
    image = QImage(
        frame.rgba, frame.width, frame.height, 4 * frame.width, QImage.Format.Format_RGBX8888
    ).convertToFormat(QImage.Format.Format_RGB32)
    radius = button.style.corner_radius
    half = widest_border(button.style) / 2  # the fill goes to the middle of the border
    body = QRectF(0, 0, button.rect.width, button.rect.height).adjusted(half, half, -half, -half)
    outline = QPainterPath()
    outline.addRoundedRect(body, radius, radius)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)  # the clip is smooth too
    painter.setClipPath(outline, Qt.ClipOperation.IntersectClip)
    painter.drawImage(box[0], box[1], image)
    painter.restore()


def punch_hole(painter: QPainter, box: Box) -> None:
    """Makes the pixels of ``box`` transparent, whatever was drawn there: whole pixels, so that
    what is left is exactly nothing, and what is beside it exactly what it was.
    """
    left, top, right, bottom = box
    painter.save()
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    painter.fillRect(QRect(left, top, right - left, bottom - top), Qt.GlobalColor.transparent)
    painter.restore()
