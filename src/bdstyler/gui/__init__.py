"""PySide6 graphical interface.

Layout:

* ``app``            — entry point (``QApplication`` + main window, or ``--self-test``).
* ``self_test``      — headless self-test of the application (judged by ``tools/build_app.py``).
* ``main_window``    — main window: menu tabs, docks, actions, status bar.
* ``document``       — :class:`ProjectDocument`: model + undo stack + signals.
* ``commands``       — ``QUndoCommand`` commands (every change goes through them).
* ``operations``     — high-level editing operations (add, duplicate, align…).
* ``painting``       — painters of the elements, shared by the editor and the future rasterization.
* ``menu_editor/``   — WYSIWYG editor: scene, view, graphics items, handles.
* ``properties_panel`` / ``project_tree`` — side panels.

Dependency rule: the models (:mod:`bdstyler.models`) do not know Qt; only the modules of this
package import PySide6.
"""
