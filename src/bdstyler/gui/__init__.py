"""Interface graphique PySide6.

Organisation :

* ``app``            — point d'entrée (``QApplication`` + fenêtre principale, ou ``--self-test``).
* ``self_test``      — auto-test de l'application, sans affichage (jugé par ``tools/build_app.py``).
* ``main_window``    — fenêtre principale : onglets de menus, docks, actions, barre d'état.
* ``document``       — :class:`ProjectDocument` : modèle + pile d'annulation + signaux.
* ``commands``       — commandes ``QUndoCommand`` (toute modification passe par elles).
* ``operations``     — opérations d'édition de haut niveau (ajouter, dupliquer, aligner…).
* ``painting``       — peintres des éléments, partagés par l'éditeur et la future rasterisation.
* ``menu_editor/``   — éditeur WYSIWYG : scène, vue, éléments graphiques, poignées.
* ``properties_panel`` / ``project_tree`` — panneaux latéraux.

Règle de dépendance : les modèles (:mod:`bdstyler.models`) ne connaissent pas Qt ; seuls les
modules de ce paquet importent PySide6.
"""
