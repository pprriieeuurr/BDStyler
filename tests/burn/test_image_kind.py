"""Which disc an image holds (``bdstyler.burn.image_kind``): read from the images that
``udfkit`` writes, as the discs of BDStyler are, and from a disc folder."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.burn.image_kind import disc_family, disc_mismatch, disc_version, image_family


def disc_folder(root: Path, version: str, *, name: str = "index.bdmv") -> Path:
    """A disc folder with an index of ``version``, a film and many clips to fill a directory."""
    bdmv = root / "BDMV"
    (bdmv / "STREAM").mkdir(parents=True)
    (bdmv / name).write_bytes(b"INDX" + version.encode("ascii") + bytes(3000))
    (bdmv / "STREAM" / "00000.m2ts").write_bytes(b"G" * 6144)
    (bdmv / "CLIPINF").mkdir()
    for number in range(80):  # the identifiers of a directory longer than a sector
        (bdmv / "CLIPINF" / f"{number:05d}.clpi").write_bytes(b"HDMV0200")
    return root


def image_of(folder: Path, out: Path) -> Path:
    udfkit = pytest.importorskip("udfkit.bluray")
    udfkit.write_image(str(folder), str(out), "ESSAI")
    return out


@pytest.mark.parametrize("version", ["0100", "0200", "0300"])
def test_the_version_is_read_in_the_image_and_in_the_folder(tmp_path: Path, version: str) -> None:
    folder = disc_folder(tmp_path / "disc", version)
    assert disc_version(folder) == version
    assert disc_version(image_of(folder, tmp_path / "disc.iso")) == version


def test_the_short_name_of_the_camcorders_is_known(tmp_path: Path) -> None:
    folder = disc_folder(tmp_path / "disc", "0100", name="INDEX.BDM")
    assert disc_version(image_of(folder, tmp_path / "disc.iso")) == "0100"


@pytest.mark.parametrize(
    "data",
    [b"", bytes(1 << 20), b"not an image" * 100_000],
    ids=["empty", "zeros", "something else"],
)
def test_what_is_no_udf_image_gives_no_answer(tmp_path: Path, data: bytes) -> None:
    path = tmp_path / "other.iso"
    path.write_bytes(data)
    assert disc_version(path) is None


def test_an_image_cut_short_gives_no_answer(tmp_path: Path) -> None:
    whole = image_of(disc_folder(tmp_path / "disc", "0200"), tmp_path / "disc.iso")
    cut = tmp_path / "cut.iso"
    cut.write_bytes(whole.read_bytes()[: 257 * 2048])  # the anchor, not the files
    assert disc_version(cut) is None


def test_a_folder_without_an_index_gives_no_answer(tmp_path: Path) -> None:
    (tmp_path / "BDMV").mkdir()
    assert disc_version(tmp_path) is None


@pytest.mark.parametrize(
    ("version", "kind", "said"),
    [
        ("0200", "DVD+R", "AVCHD"),
        ("0300", "DVD-RW", "AVCHD"),
        ("0100", "BD-R", "BD-25"),
        ("0100", "BD-RE", "BD-25"),
        ("0100", "DVD+R", ""),
        ("0200", "BD-R", ""),
        (None, "DVD+R", ""),
        (None, "BD-R", ""),
        ("0200", "", ""),  # a closed disc, whatever it was
        ("0100", "CD-R", ""),
    ],
)
def test_a_disc_of_the_other_family_is_said(version: str | None, kind: str, said: str) -> None:
    sentence = disc_mismatch(version, kind)
    assert bool(sentence) is bool(said)
    if said:
        assert kind in sentence and said in sentence


def test_the_families_of_the_images_and_of_the_discs() -> None:
    assert [image_family(v) for v in ("0100", "0200", "0300", None, "0240")] == [
        "DVD",
        "Blu-ray",
        "Blu-ray",
        "",
        "",
    ]
    assert [disc_family(k) for k in ("DVD+R", "DVD-RW", "BD-R", "BD-RE", "CD-R", "")] == [
        "DVD",
        "DVD",
        "Blu-ray",
        "Blu-ray",
        "",
        "",
    ]


def test_a_damaged_image_gives_no_answer(tmp_path: Path) -> None:
    """Any byte of the structures may be wrong: the burn goes on without an answer."""
    whole = image_of(disc_folder(tmp_path / "disc", "0200"), tmp_path / "disc.iso")
    data = whole.read_bytes()
    damaged = tmp_path / "damaged.iso"
    for sector in (32, 33, 34, 35, 256, 257, 289, 290, 291):  # volume and file structures
        for offset in (0, 16, 22, 34, 188, 248, 264, 268, 440, 446, 478):
            copy = bytearray(data)
            at = sector * 2048 + offset
            copy[at : at + 4] = b"\xff\xff\xff\xff"
            damaged.write_bytes(bytes(copy))
            assert disc_version(damaged) in ("0200", None), (sector, offset)
