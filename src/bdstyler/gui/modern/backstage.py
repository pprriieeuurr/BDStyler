"""The File view of the modern interface, as in office suites: a rail of entries on the left and,
on the right, the page of the entry chosen — Home (templates and recent projects), New, Open,
Information about the project, Help.

The view only chooses and asks; the window does the work. Esc, or the arrow at the top of the
rail, goes back to the project.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from pathlib import Path

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QKeyEvent,
    QKeySequence,
    QPainter,
    QResizeEvent,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.disc_choices import AC3_BIT_RATE, NORMALIZE_LOUDNESS, frame_rate_name
from bdstyler.core.slots import empty_slots
from bdstyler.core.user_templates import TemplateStore
from bdstyler.i18n import tr, trn

from ..descriptions import describe_action
from ..document import ProjectDocument
from ..qt_utils import literal_tooltip
from ..template_dialog import (
    PREVIEW_SIZE,
    Offered,
    TemplateDetails,
    key_after_refill,
    offered_templates,
    preview_icon,
    template_tooltip,
)
from .header import saved_state
from .icons import icon, themed_icon
from .ribbon import plain_text
from .theme import Theme

__all__ = ["HELP", "HOME", "INFO", "NEW", "OPEN", "Backstage"]

HOME = "home"
NEW = "new"
OPEN = "open"
INFO = "info"
HELP = "help"
#: Templates offered on the Home page; the New page has them all.
_HOME_TEMPLATES = 4
_VALUE = Qt.ItemDataRole.UserRole


def _value(item: QListWidgetItem | None) -> str:
    """The value an item carries ("" without an item)."""
    data = item.data(_VALUE) if item is not None else None
    return data if isinstance(data, str) else ""


class _ChoiceList(QListWidget):
    """A list whose items are chosen by a click (``single_click``) or a double click, and by
    Enter. ``chosen`` carries the value of the item. The list is as high as its items: the page
    scrolls, not the list (but see :class:`_Gallery`).
    """

    chosen = Signal(str)

    def __init__(self, *, single_click: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setUniformItemSizes(True)
        signal = self.itemClicked if single_click else self.itemDoubleClicked
        signal.connect(self._choose)

    def values(self) -> list[str]:
        return [_value(self.item(row)) for row in range(self.count())]

    def current_value(self) -> str:
        return _value(self.currentItem())

    def keyPressEvent(self, event: QKeyEvent) -> None:
        value = self.current_value()
        if value and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.chosen.emit(value)
        else:
            super().keyPressEvent(event)

    def _choose(self, item: QListWidgetItem) -> None:
        value = _value(item)
        if value:
            self.chosen.emit(value)


class _Gallery(_ChoiceList):
    """Templates in a grid: previews of their main menu, their name below. A gallery that
    ``scrolls`` takes the room that its page leaves, so that what is below it stays in view.
    """

    def __init__(
        self, *, single_click: bool, scrolls: bool = False, parent: QWidget | None = None
    ) -> None:
        super().__init__(single_click=single_click, parent=parent)
        self.setObjectName("templateGallery")
        self._scrolls = scrolls
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setWordWrap(True)
        self.setIconSize(PREVIEW_SIZE)
        self.setGridSize(QSize(PREVIEW_SIZE.width() + 20, PREVIEW_SIZE.height() + 44))
        if scrolls:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            self.setMinimumHeight(self.gridSize().height() + 8)  # a row at least

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fit()

    def fit(self) -> None:
        """As high as the rows that its width needs, unless it scrolls."""
        if self._scrolls:
            return
        grid = self.gridSize()
        columns = max(1, self.viewport().width() // grid.width())
        rows = max(1, -(-self.count() // columns))
        self.setFixedHeight(rows * grid.height() + 2 * self.frameWidth() + 4)


class _RecentDelegate(QStyledItemDelegate):
    """A recent project: its name, and below it the folder that holds it."""

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme = theme

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return QSize(240, 2 * option.fontMetrics.lineSpacing() + 16)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        theme = self.theme
        rect = option.rect.adjusted(0, 1, -1, -1)
        metrics = option.fontMetrics
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if option.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_HasFocus):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.hover))
            painter.drawRoundedRect(rect, 5, 5)
        themed_icon("disc", theme).paint(
            painter, QRect(rect.left() + 8, rect.center().y() - 13, 28, 28)
        )
        left = rect.left() + 48
        width = max(0, rect.right() - left - 8)
        top = rect.top() + 7
        name = QFont(option.font)
        name.setWeight(QFont.Weight.DemiBold)
        painter.setFont(name)
        painter.setPen(QColor(theme.text))
        painter.drawText(
            QRect(left, top, width, metrics.height()),
            Qt.AlignmentFlag.AlignLeft,
            metrics.elidedText(
                str(index.data(Qt.ItemDataRole.DisplayRole)), Qt.TextElideMode.ElideRight, width
            ),
        )
        painter.setFont(option.font)
        painter.setPen(QColor(theme.muted))
        painter.drawText(
            QRect(left, top + metrics.lineSpacing(), width, metrics.height()),
            Qt.AlignmentFlag.AlignLeft,
            metrics.elidedText(
                str(Path(str(index.data(_VALUE))).parent), Qt.TextElideMode.ElideMiddle, width
            ),
        )
        painter.restore()


class _RecentList(_ChoiceList):
    """The recent projects, the latest first."""

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(single_click=True, parent=parent)
        self.setObjectName("recentList")
        self.delegate = _RecentDelegate(theme, self)
        self.setItemDelegate(self.delegate)
        self.setMaximumWidth(760)

    def set_paths(self, paths: Sequence[Path]) -> None:
        self.clear()
        for path in paths:
            item = QListWidgetItem(path.name)
            item.setData(_VALUE, str(path))
            item.setToolTip(literal_tooltip(str(path)))
            self.addItem(item)
        height = self.sizeHintForRow(0) * self.count() if self.count() else 0
        self.setFixedHeight(height + 2 * self.frameWidth() + 2)
        self.setVisible(bool(paths))


def _section(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("backstageSection")
    return label


def _muted(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("backstageMuted")
    label.setWordWrap(True)
    return label


def _row(*buttons: QPushButton) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(8)
    for button in buttons:
        layout.addWidget(button)
    layout.addStretch(1)
    return layout


class Backstage(QWidget):
    """The File view. ``commands``: the actions of the rail that work on the project (save,
    compile…); ``preferences`` and ``quit_action``: those at the bottom of the rail;
    ``help_actions``: those of the Help page, below the ``about`` text. With a ``store``, the
    templates of the user are offered too, and can be managed: the signals below ask the window
    to do it, which it has done when they return.
    """

    backRequested = Signal()
    templateChosen = Signal(str, str)  # key of the template, of its variant ("": the usual one)
    importRequested = Signal()  # a template of the user from a file
    exportRequested = Signal(str)  # key of a template of the user
    renameRequested = Signal(str)
    deleteRequested = Signal(str)
    recentChosen = Signal(str)  # path of a recent project
    browseRequested = Signal()  # another project is to be opened
    folderRequested = Signal(str)  # the folder of the project is to be shown

    def __init__(
        self,
        theme: Theme,
        *,
        commands: Sequence[QAction],
        compile_action: QAction,
        save_action: QAction,
        preferences: QAction,
        quit_action: QAction,
        help_actions: Sequence[QAction],
        clear_recent: QAction,
        about: str,
        store: TemplateStore | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("backstage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._theme = theme
        self._folder: Path | None = None
        self._store = store
        # The previews of the templates are drawn when first needed, then again once the files
        # of the templates of the user have changed: what they were when the galleries were drawn.
        self._filled: tuple[tuple[str, int, int], ...] | None = None
        self._templates: dict[str, Offered] = {}
        #: Buttons that run an action of the window, with that action.
        self.command_buttons: list[tuple[QPushButton, QAction]] = []

        self.stack = QStackedWidget()
        self._pages: dict[str, QScrollArea] = {}
        self._build_home()
        self._build_new()
        self._build_open(clear_recent)
        self._build_info(compile_action, save_action)
        self._build_help(about, help_actions)
        rail = self._build_rail(commands, preferences, quit_action)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(rail)
        layout.addWidget(self.stack, 1)

        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        escape.activated.connect(self.backRequested)
        self.stack.setCurrentWidget(self._pages[HOME])
        self.page_buttons[HOME].setChecked(True)

    # ------------------------------------------------------------------ the rail
    def _build_rail(
        self, commands: Sequence[QAction], preferences: QAction, quit_action: QAction
    ) -> QWidget:
        rail = QWidget()
        rail.setObjectName("backstageRail")
        rail.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        rail.setMinimumWidth(200)
        layout = QVBoxLayout(rail)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(0)

        self.back_button = QPushButton()
        self.back_button.setIconSize(QSize(28, 28))
        self.back_button.setToolTip(tr("Revenir au projet (Échap)"))
        self.back_button.setAccessibleName(tr("Revenir au projet"))
        self.back_button.clicked.connect(self.backRequested)
        layout.addWidget(self.back_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(6)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.page_buttons: dict[str, QPushButton] = {}
        self._page_icons = {HOME: "home", NEW: "new", OPEN: "open"}

        def page_button(key: str, text: str) -> QPushButton:
            button = QPushButton(text)
            button.setCheckable(True)
            button.clicked.connect(partial(self.show_page, key))
            self._group.addButton(button)
            self.page_buttons[key] = button
            return button

        def command_button(action: QAction) -> QPushButton:
            button = QPushButton(plain_text(action.text()).rstrip("…").replace("&", "&&"))
            button.setToolTip(action.statusTip())
            button.clicked.connect(partial(self._run, action))
            self.command_buttons.append((button, action))
            return button

        def separator() -> None:
            line = QFrame()
            line.setFixedHeight(1)
            layout.addSpacing(6)
            layout.addWidget(line)
            layout.addSpacing(6)

        for key, text in ((HOME, tr("Accueil")), (NEW, tr("Nouveau")), (OPEN, tr("Ouvrir"))):
            layout.addWidget(page_button(key, text))
        separator()
        layout.addWidget(page_button(INFO, tr("Informations")))
        for action in commands:
            layout.addWidget(command_button(action))
        layout.addStretch(1)
        separator()
        layout.addWidget(command_button(preferences))
        layout.addWidget(page_button(HELP, tr("Aide")))
        layout.addWidget(command_button(quit_action))
        self._paint_rail()
        return rail

    def _paint_rail(self) -> None:
        color = self._theme.header_text
        self.back_button.setIcon(icon("back_arrow", color, color, color))
        for key, name in self._page_icons.items():
            self.page_buttons[key].setIcon(icon(name, color, color, color))
            self.page_buttons[key].setIconSize(QSize(18, 18))

    def _run(self, action: QAction) -> None:
        """Goes back to the project, then runs the command, which may open a dialog over it."""
        self.backRequested.emit()
        action.trigger()

    # ------------------------------------------------------------------ the pages
    def _page(self, key: str, title: str) -> QVBoxLayout:
        contents = QWidget()
        contents.setObjectName("backstagePage")
        contents.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(contents)
        layout.setContentsMargins(40, 24, 40, 32)
        layout.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("backstageTitle")
        layout.addWidget(heading)
        layout.addSpacing(8)
        scroll = QScrollArea()
        scroll.setObjectName("backstageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(contents)
        self.stack.addWidget(scroll)
        self._pages[key] = scroll
        return layout

    def _build_home(self) -> None:
        layout = self._page(HOME, tr("Accueil"))
        layout.addWidget(_section(tr("Nouveau")))
        self.home_gallery = _Gallery(single_click=True)
        self.home_gallery.chosen.connect(self._create_usual)
        layout.addWidget(self.home_gallery)
        self.more_button = QPushButton(tr("Tous les modèles"))
        self.more_button.clicked.connect(partial(self.show_page, NEW))
        layout.addLayout(_row(self.more_button))
        layout.addSpacing(16)
        layout.addWidget(_section(tr("Projets récents")))
        self.home_recent = _RecentList(self._theme)
        self.home_recent.chosen.connect(self.recentChosen)
        layout.addWidget(self.home_recent)
        self.home_no_recent = _muted(tr("Aucun projet récent."))
        layout.addWidget(self.home_no_recent)
        browse = QPushButton(tr("Ouvrir un projet…"))
        browse.clicked.connect(self.browseRequested)
        layout.addLayout(_row(browse))
        layout.addStretch(1)

    def _build_new(self) -> None:
        layout = self._page(NEW, tr("Nouveau"))
        intro = QHBoxLayout()
        intro.addWidget(
            _muted(
                tr(
                    "Partez d'un modèle : menus, boutons et navigation sont prêts, il ne reste "
                    "qu'à ajouter vos vidéos. Tout reste modifiable."
                )
            ),
            1,
        )
        self.import_button = QPushButton(tr("Importer un modèle…"))
        self.import_button.setToolTip(tr("Ajouter à vos modèles celui d'un fichier reçu"))
        self.import_button.clicked.connect(self._import)
        intro.addWidget(self.import_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(intro)
        self.import_button.setVisible(self._store is not None and self._store.available)
        # the templates scroll: the chosen one, its colors and the button stay below them
        self.gallery = _Gallery(single_click=False, scrolls=True)
        self.gallery.chosen.connect(self._create)
        self.gallery.currentItemChanged.connect(self._show_details)
        layout.addWidget(self.gallery, 1)
        line = QFrame()
        line.setObjectName("backstageLine")
        line.setFixedHeight(1)
        layout.addWidget(line)
        self.details_panel = TemplateDetails()
        self.details_panel.variantChosen.connect(self._create)
        self.details_panel.exportRequested.connect(self.exportRequested)
        self.details_panel.renameRequested.connect(self._rename)
        self.details_panel.deleteRequested.connect(self._delete)
        self.details_title = self.details_panel.title
        self.details_title.setObjectName("backstageSection")
        self.details_panel.variants_label.setObjectName("backstageSection")
        self.details_panel.own_label.setObjectName("backstageSection")
        self.details = self.details_panel.text
        self.details.setObjectName("backstageMuted")
        self.variants = self.details_panel.variants
        self.create_button = QPushButton(tr("Créer le projet"))
        self.create_button.setProperty("primary", True)
        self.create_button.setEnabled(False)
        self.create_button.clicked.connect(self._create)
        self.details_panel.column.addLayout(_row(self.create_button))
        layout.addWidget(self.details_panel)

    def _build_open(self, clear_recent: QAction) -> None:
        layout = self._page(OPEN, tr("Ouvrir"))
        self.browse_button = QPushButton(tr("Ouvrir un projet…"))
        self.browse_button.setProperty("primary", True)
        self.browse_button.clicked.connect(self.browseRequested)
        layout.addLayout(_row(self.browse_button))
        layout.addSpacing(16)
        layout.addWidget(_section(tr("Projets récents")))
        self.recent_list = _RecentList(self._theme)
        self.recent_list.chosen.connect(self.recentChosen)
        layout.addWidget(self.recent_list)
        self.no_recent = _muted(tr("Aucun projet récent."))
        layout.addWidget(self.no_recent)
        self.clear_button = QPushButton(plain_text(clear_recent.text()))
        self.clear_button.clicked.connect(clear_recent.trigger)
        layout.addLayout(_row(self.clear_button))
        layout.addStretch(1)

    def _build_info(self, compile_action: QAction, save_action: QAction) -> None:
        layout = self._page(INFO, tr("Informations"))
        self.info_name = _section("")
        self.info_name.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.info_name)
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(6)
        self.info_values: dict[str, QLabel] = {}
        for key, text in (
            ("location", tr("Emplacement")),
            ("state", tr("État")),
            ("disc", tr("Type de disque")),
            ("rate", tr("Cadence du disque")),
            ("sound", AC3_BIT_RATE.heading),
            ("loudness", NORMALIZE_LOUDNESS.heading),
            ("volume", tr("Nom du volume")),
            ("start", tr("Au démarrage du disque")),
            ("menus", tr("Menus")),
            ("titles", tr("Titres")),
        ):
            value = QLabel()
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(_muted(text), value)
            self.info_values[key] = value
        layout.addLayout(form)
        layout.addSpacing(12)
        compile_button = QPushButton(plain_text(compile_action.text()))
        compile_button.setProperty("primary", True)
        compile_button.clicked.connect(partial(self._run, compile_action))
        self.command_buttons.append((compile_button, compile_action))
        save_button = QPushButton(plain_text(save_action.text()))
        save_button.clicked.connect(partial(self._run, save_action))
        self.command_buttons.append((save_button, save_action))
        self.folder_button = QPushButton(tr("Ouvrir le dossier du projet"))
        self.folder_button.clicked.connect(self._open_folder)
        layout.addLayout(_row(compile_button, save_button, self.folder_button))
        layout.addStretch(1)

    def _build_help(self, about: str, help_actions: Sequence[QAction]) -> None:
        layout = self._page(HELP, tr("Aide"))
        text = QLabel(about)
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setWordWrap(True)
        text.setMaximumWidth(640)
        layout.addWidget(text)
        layout.addSpacing(12)
        for action in help_actions:
            button = QPushButton(plain_text(action.text()))
            button.setToolTip(action.statusTip())
            button.clicked.connect(action.trigger)  # a page or a folder: the view stays
            layout.addLayout(_row(button))
        layout.addStretch(1)

    # ------------------------------------------------------------------ contents
    def _fill_galleries(self) -> None:
        """Draws the templates, the first time one of their pages is shown, and again once those
        of the user have changed.
        """
        signature = self._store.signature() if self._store is not None else ()
        if signature == self._filled:
            return
        self._filled = signature
        before, current = self.gallery.values(), self.gallery.current_value()
        self.gallery.clear()
        self.home_gallery.clear()
        self._templates.clear()
        ratio = self.devicePixelRatioF()
        for number, (template, project) in enumerate(offered_templates(self._store)):
            self._templates[template.key] = template
            image = preview_icon(template, project, ratio)
            galleries = [self.gallery]
            if number < _HOME_TEMPLATES:
                galleries.append(self.home_gallery)
            for gallery in galleries:
                item = QListWidgetItem(image, template.name)
                item.setData(_VALUE, template.key)
                item.setToolTip(template_tooltip(template))
                gallery.addItem(item)
        self.home_gallery.fit()
        keys = self.gallery.values()
        self.gallery.setCurrentRow(keys.index(key_after_refill(before, current, keys)))

    def reload(self) -> None:
        """Draws the templates again, after those of the user changed."""
        self._filled = None
        self._fill_galleries()

    def _import(self) -> None:
        self.importRequested.emit()  # done when it returns
        self.reload()

    def _rename(self, key: str) -> None:
        self.renameRequested.emit(key)
        self.reload()

    def _delete(self, key: str) -> None:
        self.deleteRequested.emit(key)
        self.reload()

    def _show_details(self, current: QListWidgetItem | None, _previous: object = None) -> None:
        template = self._templates.get(_value(current))
        self.details_panel.show_template(template)
        self.create_button.setEnabled(template is not None)

    def _create(self, *_args: object) -> None:
        """The template of the New page, in the colors chosen there."""
        key = self.gallery.current_value()
        if key:
            self.templateChosen.emit(key, self.variants.current_variant() or "")

    def _create_usual(self, key: str) -> None:
        """A template of the Home page starts at once, in its usual colors."""
        self.templateChosen.emit(key, "")

    def set_recent(self, paths: Sequence[Path]) -> None:
        """The recent projects that exist, on the Home and Open pages."""
        for listing, empty in (
            (self.home_recent, self.home_no_recent),
            (self.recent_list, self.no_recent),
        ):
            listing.set_paths(paths)
            empty.setVisible(not paths)
        self.clear_button.setVisible(bool(paths))

    def set_info(self, doc: ProjectDocument) -> None:
        """What the Information page says about the project."""
        project = doc.project
        self._folder = doc.path.parent if doc.path is not None else None
        self.info_name.setText(doc.display_name())
        titles = str(len(project.titles))
        free = len(empty_slots(project))
        if free:
            titles += " — " + trn(
                "{count} emplacement libre", "{count} emplacements libres", free
            ).format(count=free)
        values = {
            "location": str(self._folder) if self._folder is not None else "—",
            "state": saved_state(doc),
            "disc": project.disc.disc_type.label,
            "rate": frame_rate_name(project.disc.frame_rate),
            "sound": AC3_BIT_RATE.option(project.disc.ac3_bit_rate).name,
            "loudness": NORMALIZE_LOUDNESS.value_name(project.disc.normalize_loudness),
            "volume": project.disc.volume_label,
            "start": describe_action(project, project.first_play),
            "menus": str(len(project.menus)),
            "titles": titles,
        }
        for key, value in values.items():
            self.info_values[key].setText(value)
        self.folder_button.setEnabled(self._folder is not None)

    def _open_folder(self) -> None:
        if self._folder is not None:
            self.folderRequested.emit(str(self._folder))

    # ------------------------------------------------------------------ showing
    @property
    def current_page(self) -> str:
        shown = self.stack.currentWidget()
        return next(key for key, page in self._pages.items() if page is shown)

    def show_page(self, key: str) -> None:
        if key in (HOME, NEW):
            self._fill_galleries()
        self.stack.setCurrentWidget(self._pages[key])
        self.page_buttons[key].setChecked(True)
        for button, action in self.command_buttons:
            button.setEnabled(action.isEnabled())

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self._paint_rail()
        for listing in (self.home_recent, self.recent_list):
            listing.delegate.theme = theme
            listing.viewport().update()
