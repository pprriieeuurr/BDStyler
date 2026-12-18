"""``compile``: what the writer says of a forced copy whose video started on an I picture that is
not an IDR picture (issue #33) is printed with the other notes of the writer, as a warning.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import cli
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.tasks import CancelCheck, ProgressCallback

from .disc_support import Writer

NOTE = (
    "« Film » : la vidéo commençait par une image I qui n'est pas une image IDR ; elle en est "
    "devenue une, sans ré-encodage (2 images retirées, numéros des images refaits jusqu'à la "
    "prochaine image IDR, à 2.0 s) ; pas essayé sur une platine."
)


@dataclasses.dataclass
class Noting(Writer):
    """The pretend writer, that says what the real one says of such a copy."""

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        done = super().write(plan, assets_dir, out_dir, options=options)
        return dataclasses.replace(done, warnings=(NOTE,))


def test_the_note_is_printed_as_a_warning_of_the_compilation(
    qapp: QApplication,  # the menus are drawn by Qt: the application of the session has a font
    monkeypatch: pytest.MonkeyPatch,
    project_file: Path,
    tmp_path: Path,
    run_cli: Callable[..., int],
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "default_writer", lambda: Noting())
    monkeypatch.setattr(cli, "default_iso_backend", lambda: None)
    assert run_cli("compile", project_file, "--out", tmp_path / "DISQUE") == cli.SUCCESS
    lines = capsys.readouterr().out.splitlines()
    assert f"Avertissement : {NOTE}" in lines
