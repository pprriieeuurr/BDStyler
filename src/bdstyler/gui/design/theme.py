"""The palette and the style sheet of the interface, made from :mod:`.tokens`.

:func:`apply` gives them to the whole application, dialogs included. Widgets ask for a look by
their object name or by a dynamic property:

* ``QPushButton[variant="primary"]`` (the accent gradient), ``="secondary"``, ``="ghost"``,
  ``="danger"``; ``QPushButton:default`` of a dialog looks primary.
* ``QToolButton[variant="tool"]``: an icon over its name (the toolbar), ``="icon"``: an icon alone,
  ``="step"``: a short text with no room to spare (the steps of the preview of a title, in a panel
  of 310 px), ``="box"``: framed as a push button is.
* ``QLabel[role="caption"]`` (small capitals), ``="muted"``, ``="subtle"``, ``="title"``,
  ``="heading"``, ``="section"``, ``="danger"`` (a note about what is wrong).
* ``QFrame[card="true"]``, ``QFrame[separator="true"]``.

Fonts are those of the system; sizes are in pixels, so that they follow the screen's scaling.
"""

from __future__ import annotations

import atexit
import gc
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from . import icons, style_dialogs, style_editor, style_file_view, style_inspector, style_output
from .tokens import Theme, readable, set_current

__all__ = [
    "apply",
    "ensure",
    "palette",
    "restyle_all",
    "scheme_for",
    "stylesheet",
    "system_font",
    "system_scheme",
]

_FONT_FAMILIES = ["Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans"]


def system_font(pixel_size: int = 13) -> QFont:
    """The font of the interface."""
    font = QFont()
    font.setFamilies(_FONT_FAMILIES)
    font.setPixelSize(pixel_size)
    return font


def palette(colors: Theme) -> QPalette:
    """The colors for the widgets that Fusion draws."""
    result = QPalette()
    roles = {
        QPalette.ColorRole.Window: colors.dialog,
        QPalette.ColorRole.WindowText: colors.text,
        QPalette.ColorRole.Base: colors.field,
        QPalette.ColorRole.AlternateBase: colors.card,
        QPalette.ColorRole.Text: colors.text,
        QPalette.ColorRole.Button: colors.control,
        QPalette.ColorRole.ButtonText: colors.text,
        QPalette.ColorRole.Highlight: colors.accent_strong,
        QPalette.ColorRole.HighlightedText: colors.accent_text,
        QPalette.ColorRole.PlaceholderText: colors.subtle,
        QPalette.ColorRole.ToolTipBase: colors.control,
        QPalette.ColorRole.ToolTipText: colors.text,
        QPalette.ColorRole.Link: colors.link,
        QPalette.ColorRole.LinkVisited: colors.link,
        QPalette.ColorRole.Light: colors.hover,
        QPalette.ColorRole.Midlight: colors.control,
        QPalette.ColorRole.Mid: colors.field_border,
        QPalette.ColorRole.Dark: colors.border,
        QPalette.ColorRole.Shadow: "#000000",
    }
    for role, color in roles.items():
        result.setColor(role, QColor(color))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
        QPalette.ColorRole.HighlightedText,
    ):
        result.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors.disabled))
    result.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, QColor(colors.panel))
    result.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, QColor(colors.panel))
    return result


# The marks that a style sheet can only show as pictures: (name, icon, color of the theme, size).
# Each is drawn at the size at which it is shown: scaled down, a thin line is too faint to be seen.
_MARKS = (
    ("check", "check", "accent_text", 14),
    ("check-disabled", "check", "disabled", 14),
    ("check-mixed", "minus", "accent_text", 14),  # a box of values that differ
    ("check-mixed-disabled", "minus", "disabled", 14),
    ("menu-check", "check", "text", 14),
    ("down", "chevron_down", "muted", 14),
    ("down-disabled", "chevron_down", "disabled", 14),
    ("right", "chevron_right", "muted", 14),
    ("menu", "small_chevron_down", "muted", 9),  # the indicator of a button that opens a menu
    ("menu-disabled", "small_chevron_down", "disabled", 9),
    ("spin-up", "small_chevron_up", "muted", 10),  # the arrows of a number or a time
    ("spin-up-disabled", "small_chevron_up", "disabled", 10),
    ("spin-down", "small_chevron_down", "muted", 10),
    ("spin-down-disabled", "small_chevron_down", "disabled", 10),
)
#: Folders of the pictures already drawn, by the colors they were drawn in.
_drawn: dict[tuple[str, ...], Path] = {}


