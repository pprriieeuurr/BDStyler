"""The box that asks before a template is applied to the open project: which video takes which
place, what is kept, and what the change does (:mod:`bdstyler.core.restyle`). It only asks; the
window applies (:mod:`bdstyler.gui.template_files`).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QSignalBlocker, QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialogButtonBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.restyle import Restyle, RestyleChoices
from bdstyler.core.slots import is_slot
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import Title

from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box, section_title, size_to_content
from .design.widgets import label
from .qt_utils import literal_tooltip
from .screen_fit import FitScrollArea, bounded_height

__all__ = ["ApplyTemplateDialog"]

#: The menus and videos that a sentence names before it ends with "…".
_NAMED = 5
#: The rows of the list of the videos that the box shows before it scrolls.
_ROWS = 6


class _VideoList(QListWidget):
    """The videos, each row saying the video and the place that it takes (or that it has none).
    Where a row is too narrow, the two names are cut each in its middle, so that both stay read.
    """

    def __init__(self) -> None:
        super().__init__()
        self._rows: list[tuple[str, str, str | None]] = []  # form, video, place

    def show_rows(self, rows: list[tuple[str, str, str | None]]) -> None:
        """``rows``: for each item, its sentence (``{video}``, ``{place}``) and the names."""
        self._rows = rows
        self._write()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._write()

    def _write(self) -> None:
        metrics = self.fontMetrics()
        # the padding of an item and the frame of its focus, which the delegate keeps free
        spare = 2 * (self.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin) + 1) + 16
        for row, (form, video, place) in enumerate(self._rows[: self.count()]):
            item = self.item(row)
            full = form.format(video=video, place=place or "")
            room = self.viewport().width() - spare
            room -= metrics.horizontalAdvance(form.format(video="", place=""))
            names = [video, place or ""]
            widths = [metrics.horizontalAdvance(name) for name in names]
            if sum(widths) > room > 0:
                half = room // 2
                limits = [
                    max(half, room - widths[1 - side]) if names[1 - side] else room
                    for side in (0, 1)
                ]
                names = [
                    metrics.elidedText(name, Qt.TextElideMode.ElideMiddle, limit)
                    for name, limit in zip(names, limits, strict=True)
                ]
            item.setText(form.format(video=names[0], place=names[1]))
            item.setData(Qt.ItemDataRole.AccessibleTextRole, full)
            item.setToolTip(literal_tooltip(full))


class ApplyTemplateDialog(ShellDialog):
    """Asks before the template ``name`` is applied: ``preview`` says what it does with some
    choices, ``videos`` are those of the project, in its order. :meth:`choices` gives what was
    chosen.
    """

    def __init__(
        self,
        name: str,
        preview: Callable[[RestyleChoices], Restyle],
        videos: Sequence[Title],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Appliquer « {name} » au projet").format(name=name))
        self.setMinimumWidth(560)
        self._preview = preview
        self._names = {video.id: video.name for video in videos}

        intro = label(
            tr(
                "Les menus du projet deviennent ceux du modèle. Les vidéos gardent leurs pistes, "
                "leurs chapitres et leurs réglages, et les menus pop-up retouchés restent. "
                "Ctrl+Z rend ensuite le projet d'avant."
            ),
            "muted",
        )
        intro.setWordWrap(True)

        #: The videos in the order in which they take the places; their ids in their data.
        self.videos = _VideoList()
        self.videos.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        # a row as wide as the list (_VideoList cuts the names; this is for what is left over)
        self.videos.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.videos.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.videos.setAccessibleName(tr("Vidéos, dans l'ordre des emplacements"))
        for video in videos:
            item = QListWidgetItem(video.name)
            item.setData(Qt.ItemDataRole.UserRole, video.id)
            self.videos.addItem(item)
        if videos:
            self.videos.setCurrentRow(0)
        row = self.videos.sizeHintForRow(0) if videos else self.fontMetrics().lineSpacing()
        for index in range(self.videos.count()):
            self.videos.item(index).setSizeHint(QSize(0, row))
        frame = 2 * self.videos.frameWidth()
        self.videos.setFixedHeight(min(max(len(videos), 2), _ROWS) * max(row, 1) + frame + 4)

        self.up_button = QPushButton(tr("Monter"))
        self.down_button = QPushButton(tr("Descendre"))
        for button, step in ((self.up_button, -1), (self.down_button, 1)):
            button.setProperty("variant", "secondary")
            button.clicked.connect(lambda _checked=False, move=step: self._move(move))
        self.videos.currentRowChanged.connect(self._update_moves)
        moves = QVBoxLayout()
        moves.addWidget(self.up_button)
        moves.addWidget(self.down_button)
        moves.addStretch(1)
        order = QHBoxLayout()
        order.addWidget(self.videos, 1)
        order.addLayout(moves)

        #: What the template does, sentence by sentence.
        self.summary = label()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.empty_box = QCheckBox(tr("&Retirer les emplacements sans vidéo"))
        self.heading_box = QCheckBox()
        self.music_box = QCheckBox(tr("Garder la &musique du menu principal"))
        for box in (self.empty_box, self.heading_box, self.music_box):
            box.setChecked(True)
            box.toggled.connect(lambda _checked: self._refresh())

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.apply_button = buttons.addButton(
            tr("&Appliquer"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.apply_button.setProperty("variant", "primary")
        cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setProperty("variant", "secondary")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        contents = QWidget()
        column = QVBoxLayout(contents)
        column.setContentsMargins(0, 0, 6, 0)
        column.setSpacing(10)
        column.addWidget(intro)
        #: The list of the videos with its title: nothing to order with one video at most.
        self.order_box = QWidget()
        ordering = QVBoxLayout(self.order_box)
        ordering.setContentsMargins(0, 4, 0, 0)
        ordering.setSpacing(8)
        ordering.addWidget(section_title(tr("Vidéos, dans l'ordre des emplacements")))
        ordering.addLayout(order)
        self.order_box.setVisible(bool(videos))
        column.addWidget(self.order_box)
        column.addWidget(self.summary)
        for box in (self.empty_box, self.heading_box, self.music_box):
            column.addWidget(box)
        column.addStretch(1)

        body = self.body_layout
        body.setContentsMargins(24, 18, 24, 18)
        body.addWidget(FitScrollArea(contents))
        add_footer_box(self, buttons)
        self.apply_button.setDefault(True)  # Enter anywhere but on another button
        self._refresh()
        self._update_moves()
        size_to_content(self)

    def setVisible(self, visible: bool) -> None:
        opening = visible and not self.isVisible()
        super().setVisible(visible)
        if opening:  # the lines of the wrapped texts are known only now
            self.make_room()
            self.resize(self.width(), bounded_height(self, self.height()))

    def choices(self) -> RestyleChoices:
        return RestyleChoices(
            videos=tuple(
                self.videos.item(row).data(Qt.ItemDataRole.UserRole)
                for row in range(self.videos.count())
            ),
            remove_empty=self.empty_box.isChecked(),
            keep_heading=self.heading_box.isChecked(),
            keep_music=self.music_box.isChecked(),
        )

    def _move(self, step: int) -> None:
        row = self.videos.currentRow()
        target = row + step
        if row < 0 or not 0 <= target < self.videos.count():
            return
        with QSignalBlocker(self.videos):  # no state of the buttons while the row is out
            item = self.videos.takeItem(row)
            self.videos.insertItem(target, item)
            self.videos.setCurrentRow(target)
        self._update_moves()
        self._refresh()

    def _update_moves(self, *_args: object) -> None:
        row = self.videos.currentRow()
        moves = (
            (self.up_button, row > 0),
            (self.down_button, 0 <= row < self.videos.count() - 1),
        )
        for button, possible in moves:
            if not possible and self.focusWidget() is button:
                self.videos.setFocus()  # not the next check box, which Space would untick
            button.setEnabled(possible)

    def _refresh(self) -> None:
        """What the choices made give: the place of each video, what the sentences say, and which
        boxes have something to keep or remove.
        """
        result = self._preview(self.choices())
        places = {place.video_id: place.name for place in result.places if place.video_id}
        rows: list[tuple[str, str, str | None]] = []
        for row in range(self.videos.count()):
            video = self.videos.item(row).data(Qt.ItemDataRole.UserRole)
            if video in places:
                rows.append((tr("{video} → {place}"), self._names[video], places[video]))
            else:
                rows.append((tr("{video} → sans bouton"), self._names[video], None))
        self.videos.show_rows(rows)
        empty = any(place.video_id is None for place in result.places) or bool(result.own_empty)
        self.empty_box.setVisible(bool(self._names) and empty)
        self.heading_box.setVisible(bool(result.heading))
        if result.heading:
            shown = " ".join(result.heading.split())
            shown = shown if len(shown) <= 60 else shown[:59].rstrip() + "…"
            self.heading_box.setText(
                tr("Garder le &titre « {title} » sur le menu principal").format(
                    title=shown.replace("&", "&&")
                )
            )
        self.music_box.setVisible(result.music)
        self.summary.setText("\n".join(self._sentences(result)))

    def _sentences(self, result: Restyle) -> list[str]:
        sentences = []
        if result.menus_replaced:
            sentences.append(
                trn(
                    "Menu remplacé, avec ses images et ses textes : {menus}.",
                    "Menus remplacés, avec leurs images et leurs textes : {menus}.",
                    len(result.menus_replaced),
                ).format(menus=_listed(result.menus_replaced))
            )
        if result.lost_music:
            sentences.append(
                trn(
                    "Musique retirée avec son menu : {menus}.",
                    "Musiques retirées avec leurs menus : {menus}.",
                    len(result.lost_music),
                ).format(menus=_listed(result.lost_music))
            )
        if result.lost_videos:
            sentences.append(
                trn(
                    "Vidéo de fond retirée avec son menu : {menus}.",
                    "Vidéos de fond retirées avec leurs menus : {menus}.",
                    len(result.lost_videos),
                ).format(menus=_listed(result.lost_videos))
            )
        if result.lost_ends:
            sentences.append(
                trn(
                    "Action de fin de durée retirée avec son menu : {menus}.",
                    "Actions de fin de durée retirées avec leurs menus : {menus}.",
                    len(result.lost_ends),
                ).format(menus=_listed(result.lost_ends))
            )
        if result.unplaced:
            count = len(result.unplaced)
            sentences.append(
                trn(
                    "{count} vidéo n'a pas de place dans ce modèle : elle reste sur le disque, "
                    "sans bouton à elle dans les menus.",
                    "{count} vidéos n'ont pas de place dans ce modèle : elles restent sur le "
                    "disque, sans bouton à elles dans les menus.",
                    count,
                ).format(count=count)
            )
        sentences += self._empty_sentences(result)
        if result.remade:
            sentences.append(
                trn(
                    "Menu de chapitres refait dans le style du modèle : {videos}.",
                    "Menus de chapitres refaits dans le style du modèle : {videos}.",
                    len(result.remade),
                ).format(videos=_listed([self._names[video] for video in result.remade]))
            )
        if result.lost:
            sentences.append(
                trn(
                    "Ce modèle n'a pas de place pour le menu de chapitres de {videos} : il est "
                    "retiré (« Générer le menu de chapitres » le refait).",
                    "Ce modèle n'a pas de place pour les menus de chapitres de {videos} : ils "
                    "sont retirés (« Générer le menu de chapitres » les refait).",
                    len(result.lost),
                ).format(videos=_listed([self._names[video] for video in result.lost]))
            )
        if result.short:
            sentences.append(
                trn(
                    "Menu de chapitres retiré, la vidéo n'ayant pas deux chapitres : {videos}.",
                    "Menus de chapitres retirés, les vidéos n'ayant pas deux chapitres : {videos}.",
                    len(result.short),
                ).format(videos=_listed([self._names[video] for video in result.short]))
            )
        for video, shown, total in result.partial[:_NAMED]:
            sentences.append(
                trn(
                    "« {video} » : les menus du modèle montrent {shown} chapitre sur {total}.",
                    "« {video} » : les menus du modèle montrent {shown} chapitres sur {total}.",
                    shown,
                ).format(video=self._names[video], shown=shown, total=total)
            )
        for video, count in result.spread:
            sentences.append(
                trn(
                    "{count} chapitre réparti est ajouté à « {video} », qui n'en avait pas.",
                    "{count} chapitres répartis sont ajoutés à « {video} », qui n'en avait pas.",
                    count,
                ).format(count=count, video=self._names[video])
            )
        if result.popups_added:
            sentences.append(
                trn(
                    "Un menu pop-up (expérimental) est ajouté à : {videos}.",
                    "Des menus pop-up (expérimentaux) sont ajoutés à : {videos}.",
                    len(result.popups_added),
                ).format(videos=_listed([self._names[video] for video in result.popups_added]))
            )
        start = result.project.first_play.played_titles()
        if start and (title := result.project.get_title(start[0])) is not None:
            sentences.append(
                tr("Au démarrage, le disque lit « {video} ».").format(video=title.name)
            )
        if result.heading_cut:
            sentences.append(
                tr(
                    "Le titre du menu principal ne tient pas dans ce modèle, même en plus petits "
                    "caractères : il sera coupé."
                )
            )
        return sentences

    def _empty_sentences(self, result: Restyle) -> list[str]:
        """What becomes of the places and of the titles of the project that have no video."""
        sentences = []
        left = sum(is_slot(title) for title in result.project.titles)
        if self._names and self.empty_box.isChecked() and not left:
            if places := sum(place.video_id is None for place in result.places):
                sentences.append(
                    trn(
                        "{count} emplacement sans vidéo est retiré, avec ses boutons.",
                        "{count} emplacements sans vidéo sont retirés, avec leurs boutons.",
                        places,
                    ).format(count=places)
                )
            if result.own_empty:
                sentences.append(
                    trn(
                        "Titre sans vidéo du projet retiré : {titles}.",
                        "Titres sans vidéo du projet retirés : {titles}.",
                        len(result.own_empty),
                    ).format(titles=_listed(result.own_empty))
                )
        elif left:
            sentences.append(
                trn(
                    "{count} emplacement reste à remplir.",
                    "{count} emplacements restent à remplir.",
                    left,
                ).format(count=left)
            )
            if count := result.without_button:
                sentences.append(
                    tr("Dans ce modèle, cet emplacement n'a pas de bouton.")
                    if left == 1  # "1 of these slots" would say there are others
                    else trn(
                        "Dans ce modèle, {count} de ces emplacements n'a pas de bouton.",
                        "Dans ce modèle, {count} de ces emplacements n'ont pas de bouton.",
                        count,
                    ).format(count=count)
                )
        return sentences


def _listed(names: Sequence[str]) -> str:
    """The names in quotes, the first few of a long list."""
    quoted = [tr("« {name} »").format(name=name) for name in names[:_NAMED]]
    if len(names) > _NAMED:
        quoted.append("…")
    return join_list(quoted)
