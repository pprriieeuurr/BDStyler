"""What several modules of the integration tests need of a real disc: it is compiled once."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from .popup_disc_support import PopupDisc

# The discs with pop-up menus that the tests read back (``test_popup_disc.py``) and play
# (``test_popup_libbluray.py``): neither changes their files. The imports are in the fixtures:
# they need Qt and bdmvkit, which not every module of this folder does.


@pytest.fixture(scope="session")
def popup_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> PopupDisc:
    """The disc of ``popup_disc_support.disc_of_three_movies``."""
    from .popup_disc_support import disc_of_three_movies, write_disc

    root = tmp_path_factory.mktemp("popup")
    return write_disc(disc_of_three_movies(root), root / "disc")


@pytest.fixture(scope="session")
def popup_disc_720(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> PopupDisc:
    """The disc of ``popup_disc_support.disc_of_one_movie``, in 720p at 59.94."""
    from bdstyler.models import FPS_59_94, VideoFormat

    from .popup_disc_support import disc_of_one_movie, write_disc

    root = tmp_path_factory.mktemp("popup-720")
    return write_disc(disc_of_one_movie(root, VideoFormat.HD_720, FPS_59_94), root / "disc")


@pytest.fixture(scope="session")
def resume_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> PopupDisc:
    """The disc of ``resume_disc_support.disc_that_resumes``."""
    from .resume_disc_support import disc_that_resumes

    return disc_that_resumes(tmp_path_factory.mktemp("resume"))


@pytest.fixture(scope="session")
def copied_popup_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> PopupDisc:
    """The disc of ``popup_disc_support.write_disc_of_a_copied_movie``."""
    from .popup_disc_support import write_disc_of_a_copied_movie

    return write_disc_of_a_copied_movie(tmp_path_factory.mktemp("popup-copy"))
