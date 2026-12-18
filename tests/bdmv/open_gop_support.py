"""What the tests of a copied video whose key pictures are not all IDR pictures (an open GOP, as
x264 writes one with ``open-gop``) have in common, with the simulated kit (``fake_kit``): the plan
of a film to copy, the videos that its copies carry, the notes that the writer makes of them.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan

from .copy_support import GOP, write_clip
from .writer_support import Prepared, copied_video, media, option

#: The pictures of a film of 4 s whose key pictures are a second (1.001 s) apart: an IDR picture,
#: then the first pictures of open GOPs as x264 writes them into a Matroska or MP4 file (no
#: parameter sets, ``R``), and as a decoder needs them once the sets are repeated (``O``).
BARE = GOP + "R" + GOP[1:] + "R" + GOP[1:] + "R" + GOP[1:]
REPEATED = GOP + "O" + GOP[1:] + "O" + GOP[1:] + "O" + GOP[1:]

MOVED = (
    "« Film » : vidéo copiée sans ré-encodage ; ses chapitres ont été déplacés de 0.098 s au plus, "
    "sur ses images clés."
)
OPEN = (
    "« Film » : 1 chapitre est sur une image I qui n'est pas une image IDR (GOP ouvert) ; pas "
    "essayé sur une platine."
)
REPEATED_NOTE = (
    "« Film » : la vidéo a été copiée une seconde fois, avec les jeux de paramètres (SPS, PPS) "
    "répétés à ses images clés, pour que ses chapitres aient chacun la leur ; pas essayé sur une "
    "platine."
)


@pytest.fixture
def copying(
    fake_kit: SimpleNamespace, prepared: Prepared, avc: SimpleNamespace, tmp_path: Path
) -> DiscPlan:
    """The plan, its movie (4 s, chapters at 0 and 2.1 s) to be copied. The copy that ffmpeg makes
    has the parameter sets at its first key picture only, and the one that it makes with them
    repeated has them at every one."""
    fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=4.0)
    fake_kit.copied_video = copied_video(avc, tmp_path, open_gop=True)
    fake_kit.repeated_video = copied_video(
        avc, tmp_path, open_gop=True, repeat_headers=True, name="repeated.m2ts"
    )
    film, bonus = prepared.plan.titles
    film = dataclasses.replace(film, copy_video=True, chapters=(0.0, 2.1))
    return dataclasses.replace(prepared.plan, titles=(film, bonus))


def write(plan: DiscPlan, prepared: Prepared, **kwargs: Any) -> Any:
    return BdmvkitWriter().write(plan, prepared.assets, prepared.out, **kwargs)


def with_chapters(plan: DiscPlan, *chapters: float) -> DiscPlan:
    film, bonus = plan.titles
    return dataclasses.replace(plan, titles=(dataclasses.replace(film, chapters=chapters), bonus))


def forced(plan: DiscPlan) -> DiscPlan:
    """``plan`` with the copy of its first movie forced (``Title.copy_unchecked``)."""
    film, bonus = plan.titles
    return dataclasses.replace(plan, titles=(dataclasses.replace(film, copy_unchecked=True), bonus))


def stream(avc: SimpleNamespace, folder: Path, letters: str, **options: Any) -> bytes:
    """The video that a copy carries: the pictures of ``letters`` (:func:`write_clip`)."""
    return write_clip(avc, folder / "stream.m2ts", letters, **options).read_bytes()


def commands(fake_kit: SimpleNamespace) -> list[list[str]]:
    return [call["command"] for call in fake_kit.encodes]


def kinds(fake_kit: SimpleNamespace) -> list[str]:
    """What each run of ffmpeg did: ``copy``, ``repeat`` (a copy made with the parameter sets
    repeated), ``x264``."""
    return [
        "repeat" if "-bsf:v" in command else option(command, "-c:v")
        for command in commands(fake_kit)
    ]
