"""Point d'entrée de l'application graphique."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from bdstyler import __version__, i18n
from bdstyler.core.settings import SettingsStore

from .icon import app_icon
from .main_window import MainWindow
from .qt_utils import qt_translator
from .self_test import run_self_test

#: ``BDStyler --self-test [RAPPORT.json]`` : vérifie l'application sans l'afficher (self_test.py).
SELF_TEST_OPTION = "--self-test"


def create_application(argv: Sequence[str] | None = None) -> QApplication:
    """Crée (ou récupère) la ``QApplication`` avec l'identité et le style de BDStyler."""
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing
    app = QApplication(list(sys.argv if argv is None else argv))
    app.setApplicationName("BDStyler")
    app.setOrganizationName("BDStyler")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")  # rendu identique sur Windows, macOS et Linux
    app.setWindowIcon(app_icon())
    return app


def install_language(
    app: QCoreApplication, preferred: str | None, system_languages: Sequence[str] | None = None
) -> str:
    """Installe la langue de l'interface et la rend : celle des Préférences (``preferred``),
    sinon celle du système (:func:`bdstyler.i18n.choose_language`).

    Avant de créer les fenêtres : leurs textes sont traduits à la construction.
    """
    system = QLocale.system().uiLanguages() if system_languages is None else system_languages
    language = i18n.install(i18n.choose_language(preferred, system))
    install_qt_translations(app, language)
    return language


def install_qt_translations(app: QCoreApplication, language: str) -> QTranslator | None:
    """Boutons et boîtes standard de Qt (« Annuler », « Enregistrer »…) dans la langue de BDStyler.

    Les traductions viennent de PySide6 (``qtbase_fr.qm``…) ; absentes, Qt reste en anglais.
    """
    translator = qt_translator(language, parent=app)
    if translator is not None:
        app.installTranslator(translator)
    return translator


def self_test_target(args: Sequence[str]) -> tuple[bool, Path | None]:
    """``--self-test`` demandé ? et le fichier de rapport qui le suit éventuellement."""
    if SELF_TEST_OPTION not in args[1:]:
        return False, None
    following = list(args[args.index(SELF_TEST_OPTION) + 1 :])
    if following and not following[0].startswith("-"):
        return True, Path(following[0])
    return True, None


def main(argv: Sequence[str] | None = None) -> int:
    """Lance BDStyler ; un argument optionnel désigne un projet ``.bdstyler`` à ouvrir."""
    args = list(sys.argv if argv is None else argv)
    wanted, report = self_test_target(args)
    if wanted:
        return run_self_test(create_application(args[:1]), report)
    app = create_application(args)
    settings = SettingsStore.default()  # projets récents, dossier de ffmpeg, langue
    settings.apply()
    install_language(app, settings.settings.language)
    window = MainWindow(settings=settings)
    paths = [arg for arg in args[1:] if not arg.startswith("-")]
    if paths:
        window.open_project_path(Path(paths[0]))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
