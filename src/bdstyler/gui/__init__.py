"""PySide6 graphical interface.

Layout:

* ``app``            — entry point (``QApplication`` + main window, or ``--self-test``).
* ``self_test``      — headless self-test of the application (judged by ``tools/build_app.py``).
* ``main_window``    — the one window, built from ``shell``; ``actions`` holds its commands.
* ``shell/``         — the parts of the window: title bar, toolbar, side panel, inspector,
  status bar and File view (projects and templates).
* ``design/``        — the design system: tokens, style sheet, icons, shared widgets.
* ``document``       — :class:`ProjectDocument`: model + undo stack + signals.
* ``commands``       — ``QUndoCommand`` commands (every change goes through them).
* ``operations``     — high-level editing operations (add, duplicate, align…).
* ``painting``       — painters of the elements, shared by the editor and the future rasterization.
* ``menu_editor/``   — WYSIWYG editor: scene, view, graphics items, handles.
* ``properties_panel`` / ``title_panel`` / ``layers_panel`` — the pages of the inspector and
  the list of layers.
* ``frame_loader``   — the pictures of a title, extracted one at a time off the interface thread.
* ``frame_preview`` / ``chapter_slider`` — the picture of a title at an instant, and its slider.
* ``frame_picker``   — the dialog that chooses a button's thumbnail instant on that picture.
* ``burn_dialog``    — the "Burn the disc" dialog: the drive, the options, the copies, the check of
  a disc; ``burn_workers`` holds its threads (the burn, the check, the look at the drive) and
  ``burn_series`` the count of the copies (no Qt); the burning itself is :mod:`bdstyler.burn`'s.
  ``compile_dialog`` compiles the disc and hands it to that dialog.

Dependency rule: the models (:mod:`bdstyler.models`) do not know Qt; only the modules of this
package import PySide6.
"""