def _marks(colors: Theme) -> dict[str, str]:
    """The paths of the pictures of the marks, drawn once per set of colors into a folder of this
    run, which is removed at its end.
    """
    key = tuple(getattr(colors, color) for _name, _icon, color, _size in _MARKS)
    folder = _drawn.get(key)
    if folder is None:
        folder = Path(tempfile.mkdtemp(prefix="bdstyler-theme-"))
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
        for name, icon_name, color, size in _MARKS:
            for suffix, ratio in (("", 1.0), ("@2x", 2.0)):
                picture = icons.pixmap(icon_name, getattr(colors, color), size, ratio)
                picture.save(str(folder / f"{name}{suffix}.png"))
        _drawn[key] = folder
    return {
        name.replace("-", "_"): (folder / f"{name}.png").as_posix()
        for name, _icon, _color, _size in _MARKS
    }


def stylesheet(colors: Theme) -> str:
    """The style sheet of the interface (a running application is needed: it draws pictures):
    the rules of the widgets, then those of each part of the application.
    """
    parts = (style_editor, style_inspector, style_file_view, style_output, style_dialogs)
    # the words of a warning on the ground of a dialog: the amber of the light mode is too pale
    heading_warning = readable(colors.warning, colors.dialog, 4.5)
    accent = QColor(colors.accent)
    drop_wash = f"rgba({accent.red()}, {accent.green()}, {accent.blue()}, 40)"
    return _TEMPLATE.format(
        **asdict(colors),
        **_marks(colors),
        heading_warning=heading_warning,
        drop_wash=drop_wash,
    ) + "".join(part.rules(colors) for part in parts)


#: Property of the application: the colors it was last given.
_GIVEN = "bdstylerTheme"


def system_scheme() -> str:
    """The scheme of the system, "dark" or "light": dark where the system does not say, as the
    interface always was. Whatever scheme the application had been given is forgotten: it would
    hide the system's.
    """
    hints = QGuiApplication.styleHints()
    hints.unsetColorScheme()
    return "light" if hints.colorScheme() == Qt.ColorScheme.Light else "dark"


def scheme_for(appearance: str) -> str:
    """The scheme ("dark" or "light") that ``appearance`` stands for: one of
    :data:`~bdstyler.core.settings.APPEARANCES`, "system" being the system's own.
    """
    if appearance == "system":
        return system_scheme()
    return "light" if appearance == "light" else "dark"


def _signature(colors: Theme, follow_system: bool) -> str:
    return repr((colors, follow_system))


def apply(app: QApplication, colors: Theme, *, follow_system: bool = False) -> None:
    """Gives ``colors`` to the whole application: Fusion, palette, style sheet and font.

    ``follow_system``: the colors are those of the system's scheme, which the application keeps
    following (:func:`system_scheme`); else its own scheme is that of ``colors``.
    """
    set_current(colors)
    app.setStyle("Fusion")
    # The dialogs of the system (files, colors) and the title bars that it draws are in the
    # scheme of the colors, or in that of the system if the application follows it.
    hints = QGuiApplication.styleHints()
    if follow_system:
        hints.unsetColorScheme()
    else:
        hints.setColorScheme(Qt.ColorScheme.Dark if colors.dark else Qt.ColorScheme.Light)
    app.setFont(system_font())
    app.setPalette(palette(colors))
    app.setStyleSheet(stylesheet(colors))
    app.setProperty(_GIVEN, _signature(colors, follow_system))


def ensure(app: QApplication, colors: Theme, *, follow_system: bool = False) -> None:
    """:func:`apply`, unless the application has these colors already: a new style sheet
    restyles every widget there is.
    """
    set_current(colors)
    if app.property(_GIVEN) != _signature(colors, follow_system):
        apply(app, colors, follow_system=follow_system)


def _all_widgets() -> list[QWidget]:
    """``QApplication.allWidgets()``, with the collector off while the list is made: before
    Python 3.12, the Python objects made for it could start the collector halfway, which
    destroyed a widget that was still to be listed and corrupted the memory of the application.
    """
    collecting = gc.isenabled()
    gc.disable()
    try:
        return QApplication.allWidgets()
    finally:
        if collecting:
            gc.enable()


