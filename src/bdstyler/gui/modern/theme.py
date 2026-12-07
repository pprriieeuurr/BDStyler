"""Colors and style sheet of the modern interface, for the light and the dark color schemes.

The window takes the palette and the style sheet of the scheme of the system
(:func:`current_theme`), over the Fusion style that the application uses on every system. Only
the parts of the modern interface are restyled; fields and lists keep their Fusion shapes, with
the colors of the palette.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from PySide6.QtGui import QColor, QGuiApplication, QPalette

__all__ = ["DARK", "LIGHT", "Theme", "current_theme", "palette", "stylesheet"]


@dataclass(frozen=True, slots=True)
class Theme:
    """The colors of the modern interface in one color scheme."""

    dark: bool
    window: str  # behind the ribbon and the panes
    surface: str  # ribbon, panes, status bar, File view
    field: str  # text fields and lists
    header: str  # the strip at the top and the rail of the File view, in the accent color
    header_text: str
    header_hover: str
    header_selected: str
    header_disabled: str
    text: str
    muted: str  # secondary text
    disabled: str
    border: str
    hover: str
    pressed: str
    selected: str  # background of the chosen item or of a checked button
    accent: str  # marks of selection, primary buttons, focus
    accent_hover: str
    accent_text: str  # text on the accent
    canvas: str  # around the menu being edited
    scrollbar: str
    icon: str  # strokes of the icons
    icon_accent: str  # accents of the icons


LIGHT = Theme(
    dark=False,
    window="#f1f2f4",
    surface="#ffffff",
    field="#ffffff",
    header="#1e4fbf",
    header_text="#ffffff",
    header_hover="#3b68cc",
    header_selected="#17409c",
    header_disabled="#7f9bdb",
    text="#1f1f1f",
    muted="#5f6368",
    disabled="#a9acb1",
    border="#dcdee2",
    hover="#eef1f6",
    pressed="#dbe3f2",
    selected="#dfe9fc",
    accent="#2563eb",
    accent_hover="#1d4ed8",
    accent_text="#ffffff",
    canvas="#e4e6ea",
    scrollbar="#c3c6cc",
    icon="#3f4650",
    icon_accent="#2563eb",
)

DARK = Theme(
    dark=True,
    window="#1b1c1f",
    surface="#26282c",
    field="#1f2023",
    header="#17306b",
    header_text="#ffffff",
    header_hover="#27437f",
    header_selected="#101f49",
    header_disabled="#6a7cab",
    text="#eceef1",
    muted="#a9aeb6",
    disabled="#686d75",
    border="#3a3d43",
    hover="#33363c",
    pressed="#3e4249",
    selected="#25395f",
    accent="#5b93f8",
    accent_hover="#79a8fa",
    accent_text="#0b1220",
    canvas="#141517",
    scrollbar="#4a4e55",
    icon="#d6d9de",
    icon_accent="#6ea2ff",
)


def current_theme() -> Theme:
    """The theme of the color scheme that the application shows (light or dark)."""
    dark = QGuiApplication.palette().window().color().lightness() < 128
    return DARK if dark else LIGHT


def palette(theme: Theme) -> QPalette:
    """The colors of ``theme`` for the widgets that Fusion draws."""
    result = QPalette()
    roles = {
        QPalette.ColorRole.Window: theme.surface,
        QPalette.ColorRole.WindowText: theme.text,
        QPalette.ColorRole.Base: theme.field,
        QPalette.ColorRole.AlternateBase: theme.hover,
        QPalette.ColorRole.Text: theme.text,
        QPalette.ColorRole.Button: theme.surface,
        QPalette.ColorRole.ButtonText: theme.text,
        QPalette.ColorRole.Highlight: theme.accent,
        QPalette.ColorRole.HighlightedText: theme.accent_text,
        QPalette.ColorRole.PlaceholderText: theme.muted,
        QPalette.ColorRole.ToolTipBase: theme.surface,
        QPalette.ColorRole.ToolTipText: theme.text,
        QPalette.ColorRole.Link: theme.accent,
    }
    for role, color in roles.items():
        result.setColor(role, QColor(color))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        result.setColor(QPalette.ColorGroup.Disabled, role, QColor(theme.disabled))
    return result


def stylesheet(theme: Theme) -> str:
    """The style sheet of the modern window in ``theme``; it reaches its dialogs too."""
    return _TEMPLATE.format(**asdict(theme))


# Object names and properties are given by the widgets of the package.
_TEMPLATE = """
QWidget#modernRoot {{ background: {window}; }}

