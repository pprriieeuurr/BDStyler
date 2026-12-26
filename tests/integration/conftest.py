"""What several tests of the integration tests need of a real disc: it is compiled once."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from .menu_disc_support import MenuDisc


@pytest.fixture(scope="session")
def menu_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> MenuDisc:
    """The disc of ``menu_disc_support.disc_of_three_movies``. The imports are in the fixture:
    they need Qt and bdmvkit, which not every module of this folder does.
    """
    from .menu_disc_support import disc_of_three_movies, write_disc

    root = tmp_path_factory.mktemp("players")
    return write_disc(disc_of_three_movies(root), root / "disc")
