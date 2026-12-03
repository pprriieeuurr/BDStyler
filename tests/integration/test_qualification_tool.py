"""L'outil de qualification, lancé pour de bon en version courte (lent : ``--run-slow``).

Version courte (titres de 40 s et 20 s, encodage conforme) : tout l'outil passe — médias d'essai,
projet, compilation, image ISO, contrôles logiciels hors libbluray (titres < 180 s), fiche de test.
Lancé dans un processus à part, comme par le mainteneur, avec la plateforme Qt « offscreen » des
tests : l'outil doit alors charger lui-même une police.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "make_qualification_disc.py"

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.slow,
    pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg requis"),
]


def test_the_quick_disc_is_built_checked_and_documented(tmp_path: Path) -> None:
    out = tmp_path / "essai"
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200,
        check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RÉSULTAT : tout passe" in done.stdout
    assert (out / "BDSTYLER_ESSAI.iso").is_file() and (out / "essai.bdstyler").is_file()
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "| SHA-256 |" in sheet and "## Grille de vérification" in sheet
    assert "✗" not in sheet.split("## Platine")[0]  # aucun contrôle logiciel en échec


def test_a_folder_that_is_not_empty_is_refused(tmp_path: Path) -> None:
    (tmp_path / "deja-la.txt").write_text("x", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--out", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
        check=False,
    )  # fmt: skip
    assert done.returncode == 2 and "n'est pas vide" in done.stderr
    assert [p.name for p in tmp_path.iterdir()] == ["deja-la.txt"]