/* ---- header ---------------------------------------------------------------- */
QWidget#header {{ background: {header}; }}
QWidget#header QLabel {{ color: {header_text}; }}
QLabel#headerState {{ color: {header_text}; font-size: 11px; }}
QWidget#header QToolButton {{
    background: transparent; border: none; border-radius: 4px; padding: 4px;
    color: {header_text};
}}
QWidget#header QToolButton:hover {{ background: {header_hover}; }}
QWidget#header QToolButton:pressed {{ background: {header_selected}; }}
QLineEdit#headerSearch {{
    background: {surface}; color: {text}; border: 1px solid {surface}; border-radius: 4px;
    padding: 3px 6px; selection-background-color: {accent};
}}

/* ---- ribbon ---------------------------------------------------------------- */
QToolButton#ribbonFile {{
    background: {header}; color: {header_text}; border: none; border-radius: 4px;
    padding: 4px 16px; margin: 3px 4px 2px 8px; font-weight: 600;
}}
QToolButton#ribbonFile:hover {{ background: {header_hover}; }}
QTabBar#ribbonTabs {{ background: transparent; qproperty-drawBase: 0; }}
QTabBar#ribbonTabs::tab {{
    background: transparent; color: {text}; border: none;
    border-bottom: 3px solid transparent; padding: 6px 11px 4px 11px; margin: 0 1px;
}}
QTabBar#ribbonTabs::tab:hover {{ background: {hover}; border-radius: 4px; }}
QTabBar#ribbonTabs::tab:selected {{ font-weight: 600; border-bottom: 3px solid {accent}; }}
QToolButton#ribbonCollapse {{
    background: transparent; border: none; border-radius: 4px; padding: 3px; margin-right: 8px;
}}
QToolButton#ribbonCollapse:hover {{ background: {hover}; }}
QFrame#ribbonBody {{
    background: {surface}; border: 1px solid {border}; border-radius: 8px;
}}
QToolButton[ribbon="large"], QToolButton[ribbon="small"] {{
    background: transparent; color: {text}; border: 1px solid transparent; border-radius: 4px;
}}
QToolButton[ribbon="large"] {{ padding: 3px 4px 1px 4px; }}
QToolButton[ribbon="small"] {{ padding: 1px 5px 1px 3px; }}
QToolButton[ribbon]:hover {{ background: {hover}; }}
QToolButton[ribbon]:pressed {{ background: {pressed}; }}
QToolButton[ribbon]:checked {{ background: {selected}; border-color: {accent}; }}
QToolButton[ribbon]:open {{ background: {pressed}; }}
QToolButton[ribbon]:disabled {{ color: {disabled}; }}
QToolButton[ribbon]::menu-indicator {{ image: none; width: 0; }}
QToolButton[primary="true"] {{
    background: {accent}; color: {accent_text}; font-weight: 600;
}}
QToolButton[primary="true"]:hover {{ background: {accent_hover}; }}
QToolButton[primary="true"]:pressed {{ background: {accent_hover}; }}
QToolButton[primary="true"]:disabled {{ background: {border}; color: {disabled}; }}
QLabel#ribbonCaption {{ color: {muted}; font-size: 11px; }}
QFrame#ribbonSeparator {{ background: {border}; border: none; }}
QCheckBox[ribbon="check"] {{ color: {text}; spacing: 6px; padding: 1px 4px; }}
QCheckBox[ribbon="check"]:disabled {{ color: {disabled}; }}

/* ---- panes ------------------------------------------------------------------ */
QFrame#pane {{ background: {surface}; border: 1px solid {border}; border-radius: 8px; }}
QLabel#paneTitle {{ font-weight: 600; color: {text}; }}
QLabel#paneEmpty {{ color: {muted}; }}
QToolButton#paneButton {{
    background: transparent; border: none; border-radius: 4px; padding: 3px; color: {text};
}}
QToolButton#paneButton:hover {{ background: {hover}; }}
QToolButton#paneButton:pressed {{ background: {pressed}; }}
QToolButton#segment {{
    background: transparent; color: {muted}; border: none;
    border-bottom: 2px solid transparent; padding: 4px 8px;
}}
QToolButton#segment:hover {{ color: {text}; }}
QToolButton#segment:checked {{
    color: {text}; font-weight: 600; border-bottom: 2px solid {accent};
}}
QListWidget#menuList, QListWidget#videoList {{
    background: transparent; border: none; outline: none;
}}
QFrame#pane QScrollArea {{ background: {surface}; border: none; }}
QWidget#paneContents {{ background: {surface}; }}
/* the notes of the panels, shown grayed: readable on the white of the pane */
QWidget#paneContents QLabel:disabled {{ color: {muted}; }}
/* the sides transparent rather than absent: without them, Qt gave the rows of a form that holds
   a wrapped text less than their height (the burner of the burn dialog) */
