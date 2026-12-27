"""Erasing files and folders marked "read-only" (``bdstyler.files``).

``ReadOnly`` (conftest) marks them the way some Windows profiles mark every folder of
Documents; on POSIX, it takes their write permission away.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
import threading
import time
from pathlib import Path

import pytest

from bdstyler import files
from bdstyler.files import folder_found, remove_all, remove_empty_folder, remove_path, remove_tree


def a_disc(root: Path) -> Path:
    """A small tree, like the one a compilation leaves: folders within folders, and files."""
    (root / "BDMV" / "STREAM").mkdir(parents=True)
    (root / "BDMV" / "BACKUP").mkdir()
    (root / "BDMV" / "STREAM" / "00001.m2ts").write_bytes(b"\0" * 192)
    (root / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
    return root


def writable(path: Path) -> bool:
    return bool(os.stat(path).st_mode & stat.S_IWRITE)


class TestRemoveTree:
    def test_read_only_folders_and_files_are_erased(self, tmp_path: Path, read_only) -> None:
        disc = a_disc(tmp_path / "disque")
        read_only.tree(disc)
        if read_only.effective:  # what BDStyler did before: the folders stayed, without a word
            shutil.rmtree(disc, ignore_errors=True)
            assert disc.exists()
        remove_tree(disc)
        assert not disc.exists()

    def test_nothing_happens_without_the_folder(self, tmp_path: Path) -> None:
        remove_tree(tmp_path / "absent")
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows refuses to erase an open file")
    def test_what_cannot_be_erased_is_an_error(self, tmp_path: Path) -> None:
        disc = a_disc(tmp_path / "disque")
        clip = disc / "BDMV" / "STREAM" / "00001.m2ts"
        with clip.open("rb"), pytest.raises(PermissionError):
            remove_tree(disc)
        assert clip.exists()
        remove_tree(disc)  # once closed, nothing stops it any more
        assert not disc.exists()

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows 'read-only' attribute")
    def test_the_folder_around_the_tree_keeps_its_mark_windows(
        self, tmp_path: Path, read_only
    ) -> None:
        parent = tmp_path / "Vidéos"  # a folder of the user: its mark is none of our business
        disc = a_disc(parent / "DEMO")
        read_only(parent)
        remove_tree(disc)
        assert not disc.exists() and not writable(parent)

    @pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
    def test_the_folder_around_the_tree_keeps_its_permissions_posix(
        self, tmp_path: Path, read_only
    ) -> None:
        if not read_only.effective:
            pytest.skip("root ignores the permissions")
        parent = tmp_path / "Vidéos"
        disc = a_disc(parent / "DEMO")
        read_only(parent)
        try:
            with pytest.raises(PermissionError):  # only that folder's write permission allows it
                remove_tree(disc)
            assert disc.exists() and stat.S_IMODE(os.stat(parent).st_mode) == 0o555
        finally:
            os.chmod(parent, 0o755)


class TestRemovePath:
    def test_a_read_only_file(self, tmp_path: Path, read_only) -> None:
        image = tmp_path / "DEMO.iso"
        image.write_bytes(b"\0" * 2048)
        read_only(image)
        remove_path(image)
        assert not image.exists()

    def test_a_folder_with_everything_in_it(self, tmp_path: Path, read_only) -> None:
        disc = a_disc(tmp_path / "disque")
        read_only.tree(disc / "BDMV")  # not "disque": the folder around has its own tests
        remove_path(disc / "BDMV")
        assert list(disc.iterdir()) == []

    def test_nothing_happens_without_the_path(self, tmp_path: Path) -> None:
        remove_path(tmp_path / "absent.iso")


class TestRemoveEmptyFolder:
    def test_an_empty_read_only_folder_is_erased(self, tmp_path: Path, read_only) -> None:
        folder = tmp_path / "DEMO"
        folder.mkdir()
        read_only(folder)
        remove_empty_folder(folder)
        assert not folder.exists()

    def test_a_folder_that_is_not_empty_is_refused_and_kept(self, tmp_path: Path) -> None:
        disc = a_disc(tmp_path / "disque")
        with pytest.raises(OSError):
            remove_empty_folder(disc)
        assert (disc / "BDMV" / "index.bdmv").is_file()

    def test_nothing_happens_without_the_folder(self, tmp_path: Path) -> None:
        remove_empty_folder(tmp_path / "absent")


class TestRemoveAll:
    def test_what_stays_is_returned(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        disc = a_disc(tmp_path / "disque")
        (disc / "CERTIFICATE").mkdir()
        real = files.remove_path

        def remove_path(path: Path) -> None:
            if path.name == "BDMV":
                raise PermissionError(13, "fichier ouvert", str(path))
            real(path)

        monkeypatch.setattr(files, "remove_path", remove_path)
        left = remove_all([disc / "BDMV", disc / "CERTIFICATE", disc / "absent"])
        assert left == [disc / "BDMV"]
        assert not (disc / "CERTIFICATE").exists()


def test_a_folder_that_answers_is_found(tmp_path: Path) -> None:
    assert folder_found(tmp_path)
    assert not folder_found(tmp_path / "gone")
    (tmp_path / "file").write_bytes(b"x")
    assert not folder_found(tmp_path / "file")


def test_a_folder_that_does_not_answer_is_not_waited_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A share of a computer that is off: Windows can hold its answer for tens of seconds."""
    answer = threading.Event()
    monkeypatch.setattr(Path, "is_dir", lambda _path: answer.wait(30) or True)
    began = time.monotonic()
    assert not folder_found(tmp_path, timeout=0.05)
    assert time.monotonic() - began < 5
    answer.set()
