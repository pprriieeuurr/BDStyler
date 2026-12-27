"""The toolbar under the title bar, as in the concept drawing: what to add to the menu, the
videos and menus, the arrangement of the selection, then how full the disc may get, "Compile" and
"Burn".

It takes the room there is: a narrow window shows the arrangement as icons alone, then the other
commands too.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import NamedTuple

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QActionEvent,
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPaintEvent,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLayout,
    QMenu,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.pipeline import DiscUsage
from bdstyler.i18n import format_size, tr

from ..design import icons
from ..design.tokens import Metrics, current, fits_color
from ..design.widgets import label, separator
from ..size_gauge import SizeGauge
from .commands import CommandButton, plain_text, tool_tip

__all__ = ["DiscGauge", "Tool", "ToolButton", "Toolbar"]


def _invalidate(layout: QLayout | None) -> None:
    """``layout`` and every layout inside it forget the sizes they computed."""
    if layout is None:
        return
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is not None:
            _invalidate(item.layout())
    layout.invalidate()


class Tool(NamedTuple):
    """A command of the toolbar: its action, its icon and the short label under it."""

    action: QAction
    icon: str
    label: str


class ToolButton(CommandButton):
    """An icon over its label, that follows an action."""

    def __init__(self, tool: Tool) -> None:
        super().__init__()
        self._tool = tool
        self.setProperty("variant", "tool")
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setIconSize(QSize(20, 20))
        self.setDefaultAction(tool.action)
        self.set_labelled(True)
        if tool.action.menu() is not None:
            self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._restore_look()

    def set_labelled(self, labelled: bool) -> None:
        self.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextUnderIcon
            if labelled
            else Qt.ToolButtonStyle.ToolButtonIconOnly
        )
        self._labelled = labelled

    def actionEvent(self, event: QActionEvent) -> None:
        super().actionEvent(event)  # Qt copies the text and the icon of the action again
        if event.type() == QEvent.Type.ActionChanged:
            self._restore_look()

    def restyle(self) -> None:
        """The colors changed: the icon is drawn again."""
        self._restore_look()

    def _restore_look(self) -> None:
        self.setText(self._tool.label)
        self.setIcon(icons.themed_icon(self._tool.icon, current()))
        action = self.defaultAction()
        if action is not None:
            self.setToolTip(tool_tip(action))
            self.setAccessibleName(plain_text(action.text()).rstrip("…"))


class ActionPushButton(QPushButton):
    """A push button that follows an action: its state and what it says it does."""

    def __init__(self, action: QAction, text: str, icon_name: str, *, primary: bool) -> None:
        super().__init__(text)
        self._action = action
        self._icon = icon_name
        self.setProperty("variant", "primary" if primary else "secondary")
        self.setAutoDefault(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(16, 16))
        self.clicked.connect(self._trigger)
        action.changed.connect(self._follow)
        self._follow()

    def _trigger(self) -> None:
        self._action.trigger()

    def restyle(self) -> None:
        """The colors changed: the icon is drawn again."""
        self._follow()

    def _follow(self) -> None:
        colors = current()
        primary = self.property("variant") == "primary"
        draw = icons.primary_icon if primary else icons.themed_icon
        self.setIcon(draw(self._icon, colors))
        self.setEnabled(self._action.isEnabled())
        self.setToolTip(tool_tip(self._action))


#: The room of the chevron of the disc gauge at the end of its bar, the gap before it included.
_CHEVRON_ROOM = 16


class DiscGauge(SizeGauge):
    """The size gauge as the concept drawing shows it: the disc and the format of the video,
    the size against the room of the disc, and a bar under them. Clicked, it offers the disc and
    the quality, as the gauge it derives from.
    """

    #: The room it asks for changed (the disc, the format, the font): the toolbar asks the window
    #: for it.
    hint_changed = Signal()

    def __init__(self, *, parent: QWidget | None = None) -> None:
        super().__init__(parent=parent)
        self._format = ""
        self._usage_shown: DiscUsage | None = None
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)  # a click opens its menu
        self._width = 230

    def _ask_again(self) -> None:
        self.updateGeometry()
        self.hint_changed.emit()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self._ask_again()
        elif event.type() == QEvent.Type.EnabledChange:
            if self.isEnabled():
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:  # locked: a click does nothing
                self.unsetCursor()

    def set_compact(self, compact: bool) -> None:
        self._width = 212 if compact else 240
        self._ask_again()

    def set_format(self, text: str) -> None:
        """The format of the video of the disc, such as "1080p"."""
        self._format = text
        self._ask_again()
        self.update()

    def set_usage(self, usage: DiscUsage | None) -> None:
        self._usage_shown = usage
        self._ask_again()
        super().set_usage(usage)

    def title(self) -> str:
        """The first words: the disc, and the format of the video."""
        usage = self._usage_shown
        if usage is None:
            return tr("Disque")
        disc = usage.disc_type.label
        if self._format:
            return tr("Disque : {disc} ({format})").format(disc=disc, format=self._format)
        return tr("Disque : {disc}").format(disc=disc)

    def short_title(self) -> str:
        """The disc and the format alone, shown where the title does not fit."""
        usage = self._usage_shown
        if usage is None:
            return self.title()
        disc = usage.disc_type.label
        return f"{disc} ({self._format})" if self._format else disc

    def amounts(self) -> str:
        """The size the disc may take, against what it holds."""
        usage = self._usage_shown
        if usage is None:
            return ""
        room = format_size(usage.room, 1)
        if usage.size_bound is None:
            return tr("— / {room}").format(room=room)
        return tr("≤ {size} / {room}").format(size=format_size(usage.size_bound, 1), room=room)

    def _texts_width(self) -> int:
        """What it takes to paint the disc and the format whole beside the sizes, 8 px from each
        side and from each other, in the 11 px of :meth:`paintEvent`. The sizes are measured at
        their widest (99,9 of 50,0 GB, not what the project holds now), so that the width does not
        change with each edit: the gauge asks for as much as the font wants, a wider one such as
        DejaVu Sans more than Segoe UI.
        """
        font = QFont(self.font())
        font.setPixelSize(11)
        metrics = QFontMetricsF(font)
        amounts = tr("≤ {size} / {room}").format(
            size=format_size(99_900_000_000, 1), room=format_size(50_000_000_000, 1)
        )
        title = metrics.horizontalAdvance(self.short_title())
        return math.ceil(16 + title + 8 + metrics.horizontalAdvance(amounts))

    def sizeHint(self) -> QSize:
        return QSize(max(self._width, self._texts_width()), 40)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, event: QPaintEvent) -> None:
        colors = current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if (self.underMouse() and self.isEnabled()) or self.hasFocus():
            painter.setPen(QColor(colors.accent) if self.hasFocus() else Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors.hover) if self.underMouse() else Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
        area = QRectF(self.rect()).adjusted(8, 4, -8, -6)
        font = QFont(self.font())
        font.setPixelSize(11)
        painter.setFont(font)
        metrics = QFontMetricsF(font)
        amounts = self.amounts()
        amounts_width = metrics.horizontalAdvance(amounts)
        line = QRectF(area.left(), area.top(), area.width(), metrics.height())
        painter.setPen(QColor(colors.text_soft if self.isEnabled() else colors.disabled))
        room = max(0.0, line.width() - amounts_width - 8)
        title = self.title()
        if metrics.horizontalAdvance(title) > room:
            title = metrics.elidedText(self.short_title(), Qt.TextElideMode.ElideRight, room)
        painter.drawText(line, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title)
        painter.setPen(QColor(colors.subtle))
        painter.drawText(line, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, amounts)
        # The chevron after the bar, not beside the words: it takes no room from them, so the
        # gauge is no wider for it, and neither is the toolbar.
        bar = QRectF(area.left(), area.bottom() - 6, area.width() - _CHEVRON_ROOM, 6)
        self._paint_track(painter, bar)
        ink = QColor(colors.subtle if self.isEnabled() else colors.disabled)
        self._paint_chevron(painter, QRectF(area.right() - 10, bar.center().y() - 5, 10, 10), ink)
        painter.end()

    def _paint_track(self, painter: QPainter, bar: QRectF) -> None:
        colors = current()
        look = self.look()
        radius = bar.height() / 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors.field_border))  # seen on the bar, unlike the fields
        painter.drawRoundedRect(bar, radius, radius)
        if look.tone is None or look.fraction <= 0:
            return
        color = QColor(
            {"success": fits_color(colors), "warning": colors.warning, "error": colors.danger}[
                look.tone
            ]
        )
        filled = QRectF(bar)
        filled.setWidth(max(bar.height(), bar.width() * look.fraction))
        if look.hatched:
            faded = QColor(color)
            faded.setAlpha(110)
            painter.setBrush(faded)
            painter.drawRoundedRect(filled, radius, radius)
            painter.setBrush(QBrush(color, Qt.BrushStyle.BDiagPattern))
        else:
            painter.setBrush(color)
        painter.drawRoundedRect(filled, radius, radius)


class _Group(QWidget):
    """Buttons side by side over their caption; folded, one button that lists their commands."""

    def __init__(self, caption: str, buttons: Sequence[ToolButton]) -> None:
        super().__init__()
        # As tall as the bar: the captions of the groups line up, with or without labels.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 2, 0, 3)
        column.setSpacing(0)
        row = QHBoxLayout()
        row.setSpacing(2)
        for button in buttons:
            row.addWidget(button)
        self._buttons = list(buttons)
        #: The commands of the group in one list, for a bar that has no room for their buttons.
        self.folded_button = QToolButton()
        self.folded_button.setProperty("variant", "tool")
        self.folded_button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.folded_button.setIconSize(QSize(20, 20))
        self.folded_button.setIcon(icons.themed_icon("more", current()))
        self.folded_button.setToolTip(caption.capitalize())
        self.folded_button.setAccessibleName(caption.capitalize())
        menu = QMenu(self.folded_button)
        menu.addActions([each for button in buttons if (each := button.defaultAction())])
        self.folded_button.setMenu(menu)
        self.folded_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.folded_button.hide()
        row.addWidget(self.folded_button)
        column.addStretch(1)  # the buttons in the middle of the room over the caption
        column.addLayout(row)
        column.addStretch(1)
        self.caption = label(caption)
        self.caption.setObjectName("toolbarCaption")
        self.caption.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.caption)

    def set_folded(self, folded: bool) -> None:
        for button in self._buttons:
            button.setVisible(not folded)
        self.folded_button.setVisible(folded)

    def restyle(self) -> None:
        """The colors changed: the icon of the folded group is drawn again."""
        self.folded_button.setIcon(icons.themed_icon("more", current()))


class Toolbar(QWidget):
    """The commands under the title bar: see the module."""

    #: A button that had the keyboard is about to be disabled: the window takes it back.
    focusReleased = Signal()

    def __init__(
        self,
        *,
        add: Sequence[Tool],
        media: Sequence[Tool],
        organise: Sequence[Tool],
        compile_action: QAction,
        burn_actions: Sequence[QAction],
        metrics: Metrics,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("toolbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 0, 12, 0)
        row.setSpacing(6)
        # Never a minimum width of the widget from its layout: the bar gives up its labels
        # instead (see _fit), and a layout activated before the bar has a parent would give it
        # the width of every label, which the window could not then go under.
        row.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        #: The buttons of the commands, by the label they show.
        self.buttons: dict[str, ToolButton] = {}
        groups = (
            (tr("AJOUTER"), add),
            (tr("MÉDIAS & MENUS"), media),
            (tr("ORGANISER"), organise),
        )
        self._groups: list[tuple[_Group, list[ToolButton]]] = []
        for index, (caption, tools) in enumerate(groups):
            buttons = [ToolButton(tool) for tool in tools]
            for tool, button in zip(tools, buttons, strict=True):
                button.focusReleased.connect(self.focusReleased)
                self.buttons[tool.label] = button
            group = _Group(caption, buttons)
            if index:
                row.addWidget(separator(Qt.Orientation.Vertical))
            row.addWidget(group)
            self._groups.append((group, buttons))
        row.addStretch(1)
        self.gauge = DiscGauge()
        row.addWidget(self.gauge)
        self.compile_button = ActionPushButton(compile_action, tr("Compiler"), "bolt", primary=True)
        self.compile_button.setProperty("variant", "primary")
        self.compile_button.setObjectName("compileButton")
        self.burn_button = QPushButton(tr("Graver"))
        self.burn_button.setObjectName("burnButton")
        self.burn_button.setIcon(icons.themed_icon("disc_burn", current()))
        self.burn_button.setIconSize(QSize(16, 16))
        self.burn_button.setAutoDefault(False)
        self.burn_button.setCursor(Qt.CursorShape.PointingHandCursor)
        burn_menu = QMenu(self.burn_button)
        burn_menu.addActions(list(burn_actions))
        self.burn_button.setMenu(burn_menu)
        self.burn_button.setToolTip(tr("Graver une image ISO ou un dossier de disque"))
        # Named for screen readers where the narrow bar leaves them their icon alone.
        self.compile_button.setAccessibleName(tr("Compiler"))
        self.burn_button.setAccessibleName(tr("Graver"))
        for push in (self.compile_button, self.burn_button):
            push.setMinimumHeight(36)
            row.addWidget(push)
        self._level = 0
        self._rest = 0
        self.gauge.hint_changed.connect(self._ask_for_the_least)
        self.set_metrics(metrics)

    def restyle(self) -> None:
        """The colors changed: the icon of the Burn button is drawn again (those of the other
        buttons follow their actions, or their own ``restyle``).
        """
        self.burn_button.setIcon(icons.themed_icon("disc_burn", current()))
        self.gauge.update()

    def set_metrics(self, metrics: Metrics) -> None:
        self.gauge.set_compact(metrics.compact)
        # As tall as the metrics say, or as every label and caption need if that is more (a font
        # taller than the usual one would cut the tails of the letters): the height does not
        # follow the level, the editor under the bar would jump as the window narrows.
        self._apply(0)
        layout = self.layout()
        assert layout is not None
        self.setFixedHeight(max(metrics.toolbar_height, layout.minimumSize().height()))
        # What the narrowest level holds beside the gauge (icons, whose width no font changes).
        self._apply(5)
        self._rest = layout.minimumSize().width() - self.gauge.minimumSizeHint().width()
        self._apply(0)
        self._ask_for_the_least()
        self._fit()

    def _ask_for_the_least(self) -> None:
        """The window is never narrower than the bar at its narrowest level: the bar gives up its
        labels down to there (see :meth:`_fit`), and below it would squeeze what it holds. Left to
        the panels of the window, that width held with the fonts of Windows and fell short, by a
        few pixels, with a wider one (DejaVu Sans) that widens the gauge: the window asks for it
        by the minimum width of the bar, which its size policy (ignored) otherwise keeps from it.
        """
        self.setMinimumWidth(self._rest + self.gauge.minimumSizeHint().width())

    def level(self) -> int:
        """How much the toolbar gives up to fit: 0 every label, 3 icons alone, 4 and 5 less
        still (see :meth:`_apply`).
        """
        return self._level

    def minimumSizeHint(self) -> QSize:
        return QSize(200, self.height())

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        if not self.width():
            return
        for level in range(6):
            self._apply(level)
            layout = self.layout()
            assert layout is not None
            if layout.minimumSize().width() <= self.width():
                return

    def _apply(self, level: int) -> None:
        """0: every label; 1: the arrangement as icons; 2: every command as an icon, no captions;
        3: "Burn" as an icon too; 4: the arrangement in one list; 5: "Compile" as an icon too.
        Nothing is ever squeezed, down to the narrowest window.
        """
        self._level = level
        for index, (group, buttons) in enumerate(self._groups):
            labelled = level < 1 or (level < 2 and index < 2)
            for button in buttons:
                button.set_labelled(labelled)
            group.caption.setVisible(level < 2)
            group.set_folded(level >= 4 and index == 2)  # the arrangement, the last group
        self.burn_button.setText("" if level >= 3 else tr("Graver"))
        self.compile_button.setText("" if level >= 5 else tr("Compiler"))
        # Measured at once: the layouts inside the groups keep the sizes of the former level
        # until they are told, and the bar would give up labels that fit.
        for group, _buttons in self._groups:
            _invalidate(group.layout())
            group.updateGeometry()
        layout = self.layout()
        assert layout is not None
        layout.invalidate()
        layout.activate()