QFrame#pane QGroupBox, QDialog QGroupBox {{
    border: 1px solid transparent; border-top-color: {border}; margin-top: 20px;
    padding-top: 4px; font-weight: 600;
}}
QFrame#pane QGroupBox::title, QDialog QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left; left: 0; top: 2px;
}}
/* the dialogs of the window: on the same background as the panes */
QDialog {{ background: {surface}; }}
QDialog QLabel:disabled {{ color: {muted}; }}
QSplitter#modernSplitter::handle {{ background: transparent; }}
QWidget#canvasEmpty {{ background: {canvas}; }}

/* ---- buttons ---------------------------------------------------------------- */
QFrame#pane QPushButton, QDialog QPushButton, QWidget#backstage QPushButton {{
    background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 4px;
}}
/* in the dialogs and the panes, as tall as the fields beside them */
QFrame#pane QPushButton, QDialog QPushButton {{ padding: 3px 12px; }}
QWidget#backstage QPushButton {{ padding: 4px 12px; min-height: 18px; }}
QFrame#pane QPushButton:hover, QDialog QPushButton:hover,
QWidget#backstage QPushButton:hover {{ background: {hover}; }}
QFrame#pane QPushButton:pressed, QDialog QPushButton:pressed,
QWidget#backstage QPushButton:pressed {{ background: {pressed}; }}
QFrame#pane QPushButton:disabled, QDialog QPushButton:disabled,
QWidget#backstage QPushButton:disabled {{ color: {disabled}; }}
QDialog QPushButton:default, QWidget#backstage QPushButton[primary="true"] {{
    background: {accent}; color: {accent_text}; border-color: {accent};
}}
QDialog QPushButton:default:hover, QWidget#backstage QPushButton[primary="true"]:hover {{
    background: {accent_hover};
}}
QDialog QPushButton:default:disabled {{
    background: {border}; color: {disabled}; border-color: {border};
}}

/* ---- status bar ------------------------------------------------------------- */
QStatusBar#modernStatus {{
    background: {surface}; border-top: 1px solid {border}; color: {muted};
}}
QStatusBar#modernStatus::item {{ border: none; }}
QStatusBar#modernStatus QLabel {{ color: {muted}; padding: 0 4px; }}
QStatusBar#modernStatus QToolButton {{
    background: transparent; border: none; border-radius: 3px; padding: 2px 5px; color: {muted};
}}
QStatusBar#modernStatus QToolButton:hover {{ background: {hover}; }}
QStatusBar#modernStatus QToolButton:checked {{ background: {selected}; color: {text}; }}
QSlider#zoomSlider::groove:horizontal {{ height: 2px; background: {scrollbar}; }}
QSlider#zoomSlider::handle:horizontal {{
    width: 8px; margin: -6px 0; border-radius: 3px; background: {muted};
}}
QSlider#zoomSlider::handle:horizontal:hover {{ background: {accent}; }}

/* ---- File view -------------------------------------------------------------- */
QWidget#backstage {{ background: {surface}; }}
QWidget#backstageRail {{ background: {header}; }}
QWidget#backstageRail QPushButton {{
    background: transparent; color: {header_text}; border: none; border-radius: 0;
    border-left: 3px solid transparent; padding: 9px 24px 9px 14px; text-align: left;
    font-size: 13px;
}}
QWidget#backstageRail QPushButton:hover {{ background: {header_hover}; }}
QWidget#backstageRail QPushButton:checked {{
    background: {header_selected}; border-left: 3px solid {header_text}; font-weight: 600;
}}
QWidget#backstageRail QFrame {{ background: {header_hover}; border: none; }}
QScrollArea#backstageScroll {{ background: {surface}; border: none; }}
QWidget#backstagePage {{ background: {surface}; }}
QLabel#backstageTitle {{ font-size: 26px; color: {text}; }}
QLabel#backstageSection {{ font-size: 14px; font-weight: 600; color: {text}; }}
QLabel#backstageMuted {{ color: {muted}; }}
QListWidget#templateGallery, QListWidget#recentList {{
    background: transparent; border: none; outline: none;
}}
QListWidget#templateGallery::item {{
    border: 2px solid transparent; border-radius: 6px; color: {text};
}}
QListWidget#templateGallery::item:hover {{ background: {hover}; }}
QListWidget#templateGallery::item:selected {{
    background: {selected}; border-color: {accent}; color: {text};
}}

/* ---- scroll bars ------------------------------------------------------------ */
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle {{ background: {scrollbar}; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 24px; }}
QScrollBar::handle:horizontal {{ min-width: 24px; }}
QScrollBar::handle:hover {{ background: {muted}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
"""
