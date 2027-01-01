"""``bdstyler-cli import-dvdstyler``. The conversion itself is tested in
``tests/core/test_dvdstyler_import.py``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler import cli
from bdstyler.core import media_import
from bdstyler.core.project_io import load_project, save_project
from bdstyler.models import FPS_25, AudioStreamInfo, MediaInfo, Project, VideoStreamInfo

Run = Callable[..., int]

#: A main menu with one button, which plays one video; its end comes back to the menu.
EXAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<dvdstyler format="4" name="Holidays" videoFormat="2" aspectRatio="2">
 <vmgm>
  <menus>
   <video format="pal" aspect="16:9"/>
   <pgc entry="title">
    <vob pause="inf">
     <menu videoFormat="PAL" aspectRatio="2">
      <svg width="720" height="405">
       <defs>
        <svg id="s_button01">
         <text x="50%" y="50%" style="font-size:26;fill:#ffffff">Beach</text>
        </svg>
       </defs>
       <g id="buttons">
        <use id="button01" x="90" y="200" width="160" height="40" xlink:href="#s_button01"/>
       </g>
      </svg>
      <button id="button01"><action tsi="0" pgci="1"/></button>
     </menu>
    </vob>
   </pgc>
  </menus>
 </vmgm>
 <titleset>
  <titles>
   <pgc>
    <vob file="beach.mp4" chapters="0:00,5:00"/>
    <post>call last menu;</post>
   </pgc>
  </titles>
 </titleset>
</dvdstyler>
"""


@pytest.fixture(autouse=True)
def fake_media(monkeypatch: pytest.MonkeyPatch) -> None:
    """ffprobe is not run: every video lasts 15 minutes."""

    def probe(path: Path) -> MediaInfo:
        return MediaInfo(
            path=path,
            duration_ms=900_000,
            video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=FPS_25),
            audio=[AudioStreamInfo(index=1, codec="ac3", language="und")],
        )

    monkeypatch.setattr(media_import, "probe_media", probe)


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "dvd"
    folder.mkdir()
    (folder / "beach.mp4").write_bytes(b"video")
    path = folder / "holidays.dvds"
    path.write_text(EXAMPLE, encoding="utf-8")
    return path


def test_it_writes_the_project(
    run_cli: Run, source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "holidays.bdstyler"

    assert run_cli("import-dvdstyler", source, "--out", target) == cli.SUCCESS

    project = load_project(target)
    assert project.name == "Holidays"
    assert [title.name for title in project.titles] == ["beach"]
    assert [chapter.time_ms for chapter in project.titles[0].chapters] == [0, 300_000]
    assert project.titles[0].source_path == source.parent / "beach.mp4"
    assert [button.label for button in project.menus[0].buttons()] == ["Beach"]
    out = capsys.readouterr().out
    assert "1 vidéo\n1 menu\n" in out
    assert "Remarque : Les boutons gardent leur texte" in out
    assert "expérimentale" in out
    assert out.endswith(f"Projet enregistré : {target}\n")


def test_the_result_as_json(
    run_cli: Run, source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "holidays.bdstyler"

    assert run_cli("import-dvdstyler", source, "--out", target, "--json") == cli.SUCCESS

    result = json.loads(capsys.readouterr().out)
    assert result["project"] == str(target) and result["source"] == str(source)
    assert result["titles"] == [{"name": "beach", "video": str(source.parent / "beach.mp4")}]
    assert result["menus"] == [load_project(target).menus[0].name]
    assert any("surlignage" in note for note in result["notes"])


def test_a_video_that_is_not_there_is_noted(
    run_cli: Run, source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (source.parent / "beach.mp4").unlink()
    target = tmp_path / "holidays.bdstyler"

    assert run_cli("import-dvdstyler", source, "--out", target) == cli.SUCCESS

    assert "Remarque : « beach » : vidéo introuvable" in capsys.readouterr().out
    assert load_project(target).titles[0].source_path == source.parent / "beach.mp4"


def test_a_project_is_replaced_only_on_request(
    run_cli: Run, source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "holidays.bdstyler"
    save_project(Project.new(), target)
    before = target.read_bytes()

    assert run_cli("import-dvdstyler", source, "--out", target) == cli.UNUSABLE
    assert "--overwrite" in capsys.readouterr().err
    assert target.read_bytes() == before
    assert run_cli("import-dvdstyler", source, "--out", target, "--overwrite") == cli.SUCCESS
    assert target.read_bytes() != before


@pytest.mark.parametrize("name", ["holidays.dvds", "notes.txt"])
def test_only_a_project_is_written(
    run_cli: Run, source: Path, tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / name
    target.write_text("kept", encoding="utf-8")

    code = run_cli("import-dvdstyler", source, "--out", target, "--overwrite")

    assert code == cli.UNUSABLE and target.read_text(encoding="utf-8") == "kept"
    assert ".bdstyler" in capsys.readouterr().err


@pytest.mark.parametrize(
    "content, said",
    [
        ("<!DOCTYPE dvdstyler><dvdstyler/>", "DOCTYPE"),
        ("<project/>", "n'est pas un projet DVDStyler"),
        ("<dvdstyler", "XML invalide"),
        (None, "illisible"),
    ],
)
def test_a_file_that_cannot_be_read(
    run_cli: Run,
    tmp_path: Path,
    content: str | None,
    said: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "wrong.dvds"
    if content is not None:
        source.write_text(content, encoding="utf-8")
    target = tmp_path / "out.bdstyler"

    assert run_cli("import-dvdstyler", source, "--out", target) == cli.UNUSABLE

    error = capsys.readouterr().err
    assert str(source) in error and said in error
    assert not target.exists()


def test_nothing_to_import(
    run_cli: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "empty.dvds"
    source.write_text('<dvdstyler format="4"><vmgm/></dvdstyler>', encoding="utf-8")
    target = tmp_path / "out.bdstyler"

    assert run_cli("import-dvdstyler", source, "--out", target) == cli.PROBLEMS

    assert capsys.readouterr().out.startswith("Rien à importer")
    assert not target.exists()