def restyle_all() -> None:
    """The colors changed: every widget that drew something in them (an icon, a style sheet of
    its own) draws it again, by its ``restyle`` method.

    One that fails does not keep the others from it: the first error is raised at the end.
    """
    failure: Exception | None = None
    for widget in _all_widgets():
        restyle = getattr(widget, "restyle", None)
        if callable(restyle):
            try:
                restyle()
            except Exception as error:
                failure = failure or error
    if failure is not None:
        raise failure


_TEMPLATE = """
/* ==== base ================================================================= */
QWidget {{ color: {text}; }}
QMainWindow, QDialog {{ background: {dialog}; }}
QToolTip {{
    background: {control}; color: {text}; border: 1px solid {field_border}; padding: 5px 8px;
    border-radius: 6px;
}}
QLabel {{ background: transparent; }}
QLabel:disabled {{ color: {disabled}; }}
QLabel[role="caption"] {{ color: {subtle}; font-size: 11px; font-weight: 700; }}
QLabel[role="section"] {{ color: {text}; font-size: 12px; font-weight: 700; }}
QLabel[role="muted"] {{ color: {muted}; }}
QLabel[role="subtle"] {{ color: {subtle}; }}
QLabel[role="title"] {{ color: {text}; font-size: 28px; font-weight: 700; }}
QLabel[role="heading"] {{ color: {text}; font-size: 18px; font-weight: 700; }}
QLabel[role="name"] {{ color: {text}; font-weight: 600; }}
QLabel[role="danger"] {{ color: {danger}; }}
/* The title of a part of a dialog (widgets.SectionHeading); the font's capitals. */
QLabel#sectionHeading {{ color: {link}; font-size: 11px; font-weight: 700; }}
QLabel#sectionHeading[kind="warning"] {{ color: {heading_warning}; }}
QLabel#sectionHeading[kind="danger"] {{ color: {danger}; }}
/* The words of a status (widgets.set_tone). */
QLabel[tone="error"] {{ color: {danger}; }}
QLabel[tone="success"] {{ color: {success}; }}
QLabel[tone="warning"] {{ color: {warning_text}; }}
/* A word in a rounded box, of a kind (widgets.Pill). */
QLabel[pill] {{
    background: {control}; color: {text_soft}; border: 1px solid {field_border};
    border-radius: 11px; padding: 3px 10px; font-weight: 600; font-size: 12px;
}}
QLabel[pill="accent"] {{ background: {accent_soft}; color: {link}; border-color: {accent_soft}; }}
QLabel[pill="success"] {{ color: {success}; }}
QLabel[pill="warning"] {{
    background: {warning_soft}; color: {warning_text}; border-color: {warning};
}}
QLabel[pill="danger"] {{ color: {danger}; border-color: {danger}; }}
QLabel:link {{ color: {link}; }}
QFrame[separator="true"] {{ background: {border}; border: none; }}
QFrame[card="true"] {{ background: {card}; border: 1px solid {border}; border-radius: 10px; }}

/* ==== push buttons ========================================================= */
QPushButton {{
    background: {control}; color: {text}; border: 1px solid {field_border}; border-radius: 7px;
    padding: 5px 14px; min-height: 18px;
}}
QPushButton:hover {{ background: {hover}; }}
QPushButton:pressed {{ background: {pressed}; }}
QPushButton:checked {{ background: {accent_soft}; border-color: {accent}; }}
QPushButton:disabled {{ color: {disabled}; border-color: {border}; background: {panel}; }}
QPushButton:focus {{ border-color: {accent}; }}
QPushButton:default, QPushButton[variant="primary"] {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1, stop:0 {accent_strong}, stop:1 {accent_pressed});
    color: {accent_text}; border: 1px solid {accent_pressed};
}}
/* Not on ":default": the size of a button does not count a weight that only a state gives it,
   and its text would be cut. */
QPushButton[variant="primary"] {{ font-weight: 600; }}
QPushButton:default:hover, QPushButton[variant="primary"]:hover {{ background: {accent_strong}; }}
QPushButton:default:pressed, QPushButton[variant="primary"]:pressed {{
    background: {accent_pressed};
}}
QPushButton:default:disabled, QPushButton[variant="primary"]:disabled {{
    background: {control}; color: {disabled}; border-color: {border};
}}
QPushButton[variant="ghost"] {{ background: transparent; border-color: transparent; }}
QPushButton[variant="ghost"]:hover {{ background: {hover}; }}
QPushButton[variant="link"] {{
    background: transparent; border: 1px solid transparent; color: {link}; padding: 1px 3px;
}}
QPushButton[variant="link"]:hover {{ color: {text}; }}
QPushButton[variant="danger"] {{ color: {danger}; }}
/* Where the keyboard is: the edge in the main color, or a thicker one in the color of the text on
   a button filled with the main color, with a pixel less of padding so that nothing moves. The
   other buttons and controls below say it the same way. */
QPushButton[variant="ghost"]:focus, QPushButton[variant="link"]:focus {{ border-color: {accent}; }}
QPushButton:checked:focus {{ border-color: {text}; }}  /* held down, its edge has the color */
QPushButton:default:focus, QPushButton[variant="primary"]:focus {{
    border: 2px solid {text}; padding: 4px 13px;
}}

/* ==== tool buttons ========================================================= */
QToolButton {{
    background: transparent; color: {text_soft}; border: 1px solid transparent;
    border-radius: 7px; padding: 4px;
}}
QToolButton:hover {{ background: {hover}; }}
QToolButton:pressed {{ background: {pressed}; }}
QToolButton:checked {{ background: {accent_soft}; border-color: {accent}; }}
QToolButton:disabled {{ color: {disabled}; }}
QToolButton:focus {{ border-color: {accent}; }}
QToolButton:checked:focus {{ border-color: {text}; }}
QToolButton::menu-indicator {{ image: none; width: 0; }}
/* A button that only opens a menu says so with a small chevron. */
QToolButton[variant="tool"][popupMode="2"]::menu-indicator {{
    image: url("{menu}"); width: 9px; height: 9px;
    subcontrol-origin: padding; subcontrol-position: top right;
}}
/* The state goes after the part: before it, Qt takes the rule for one of the whole button and
   draws the chevron over its icon. */
QToolButton[variant="tool"][popupMode="2"]::menu-indicator:disabled {{
    image: url("{menu_disabled}");
}}
QToolButton[popupMode="1"] {{ padding-right: 16px; }}
QToolButton[popupMode="1"]::menu-button {{
    border: none; width: 14px; border-top-right-radius: 7px; border-bottom-right-radius: 7px;
}}
QToolButton[variant="tool"] {{ padding: 6px 6px 4px 6px; font-size: 12px; }}
QToolButton[variant="step"] {{ padding: 4px 2px; }}
QToolButton[variant="box"] {{ background: {control}; border-color: {field_border}; }}
QToolButton[variant="box"]:hover {{ background: {hover}; }}
QToolButton[variant="box"]:focus {{ border-color: {accent}; }}

/* ==== fields =============================================================== */
QLineEdit, QSpinBox, QDoubleSpinBox, QTimeEdit, QComboBox, QPlainTextEdit, QTextEdit,
QTextBrowser {{
    background: {field}; color: {text}; border: 1px solid {field_border}; border-radius: 7px;
    padding: 4px 8px; selection-background-color: {accent_strong};
    selection-color: {accent_text};
    /* Without it, what an empty field says it wants is the text color half transparent. */
    placeholder-text-color: {subtle};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTimeEdit:focus, QComboBox:focus,
QPlainTextEdit:focus, QTextEdit:focus, QTextBrowser:focus {{ border-color: {accent}; }}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QTimeEdit:disabled,
QComboBox:disabled, QPlainTextEdit:disabled {{
    color: {disabled}; border-color: {border}; background: {panel};
    placeholder-text-color: {disabled};
}}
QLineEdit[readOnly="true"] {{ color: {muted}; }}
/* The arrow takes its own 22 px out of the text: a padding as wide again left a third of a
   field of the inspector for its text. */
QComboBox {{ padding-right: 4px; min-height: 18px; }}
QComboBox::drop-down {{
    subcontrol-origin: padding; subcontrol-position: center right; border: none; width: 22px;
}}
QComboBox::down-arrow {{ image: url("{down}"); width: 14px; height: 14px; }}
QComboBox::down-arrow:disabled {{ image: url("{down_disabled}"); }}
QComboBox QAbstractItemView {{
    background: {control}; border: 1px solid {field_border}; border-radius: 8px; padding: 4px;
    selection-background-color: {accent_soft}; selection-color: {text}; outline: none;
}}
/* The list of a combo box, open, is where the keyboard is: it says it enough itself. */
QComboBox QAbstractItemView:focus {{ border-color: {field_border}; }}
QSpinBox, QDoubleSpinBox, QTimeEdit {{ padding-right: 18px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button, QTimeEdit::up-button {{
    subcontrol-origin: border; subcontrol-position: top right; background: transparent;
    border: none; width: 18px;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button, QTimeEdit::down-button {{
    subcontrol-origin: border; subcontrol-position: bottom right; background: transparent;
    border: none; width: 18px;
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QTimeEdit::up-arrow {{
    image: url("{spin_up}"); width: 10px; height: 10px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QTimeEdit::down-arrow {{
    image: url("{spin_down}"); width: 10px; height: 10px;
}}
/* ":off": the value is at that end. */
QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled, QTimeEdit::up-arrow:disabled,
QSpinBox::up-arrow:off, QDoubleSpinBox::up-arrow:off, QTimeEdit::up-arrow:off {{
    image: url("{spin_up_disabled}");
}}
QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled, QTimeEdit::down-arrow:disabled,
QSpinBox::down-arrow:off, QDoubleSpinBox::down-arrow:off, QTimeEdit::down-arrow:off {{
    image: url("{spin_down_disabled}");
}}

/* ==== check boxes, radios, sliders, progress =============================== */
QCheckBox, QRadioButton {{ background: transparent; spacing: 8px; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {disabled}; }}
QCheckBox::indicator, QRadioButton::indicator, QListView::indicator, QTreeView::indicator,
QTableView::indicator {{
    width: 16px; height: 16px;
}}
/* The outline of a box not checked is all that shows it: in the faint color, not the pale edge of
   the fields. */
QCheckBox::indicator, QListView::indicator, QTreeView::indicator, QTableView::indicator {{
    background: {field}; border: 1px solid {faint}; border-radius: 4px;
}}
QCheckBox::indicator:hover, QListView::indicator:hover, QTreeView::indicator:hover,
QTableView::indicator:hover {{
    border-color: {accent};
}}
QCheckBox::indicator:checked, QListView::indicator:checked, QTreeView::indicator:checked,
QTableView::indicator:checked {{
    background: {accent_strong}; border-color: {accent_strong}; image: url("{check}");
}}
QCheckBox::indicator:disabled, QListView::indicator:disabled, QTreeView::indicator:disabled,
QTableView::indicator:disabled {{
    border-color: {border}; background: {panel};
}}
QCheckBox::indicator:checked:disabled, QTableView::indicator:checked:disabled {{
    image: url("{check_disabled}");
}}
/* Half checked: a switch of several elements that differ. */
QCheckBox::indicator:indeterminate {{
    background: {accent_strong}; border-color: {accent_strong}; image: url("{check_mixed}");
}}
QCheckBox::indicator:indeterminate:disabled {{
    background: {panel}; border-color: {border}; image: url("{check_mixed_disabled}");
}}
/* Settings shown while a disc is made (property "locked"): they cannot be changed, what they
   say stays readable. */
[locked="true"] QLabel:disabled, [locked="true"] QCheckBox:disabled,
[locked="true"] QLineEdit:disabled, [locked="true"] QSpinBox:disabled,
[locked="true"] QComboBox:disabled {{ color: {muted}; }}
[locked="true"] QPushButton:checked:disabled {{
    background: {accent_soft}; border-color: {subtle};
}}
[locked="true"] QCheckBox::indicator:disabled {{ border-color: {subtle}; }}
[locked="true"] QCheckBox::indicator:checked:disabled {{
    background: {subtle}; border-color: {subtle}; image: url("{check}");
}}
QRadioButton::indicator {{
    background: {field}; border: 1px solid {faint}; border-radius: 8px;
}}
/* As large as the others, a round one in its thick ring: the width is that inside the ring. */
QRadioButton::indicator:checked {{
    width: 8px; height: 8px; background: {field}; border: 5px solid {accent_strong};
    border-radius: 9px;
}}
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{
    width: 14px; height: 14px; border: 2px solid {accent};
}}
QCheckBox::indicator:checked:focus, QCheckBox::indicator:indeterminate:focus {{
    border-color: {text};
}}
QRadioButton::indicator:checked:focus {{
    width: 8px; height: 8px; background: {accent_strong}; border: 5px solid {text};
}}
QSlider::groove:horizontal {{ height: 4px; background: {field_border}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 12px; height: 12px; margin: -5px 0; border-radius: 7px; background: {handle};
    border: 1px solid {accent};
}}
QSlider::handle:horizontal:hover {{ background: {handle_hover}; }}
QSlider::handle:horizontal:focus {{
    width: 10px; height: 10px; border: 2px solid {text}; background: {accent};
}}
QSlider::groove:horizontal:disabled {{ background: {panel}; }}
QSlider::sub-page:horizontal:disabled {{ background: {disabled}; }}
QSlider::handle:horizontal:disabled {{ background: {disabled}; border-color: {disabled}; }}
QProgressBar {{
    background: {control}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px;
    text-align: center; color: transparent;
}}
QProgressBar::chunk {{ background: {accent}; border-radius: 4px; }}

/* ==== lists, trees, tables ================================================= */
QListView, QTreeView, QTableView {{
    background: {field}; border: 1px solid {border}; border-radius: 8px; outline: none;
    alternate-background-color: {card};
}}
QListView:focus, QTreeView:focus, QTableView:focus {{ border-color: {accent}; }}
QListView::item, QTreeView::item {{ padding: 3px 4px; border-radius: 5px; }}
QListView::item:hover, QTreeView::item:hover, QTableView::item:hover {{ background: {hover}; }}
QListView::item:selected, QTreeView::item:selected, QTableView::item:selected {{
    background: {accent_soft}; color: {text};
}}
QHeaderView::section {{
    background: {dialog_header}; color: {muted}; border: none; border-bottom: 1px solid {border};
    padding: 5px 8px; font-weight: 600;
}}
QTableView {{ gridline-color: {border}; }}

/* ==== menus ================================================================ */
QMenu {{
    background: {control}; border: 1px solid {field_border}; border-radius: 10px; padding: 6px;
}}
QMenu::item {{ padding: 6px 28px 6px 26px; border-radius: 6px; }}
QMenu::item:selected {{ background: {accent_soft}; }}
QMenu::item:disabled {{ color: {disabled}; }}
QMenu::separator {{ height: 1px; background: {border}; margin: 5px 8px; }}
QMenu::icon {{ left: 7px; }}
QMenu::indicator {{ width: 14px; height: 14px; left: 6px; }}
QMenu::indicator:checked {{ image: url("{menu_check}"); }}
QMenuBar {{ background: {header}; }}
QMenuBar::item:selected {{ background: {hover}; }}

/* ==== tabs, groups, splitters ============================================== */
QTabBar::tab {{
    background: transparent; color: {muted}; border: none; border-bottom: 2px solid transparent;
    padding: 7px 12px; margin: 0 2px;
}}
QTabBar::tab:hover {{ color: {text}; }}
QTabBar::tab:selected {{ color: {text}; font-weight: 600; border-bottom: 2px solid {accent}; }}
QTabBar::tab:selected:focus {{
    border: 1px solid {accent}; border-bottom-width: 2px; padding: 6px 11px 7px 11px;
}}
QTabWidget::pane {{ border: none; }}
QGroupBox {{
    border: 1px solid transparent; border-top-color: {border}; margin-top: 22px; padding-top: 6px;
    font-weight: 700;
}}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left; left: 0; top: 4px; color: {text};
}}
QSplitter::handle {{ background: {border}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}
QScrollArea {{ background: transparent; border: none; }}

/* ==== scroll bars ========================================================== */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle {{ background: {scrollbar}; border-radius: 3px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 28px; }}
QScrollBar::handle:horizontal {{ min-width: 28px; }}
QScrollBar::handle:hover {{ background: {scrollbar_hover}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

/* ==== the parts of the window ============================================== */
#titleBar {{ background: {header}; border-bottom: 1px solid {border}; }}
#titleName {{ font-weight: 700; font-size: 13px; }}
#titleState {{ color: {subtle}; font-size: 11px; }}
#titleBar QLabel#modifiedPill {{ font-size: 10px; padding: 0 6px; border-radius: 7px; }}
#titleBar #backButton {{
    background: {control}; border: 1px solid {field_border}; border-radius: 15px;
}}
#titleBar #backButton:hover {{ background: {hover}; }}
#titleBar #backButton:focus {{ border-color: {accent}; }}
#titleBar #historyBox {{
    background: {control}; border: 1px solid {field_border}; border-radius: 7px;
}}
#titleBar #historyBox QToolButton {{ border: none; padding: 5px 7px; }}
#titleBar QToolButton#fileButton {{ padding: 5px 10px; font-weight: 600; }}
/* The choice of the mode: editing or simulation (widgets.SegmentedControl). */
#segmented {{ background: {canvas}; border: 1px solid {border}; border-radius: 9px; }}
#segmented #segmentButton {{
    background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 3px 17px;
    color: {muted}; font-weight: 600;
}}
#segmented #segmentButton:hover {{ color: {text}; }}
#segmented #segmentButton:checked {{
    background: {accent_strong}; border-color: {accent_strong}; color: {accent_text};
}}
#segmented #segmentButton:disabled {{ color: {disabled}; }}
#segmented #segmentButton:focus {{ border-color: {accent}; }}
#segmented #segmentButton:checked:focus {{ border-color: {text}; }}
/* No min-height: it would replace the fixed height window_button() gives these buttons. */
#windowButton {{
    background: transparent; border: none; border-radius: 0; padding: 0;
}}
#windowButton:hover, #windowButton[hovered="true"] {{ background: {hover}; }}
#windowButton:pressed {{ background: {pressed}; }}
#windowButton[close="true"]:hover {{ background: {danger_strong}; }}
#commandSearch {{ background: {canvas}; border-color: {border}; padding: 6px 10px; }}
#commandSearch:focus {{ border-color: {accent}; }}
#toolbar {{ background: {toolbar}; border-bottom: 1px solid {border}; }}
#toolbarCaption {{ color: {subtle}; font-size: 10px; font-weight: 700; }}
/* The two buttons that make the disc: the words in bold and farther from the edges. */
#toolbar QPushButton#compileButton, #toolbar QPushButton#burnButton {{
    font-weight: 600; padding: 6px 16px;
}}
#toolbar QPushButton#compileButton[variant="primary"]:focus {{ padding: 5px 15px; }}
#sidebar, #inspector, #fileRail {{ background: {panel}; }}
#sidebar {{ border-right: 1px solid {border}; }}
#inspector {{ border-left: 1px solid {border}; }}
#inspectorTabs {{ border-bottom: 1px solid {border}; }}
QToolButton#inspectorTab {{
    background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
    color: {muted}; padding: 8px 2px; font-size: 12px;
}}
QToolButton#inspectorTab:hover {{ color: {text}; }}
QToolButton#inspectorTab:checked {{
    color: {text}; font-weight: 600; border-bottom: 2px solid {accent};
}}
QToolButton#inspectorTab:focus {{
    background: {hover}; color: {text}; border: 1px solid {accent}; padding: 7px 1px 9px 1px;
}}
QToolButton#inspectorTab:checked:focus {{ border-bottom: 2px solid {accent}; padding-bottom: 8px; }}
#fileRail {{ border-right: 1px solid {border}; }}
#inspector QScrollArea, #inspector QScrollArea > QWidget > QWidget,
#sidebar QScrollArea, #sidebar QScrollArea > QWidget > QWidget {{ background: {panel}; }}
#sidebar QListView, #sidebar QTreeView {{ background: transparent; border: none; }}
#canvasArea, #fileView {{ background: {canvas}; }}
#statusBar {{ background: {status}; border-top: 1px solid {border}; color: {muted}; }}
#statusBar QLabel {{ color: {muted}; font-size: 12px; }}
#statusBar QToolButton {{ padding: 2px 6px; color: {muted}; }}
#statusBar QToolButton:checked {{ color: {text}; }}
#statusBar QToolButton[popupMode="2"] {{ padding-right: 4px; }}
#statusBar QToolButton[popupMode="2"]::menu-indicator {{
    image: url("{menu}"); width: 9px; height: 9px;
    subcontrol-origin: padding; subcontrol-position: right center;
}}
#dialogHeader {{ background: {dialog_header}; border-bottom: 1px solid {border}; }}
#dialogFooter {{ background: {dialog_header}; border-top: 1px solid {border}; }}
/* Over the window while files are held over it: it stays readable under a light wash. */
#dropOverlay {{ background: {drop_wash}; border: 2px dashed {accent}; border-radius: 10px; }}
#dropOverlay QLabel {{
    background: {panel}; color: {text}; border: 1px solid {border}; border-radius: 10px;
    padding: 10px 18px; font-size: 15px; font-weight: 600;
}}
"""
