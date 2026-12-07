"""The modern interface of BDStyler, in the manner of office suites.

A ribbon with tabs replaces the menu bar and the toolbars; a "File" view gathers what is done
with whole projects (new, recent, save, compile); a pane of thumbnails lists the menus and the
videos; a format pane holds the properties; the status bar gets view buttons and a zoom slider.

:class:`~bdstyler.gui.modern.window.ModernWindow` derives from the legacy
:class:`~bdstyler.gui.main_window.MainWindow`: it changes what surrounds the editor, never what
the editor does. The parts:

* ``theme`` — colors and style sheet, light and dark, around the main color chosen;
* ``accent`` — the choice of that color;
* ``motion`` — whether the system wants animations;
* ``icons`` — the icons, drawn from SVG paths (no image file);
* ``ribbon`` — tabs, groups and buttons, which collapse when the window narrows;
* ``header`` — the strip above the ribbon: quick access, document name, command search;
* ``navigation`` — the pane of the menus (thumbnails) and of the videos;
* ``format_pane`` — the pane of the properties and of the title;
* ``status`` — the view buttons and the zoom of the status bar;
* ``backstage`` — the "File" view;
* ``window`` — the window that assembles them.
"""
