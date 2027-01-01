"""The icons of the interface, drawn for BDStyler as SVG paths (no image file).

Each icon is a 24 × 24 drawing in two colors: ``{c}``, the color of its strokes, and ``{a}``,
that of its accents (most icons are drawn in one color, both being the same). :func:`icon`
renders it at the sizes a toolbar or a list asks for, with a grey version for disabled actions.
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .tokens import Theme

__all__ = [
    "ICONS",
    "icon",
    "muted_icon",
    "pixmap",
    "primary_icon",
    "svg",
    "themed_icon",
]

#: Sizes in pixels at which each icon is drawn (16 and 32 on screen, up to twice that on dense
#: screens).
SIZES = (16, 20, 24, 32, 40, 48, 64)

_HEAD = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" '
    'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
)
_BOLD = 'stroke="{a}" stroke-width="2"'
_ACCENT = 'stroke="{a}"'
_FILL = 'fill="{a}" stroke="{a}"'

#: The drawings, by name; :data:`_HEAD` and ``</svg>`` go around each.
ICONS: dict[str, str] = {
    # -- files ------------------------------------------------------------
    "new": f'<path d="M12 21H6V3h8l4 4v5"/><path d="M14 3v4h4"/><path d="M17.5 14.5v7M14 18h7" {_BOLD}/>',
    "open": f'<path d="M3 18V6a1 1 0 0 1 1-1h5l2 2h8a1 1 0 0 1 1 1v2"/><path d="M3 19l3-8.5h16L19 19z" {_ACCENT}/>',
    "folder": '<path d="M3 19V6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v11z"/>',
    "save": f'<path d="M4 4h13l3 3v13H4z"/><path d="M8 4v5h7V4"/><path d="M7 20v-7h10v7" {_ACCENT}/>',
    "save_as": f'<path d="M11 20H4V4h13l3 3v4"/><path d="M8 4v4h7V4"/><path d="M12.5 19l6-6 2.5 2.5-6 6h-2.5z" {_ACCENT}/>',
    "template": f'<path d="M11.5 20H4V4h16v7.5"/><path d="M4 9h16M9.5 9v11"/><path d="M17.5 12.8l1.4 2.8 3.1.5-2.2 2.2.5 3.1-2.8-1.5-2.8 1.5.5-3.1-2.2-2.2 3.1-.5z" {_ACCENT}/>',
    "recent": f'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2" {_ACCENT}/>',
    "home": f'<path d="M3.5 11.5L12 4l8.5 7.5"/><path d="M6 10v10h12V10"/><path d="M10 20v-6h4v6" {_ACCENT}/>',
    "quit": f'<path d="M14 4H5v16h9"/><path d="M10 12h11M17.5 8.5L21 12l-3.5 3.5" {_ACCENT}/>',
    # -- editing ----------------------------------------------------------
    "undo": '<path d="M8.5 5.5L4 10l4.5 4.5"/><path d="M4.5 10H14a5.5 5.5 0 0 1 0 11h-3"/>',
    "redo": '<path d="M15.5 5.5L20 10l-4.5 4.5"/><path d="M19.5 10H10a5.5 5.5 0 0 0 0 11h3"/>',
    "cut": f'<circle cx="6.5" cy="17.5" r="2.5" {_ACCENT}/><circle cx="17.5" cy="17.5" r="2.5" {_ACCENT}/><path d="M8.3 15.7L18 4M15.7 15.7L6 4"/>',
    "copy": '<rect x="8" y="8" width="12" height="13" rx="1.5"/><path d="M16 5v-.5A1.5 1.5 0 0 0 14.5 3h-9A1.5 1.5 0 0 0 4 4.5v11A1.5 1.5 0 0 0 5.5 17H6"/>',
    "paste": f'<path d="M8 5H5v16h4"/><path d="M16 5h3v4"/><rect x="8" y="3" width="8" height="4" rx="1"/><path d="M11 11h6l3 3v8h-9z" {_ACCENT}/>',
    "duplicate": f'<rect x="3.5" y="3.5" width="13" height="13" rx="1.5"/><path d="M8 20.5h11a1.5 1.5 0 0 0 1.5-1.5V8"/><path d="M10 7v6M7 10h6" {_ACCENT}/>',
    "delete": f'<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14"/><path d="M10 11v6M14 11v6" {_ACCENT}/>',
    "select_all": f'<rect x="3.5" y="3.5" width="17" height="17" stroke-dasharray="3 3"/><rect x="8" y="8" width="8" height="8" {_ACCENT}/>',
    # -- arrangement ------------------------------------------------------
    "align_left": f'<path d="M4 3v18"/><rect x="7" y="5" width="13" height="5" {_ACCENT}/><rect x="7" y="14" width="8" height="5" {_ACCENT}/>',
    "align_hcenter": f'<path d="M12 2.5v2.5M12 10v4M12 19v2.5"/><rect x="4" y="5" width="16" height="5" {_ACCENT}/><rect x="7.5" y="14" width="9" height="5" {_ACCENT}/>',
    "align_right": f'<path d="M20 3v18"/><rect x="4" y="5" width="13" height="5" {_ACCENT}/><rect x="9" y="14" width="8" height="5" {_ACCENT}/>',
    "align_top": f'<path d="M3 4h18"/><rect x="5" y="7" width="5" height="13" {_ACCENT}/><rect x="14" y="7" width="5" height="8" {_ACCENT}/>',
    "align_vcenter": f'<path d="M2.5 12H5M10 12h4M19 12h2.5"/><rect x="5" y="4" width="5" height="16" {_ACCENT}/><rect x="14" y="7.5" width="5" height="9" {_ACCENT}/>',
    "align_bottom": f'<path d="M3 20h18"/><rect x="5" y="4" width="5" height="13" {_ACCENT}/><rect x="14" y="9" width="5" height="8" {_ACCENT}/>',
    "distribute_h": f'<path d="M4 3v18M20 3v18"/><rect x="9" y="6" width="6" height="12" {_ACCENT}/>',
    "distribute_v": f'<path d="M3 4h18M3 20h18"/><rect x="6" y="9" width="12" height="6" {_ACCENT}/>',
    "front": f'<path d="M7 11H3V3h8v4M17 13h4v8h-8v-4"/><rect x="7" y="7" width="10" height="10" {_FILL}/>',
    "forward": f'<rect x="3" y="3" width="11" height="11"/><rect x="10" y="10" width="11" height="11" {_FILL}/>',
    "backward": f'<path d="M10 10V3h11v11h-7v-4z" {_FILL}/><rect x="3" y="10" width="11" height="11"/>',
    "back": f'<rect x="7" y="7" width="10" height="10"/><path d="M3 3h10v4H7v6H3z" {_FILL}/><path d="M17 11h4v10H11v-4h6z" {_FILL}/>',
    "group": f'<path d="M3 8V3h5M16 3h5v5M21 16v5h-5M8 21H3v-5"/><rect x="7" y="7" width="4.5" height="4.5" {_ACCENT}/><rect x="12.5" y="12.5" width="4.5" height="4.5" {_ACCENT}/>',
    "ungroup": f'<path d="M3 8V3h5M21 16v5h-5"/><rect x="3.5" y="12.5" width="7" height="7" {_ACCENT}/><rect x="13.5" y="4.5" width="7" height="7" {_ACCENT}/>',
    # -- menus ------------------------------------------------------------
    "menu": f'<rect x="3" y="5" width="18" height="14" rx="1.5"/><path d="M7 10h10" {_BOLD}/><path d="M7.5 14.5h3M13.5 14.5h3"/>',
    "menu_new": f'<path d="M11.5 19H3.5V5h17v6.5"/><path d="M7 10h10"/><path d="M17.5 14v7M14 17.5h7" {_BOLD}/>',
    "menu_rename": f'<path d="M10 19H3.5V5h17v5.5"/><path d="M7 10h8"/><path d="M12.5 19l6-6 2.5 2.5-6 6h-2.5z" {_ACCENT}/>',
    "chapter_menu": f'<rect x="3.5" y="3.5" width="17" height="17" rx="1.5"/><path d="M7 6.5h4v4H7zM13 6.5h4v4h-4zM7 12h4v2.5H7zM13 12h4v2.5h-4z" {_ACCENT}/><path d="M7 17.5h2M11 17.5h2M15 17.5h2"/>',
    "menu_delete": f'<path d="M11.5 19H3.5V5h17v6.5"/><path d="M7 10h10"/><path d="M14.5 14.5l6 6M20.5 14.5l-6 6" {_BOLD}/>',
    "star": f'<path d="M12 3.5l2.6 5.3 5.9.9-4.2 4.1 1 5.8-5.3-2.8-5.3 2.8 1-5.8-4.2-4.1 5.9-.9z" {_ACCENT}/>',
    # -- elements ---------------------------------------------------------
    "text": f'<path d="M5 8V5h14v3"/><path d="M12 5v14M9 19h6" {_ACCENT}/>',
    "image": f'<rect x="3" y="4" width="18" height="16" rx="1.5"/><circle cx="8.5" cy="9.5" r="1.8" {_ACCENT}/><path d="M3.5 17.5L9 12l4 4 3-3 4.5 4.5" {_ACCENT}/>',
    "shape": f'<rect x="3" y="11" width="10" height="10" rx="1"/><circle cx="15" cy="9" r="6" {_ACCENT}/>',
    "button": f'<rect x="3" y="6.5" width="18" height="11" rx="3.5"/><path d="M10.5 9.5l4 2.5-4 2.5z" {_FILL}/>',
    "bg_color": f'<path d="M4.5 10.5l7-7 7 7-6 6a1.4 1.4 0 0 1-2 0z"/><path d="M4.5 10.5h14"/><path d="M20 13.5s2 2.4 2 3.8a2 2 0 0 1-4 0c0-1.4 2-3.8 2-3.8z" {_FILL}/><path d="M4 21h11" stroke="{{a}}" stroke-width="2.6"/>',
    "bg_image": f'<rect x="3" y="3" width="18" height="18" rx="2"/><rect x="6" y="6" width="12" height="12" {_ACCENT}/><path d="M6 16l3.5-3.5 3 3 2-2L18 17" {_ACCENT}/>',
    "swatches": f'<path d="M3.5 4h6.5v13.25a3.25 3.25 0 0 1-6.5 0z"/><path d="M10 9.5L15 4.5 19.5 9 10 18.5" {_ACCENT}/><path d="M15.5 13.5H21v7H7" {_ACCENT}/><path d="M6.75 17.25h.01" stroke="{{a}}" stroke-width="2.4"/>',
    "auto_nav": f'<path d="M12 4v16M4 12h16"/><path d="M9.5 6L12 3.5 14.5 6M9.5 18l2.5 2.5 2.5-2.5M6 9.5L3.5 12 6 14.5M18 9.5l2.5 2.5-2.5 2.5" {_ACCENT}/>',
    # -- videos -----------------------------------------------------------
    "video": f'<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/><path d="M10.5 9.5l4 2.5-4 2.5z" {_FILL}/>',
    "video_add": f'<path d="M11.5 20H3V4h18v7.5"/><path d="M7 4v16M3 9h4M3 15h4M17 4v7"/><path d="M17.5 14v7M14 17.5h7" {_BOLD}/>',
    "slideshow_add": f'<path d="M7 7V4h14v9h-2"/><path d="M11.5 20H3V7h14v4.5"/><path d="M3.5 17.5L8 13l3.5 3.5" {_ACCENT}/><circle cx="7.5" cy="10.7" r="1.3" {_ACCENT}/><path d="M17.5 14v7M14 17.5h7" {_BOLD}/>',
    "video_choose": f'<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M8 4v16M3 9h5M3 15h5"/><path d="M11.5 12H18M15 9l3 3-3 3" {_BOLD}/>',
    "slots_remove": f'<path d="M11.5 20H3V4h18v7.5"/><path d="M7 4v16M3 9h4M3 15h4M17 4v7"/><path d="M14 17.5h7" {_BOLD}/>',
    "name_list": f'<path d="M4 6h2M4 12h2M4 18h2"/><path d="M9.5 6H20M9.5 12H20M9.5 18H16" {_ACCENT}/>',
    "slot": f'<rect x="3" y="4" width="18" height="16" rx="1.5" stroke-dasharray="3 2.5"/><path d="M12 9v6M9 12h6" {_ACCENT}/>',
    "analyze": f'<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 3.5V8.5h-5" {_ACCENT}/>',
    "report": f'<rect x="5" y="3" width="14" height="18" rx="1.5"/><path d="M8.5 8h7M8.5 12h7M8.5 16h4" {_ACCENT}/>',
    # -- view -------------------------------------------------------------
    "zoom_in": f'<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/><path d="M10.5 7.5v6M7.5 10.5h6" {_ACCENT}/>',
    "zoom_out": f'<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/><path d="M7.5 10.5h6" {_ACCENT}/>',
    "zoom_fit": f'<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/><rect x="8" y="8" width="8" height="8" {_ACCENT}/>',
    "zoom_100": f'<rect x="2.5" y="5" width="19" height="14" rx="1.5"/><path d="M6.5 10l1.5-1v6M15 10l1.5-1v6" {_ACCENT}/><path d="M11.5 10.5h.01M11.5 14h.01" stroke-width="2.2"/>',
    "grid_step": f'<rect x="3.5" y="3.5" width="17" height="17"/><path d="M9.2 3.5v17M14.8 3.5v17M3.5 9.2h17M3.5 14.8h17"/><rect x="9.2" y="9.2" width="5.6" height="5.6" {_FILL}/>',
    "clear_guides": f'<path d="M8.5 3v18M3 8.5h18" stroke-dasharray="3 2.5"/><path d="M14.5 14.5l6 6M20.5 14.5l-6 6" {_BOLD}/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>',
    "state_normal": '<rect x="3" y="7.5" width="18" height="9" rx="3.5"/>',
    "state_selected": '<rect x="3" y="7.5" width="18" height="9" rx="3.5" stroke="{a}" stroke-width="2.6"/>',
    "state_activated": f'<rect x="3" y="7.5" width="18" height="9" rx="3.5" {_FILL}/>',
    "simulation": f'<rect x="6.5" y="2.5" width="11" height="19" rx="3.5"/><circle cx="12" cy="8" r="2.6" {_ACCENT}/><path d="M10 13.5h.01M14 13.5h.01M10 17h.01M14 17h.01" stroke-width="2.4"/>',
    "edit_view": f'<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M8.5 4v16"/><path d="M11.5 8.5h6.5" {_BOLD}/>',
    "play": f'<path d="M7 4.5v15l12-7.5z" {_ACCENT}/>',
    "pane_menus": f'<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M9.5 4v16"/><path d="M5.5 8h1.5M5.5 11.5h1.5M5.5 15h1.5" {_ACCENT}/>',
    "pane_format": f'<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M14.5 4v16"/><path d="M17 8h1.5M17 11.5h1.5M17 15h1.5" {_ACCENT}/>',
    "pane_layers": f'<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M3 12.5h18"/><path d="M6 8h4M6 16.5h4" {_ACCENT}/>',
    # -- disc -------------------------------------------------------------
    "disc": f'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.5" {_ACCENT}/>',
    "compile": f'<path d="M18.9 8A8 8 0 1 0 11 19"/><circle cx="11" cy="11" r="2"/><path d="M13 17h8.5M18 13.5l3.5 3.5-3.5 3.5" {_BOLD}/>',
    "burn": f'<path d="M19 15A8.5 8.5 0 1 1 10.5 4"/><circle cx="10.5" cy="12.5" r="2"/><path d="M17.5 2.5c.4 2.3 4 3.5 4 6.6a3.4 3.4 0 0 1-6.8 0c0-1.3.6-2.2 1.4-2.9.1 1.2.8 1.8 1.5 1.9-.7-2-.2-4-.1-5.6z" {_ACCENT}/>',
    "diagnose": f'<path d="M18.8 8.5A8 8 0 1 0 9 18.8"/><circle cx="11" cy="11" r="2"/><circle cx="16" cy="16" r="3.8" {_BOLD}/><path d="M18.8 18.8L22 22" {_BOLD}/>',
    "preferences": f'<circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2" {_ACCENT}/><path d="M12 2.5V6M12 18v3.5M2.5 12H6M18 12h3.5M5.3 5.3l2.5 2.5M16.2 16.2l2.5 2.5M5.3 18.7l2.5-2.5M16.2 7.8l2.5-2.5"/>',
    "palette": f'<path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.8-.8 1.8-1.7 0-.5-.2-.9-.5-1.2a1.7 1.7 0 0 1 1.2-3h2.1A4.4 4.4 0 0 0 21 10.7C21 6.4 17 3 12 3z"/><circle cx="7.5" cy="11.5" r="1.2" {_FILL}/><circle cx="10" cy="7.5" r="1.2" {_FILL}/><circle cx="14.8" cy="7.6" r="1.2" {_FILL}/>',
    "appearance_dark": '<path d="M19.5 14.5A8 8 0 1 1 9.5 4.5a7.2 7.2 0 0 0 10 10z"/>',
    "appearance_light": f'<circle cx="12" cy="12" r="3.8"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4" {_ACCENT}/>',
    "appearance_system": f'<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" {_FILL}/>',
    # -- help -------------------------------------------------------------
    "help": f'<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.4 2.3c-.6.3-.9.8-.9 1.4v.6" {_ACCENT}/><path d="M12 17h.01" stroke="{{a}}" stroke-width="2.4"/>',
    "documentation": f'<path d="M3 5h6a3 3 0 0 1 3 3v12a2.5 2.5 0 0 0-2.5-2.5H3z"/><path d="M21 5h-6a3 3 0 0 0-3 3v12a2.5 2.5 0 0 1 2.5-2.5H21z"/><path d="M6 9h2.5M6 12h2.5M15.5 9H18M15.5 12H18" {_ACCENT}/>',
    "releases": f'<path d="M12 3v11M7 9.5l5 5 5-5" {_BOLD}/><path d="M4 16v4h16v-4"/>',
    "report_problem": f'<path d="M5 21V3.5"/><path d="M5 4h13l-3 4.5 3 4.5H5" {_ACCENT}/>',
    "log_folder": f'<path d="M3 19V6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v11z"/><path d="M7 12h10M7 15.5h7" {_ACCENT}/>',
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6" stroke="{a}" stroke-width="2"/><path d="M12 7.5h.01" stroke="{a}" stroke-width="2.6"/>',
    "qt": f'<rect x="3" y="3" width="18" height="18" rx="2.5"/><circle cx="11.5" cy="11.5" r="4" {_ACCENT}/><path d="M13.5 13.5l3.5 3.5" {_ACCENT}/>',
    # -- the interface itself -----------------------------------------------
    "chevron_up": '<path d="M6 15l6-6 6 6"/>',
    "chevron_down": '<path d="M6 9l6 6 6-6"/>',
    # the chevrons drawn small (spin boxes, a button that opens a menu): their line is thick
    "small_chevron_down": '<path d="M3 7.5l9 9 9-9" stroke-width="3.4"/>',
    "small_chevron_up": '<path d="M3 16.5l9-9 9 9" stroke-width="3.4"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    # -- the 2.0 interface ------------------------------------------------
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.5h.01" stroke-width="1.9"/>',
    "filter": '<path d="M3.5 5h17l-6.5 7.5v5.8l-4 1.8v-7.6z"/>',
    "music": '<path d="M9 17.5V6l11-2v11.5"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="17.5" cy="15.5" r="2.5"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7" stroke-width="2.2"/>',
    "chevron_right": '<path d="M9 6l6 6-6 6"/>',
    "minimize": '<path d="M5 12h14" stroke-width="1.4"/>',
    "maximize": '<rect x="5.5" y="5.5" width="13" height="13" rx="1.2" stroke-width="1.4"/>',
    "restore": '<rect x="5" y="8" width="11" height="11" rx="1.2" stroke-width="1.4"/><path d="M8 8V6a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-2" stroke-width="1.4"/>',
    "window_close": '<path d="M6 6l12 12M18 6L6 18" stroke-width="1.4"/>',
    "arrow_left": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    "bolt": '<path d="M13 2.5L4.5 13.5H11l-1 8 9-11.5h-6.5z" fill="{a}" stroke="{a}" stroke-width="1"/>',
    "arrow_right": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "import": '<path d="M12 3.5v11M7.5 10.5l4.5 4.5 4.5-4.5"/><path d="M4 16v3.5h16V16"/>',
    "folder_disc": '<path d="M3 18.5V6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v2.5"/><path d="M11 19H3"/><circle cx="16.5" cy="15.5" r="4.5"/><circle cx="16.5" cy="15.5" r="1"/>',
    "disc_burn": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r=".6"/>',
    "warning": '<path d="M12 4L2.8 19.5h18.4z"/><path d="M12 10v4.5M12 17.2h.01" stroke-width="1.9"/>',
    "error": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.5h.01" stroke-width="1.9"/>',
    "more": '<path d="M5.5 12h.01M12 12h.01M18.5 12h.01" stroke-width="2.6"/>',
    "shapes": '<path d="M12 3.5l8.5 6.2-3.2 10H6.7l-3.2-10z"/>',
    "view_options": '<path d="M4 7h9M18 7h2M4 17h2M11 17h9"/><circle cx="15.5" cy="7" r="2.4"/><circle cx="8.5" cy="17" r="2.4"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
}

_CACHE: dict[tuple[str, str, str, str, str], QIcon] = {}


def svg(name: str, color: str, accent: str) -> str:
    """The icon ``name`` as an SVG document in these colors."""
    return (_HEAD + ICONS[name] + "</svg>").format(c=color, a=accent)


def _pixmap(document: str, size: int) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(document.encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    return pixmap


def icon(name: str, color: str, accent: str, disabled: str, checked: str = "") -> QIcon:
    """The icon ``name`` at all the sizes of :data:`SIZES`, with its disabled version and, when
    ``checked`` is a color, the one of an action that is checked.
    """
    key = (name, color, accent, disabled, checked)
    cached = _CACHE.get(key)
    if cached is None:
        cached = QIcon()
        for size in SIZES:
            cached.addPixmap(_pixmap(svg(name, color, accent), size), QIcon.Mode.Normal)
            cached.addPixmap(_pixmap(svg(name, disabled, disabled), size), QIcon.Mode.Disabled)
            if checked:
                cached.addPixmap(
                    _pixmap(svg(name, checked, checked), size),
                    QIcon.Mode.Normal,
                    QIcon.State.On,
                )
        _CACHE[key] = cached
    return cached


def themed_icon(name: str, theme: Theme) -> QIcon:
    """The icon ``name`` in the colors of ``theme``, in one color as the concept drawings; in
    the main color when the action that carries it is checked: a menu shows an action that has
    an icon without the mark of a check, and this is then all it says of its state.
    """
    return icon(name, theme.text_soft, theme.text_soft, theme.disabled, theme.accent)


def muted_icon(name: str, theme: Theme) -> QIcon:
    """The icon ``name`` quieter: a row of a list, a toggle that is off."""
    return icon(name, theme.muted, theme.muted, theme.disabled)


def primary_icon(name: str, theme: Theme) -> QIcon:
    """The icon ``name`` for a primary button, drawn on the accent color."""
    return icon(name, theme.accent_text, theme.accent_text, theme.disabled)


def pixmap(name: str, color: str, size: int, ratio: float = 1.0) -> QPixmap:
    """The icon ``name`` in ``color`` as a picture of ``size`` device-independent pixels, for a
    screen of ``ratio`` pixels per point.
    """
    result = _pixmap(svg(name, color, color), max(1, round(size * ratio)))
    result.setDevicePixelRatio(ratio)
    return result
