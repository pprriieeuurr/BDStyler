"""AVCHD discs (EXPERIMENTAL): the high definition that a DVD carries, for Blu-ray players.

A disc of :attr:`~bdstyler.models.DiscType.DVD5` or ``DVD9`` is written as a Blu-ray disc is,
then differs from it in what this module holds. Nothing of it has been tried on a player.

* **Rates.** The transport stream carries at most 18 Mbit/s on a DVD (:data:`AVCHD_TS_BPS`), so
  the pictures of the movies and of the menus peak at 16 Mbit/s at most
  (:data:`AVCHD_VIDEO_BPS`, less beside a heavy sound), with a buffer of 14 Mbit
  (:data:`AVCHD_VBV_BITS`). The writer asks for it for the movies; :func:`menu_rates` holds
  ``bdmvkit`` to it while it encodes the menus. These bound the encoding over its buffer, not
  each instant: the arrival times of the packets are those of a Blu-ray disc
  (:mod:`bdstyler.bdmv.ats`), and a video copied keeps its own buffer. The clip of a pop-up menu
  arrives slower (:data:`POPUP_STEP`).
* **Sound.** AC-3 or LPCM, the sounds that the format names: a DTS track is converted
  (:func:`~bdstyler.bdmv.plan.audio_decision`), LPCM is written at 48 kHz.
* **Navigation files.** :func:`finish` gives ``index.bdmv``, ``MovieObject.bdmv``, the PlayLists
  and the clip information files, their copies of ``BACKUP`` included, the version ``0100`` of
  AVCHD instead of the ``0200`` of a Blu-ray, and adds to ``index.bdmv`` the extension data that
  AVCHD discs carry (:func:`index_extension`). It leaves out the folders that only a Blu-ray has
  (``BDJO``, ``JAR``, ``META``), as long as they are empty.

The names stay those of a Blu-ray (``index.bdmv``, ``00001.m2ts``): the short ones of camcorders
(``INDEX.BDM``, ``00001.MTS``) belong to memory cards.

The layout of the extension data and the values written in it come from the template that tsMuxeR
writes for its AVCHD discs (``bdIndexData`` in ``blurayHelper.cpp``, Apache License 2.0); its
fields are named after MediaInfo's parser of the same data (``File_Bdmv.cpp``). Only the name of
the PlayList that it lists is the disc's own.

No Qt and no ``bdmvkit`` at import: :func:`menu_rates` takes the modules that it changes.
"""

from __future__ import annotations

import struct
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from bdstyler.i18n import tr
from bdstyler.models import DiscType

__all__ = [
    "AVCHD_EXPERIMENTAL",
    "AVCHD_LPCM_RATE",
    "AVCHD_TS_BPS",
    "AVCHD_VBV_BITS",
    "AVCHD_VIDEO_BPS",
    "POPUP_STEP",
    "AvchdError",
    "avchd_note",
    "finish",
    "index_extension",
    "menu_rates",
]

#: The most that the transport stream of an AVCHD disc carries on a DVD, in bit/s.
AVCHD_TS_BPS = 18_000_000
#: The peak rate of a picture on a DVD, when the sound leaves the transport stream room for it:
#: what remains of 18 Mbit/s for an AC-3 5.1, its subtitles and the packets' own share.
AVCHD_VIDEO_BPS = 16_000_000
#: The buffer of that peak: about 0.9 s of it, as AVCHD encoders usually keep, and never more
#: than the peak itself.
AVCHD_VBV_BITS = 14_000_000
#: The highest sampling rate of an LPCM track written on an AVCHD disc.
AVCHD_LPCM_RATE = 48_000
#: Ticks of 27 MHz between two packets of the clip of a pop-up menu: 16.2 Mbit/s of arrival (a
#: Blu-ray takes it at 40.6, see :mod:`bdstyler.bdmv.popup_clip`).
POPUP_STEP = 2500

#: The code of the warning about an AVCHD disc (``Issue.code``).
AVCHD_EXPERIMENTAL = "disc.avchd_experimental"

#: The version of the navigation files of an AVCHD disc; bdmvkit writes a Blu-ray's ``0200``.
_VERSION = b"0100"
_BLURAY_VERSION = b"0200"
#: The folders of a disc that an AVCHD one does not have, when empty.
_BLURAY_FOLDERS = ("BDMV/BDJO", "BDMV/JAR", "BDMV/META", "BDMV/BACKUP/BDJO", "BDMV/BACKUP/JAR")
#: The folders that both have, made if missing.
_FOLDERS = ("BDMV/AUXDATA", "CERTIFICATE/BACKUP")
_MODULE_LOCK = threading.Lock()


class AvchdError(ValueError):
    """A folder of a disc that cannot be made an AVCHD disc."""


def avchd_note(disc_type: DiscType) -> tuple[str, str] | None:
    """The warning (code, text) about a disc of ``disc_type``; ``None`` for a Blu-ray."""
    if not disc_type.avchd:
        return None
    return AVCHD_EXPERIMENTAL, tr(
        "Disque AVCHD sur {disc} : expérimental, jamais essayé sur une platine. Il faut un "
        "lecteur de Blu-ray qui lit l'AVCHD (un lecteur de DVD ne le lira pas). La vidéo est "
        "limitée à 16 Mbit/s et le son à l'AC-3 ou au LPCM."
    ).format(disc=disc_type.label)


@contextmanager
def menu_rates(encode: Any, formats: Any) -> Iterator[None]:
    """While in this context, the clips that bdmvkit encodes itself (the menus, in 1080 and in
    720) peak at what an AVCHD disc takes: ``encode`` and ``formats`` are its modules, whose
    peak rate and buffer it reads when it builds each ffmpeg command. One disc at a time.
    """
    limits = {"MAX_VIDEO_BPS": AVCHD_VIDEO_BPS, "VBV_BUFFER": AVCHD_VBV_BITS}
    with _MODULE_LOCK:
        saved = [(module, name, getattr(module, name)) for module in (encode, formats)
                 for name in limits]  # fmt: skip
        try:
            for module, name, _ in saved:
                setattr(module, name, limits[name])
            yield
        finally:
            for module, name, value in saved:
                setattr(module, name, value)


def index_extension(playlist: int) -> bytes:
    """The extension data of the ``index.bdmv`` of an AVCHD disc (408 bytes): one block, ID
    ``0x1000``/``0x0100``, that holds "IDEX", what AVCHD calls ``UIAppInfoAVCHD`` (a maker, a
    date of recording, a name) and its table of PlayLists, which lists ``playlist``.
    """
    maker = b"TR 0.0.1.8"
    application = struct.pack(
        ">HH32sHHB7sBBB255sI",
        0x1013,  # maker_ID
        0x0001,  # maker_model_code
        maker,  # maker_private_area
        0x0006,  # flags: the write protect flag (the lowest bit) is not set
        0xFFFF,  # ref_to_menu_thumbnail_index: none
        0x42,  # time_zone
        bytes.fromhex("20070808005453"),  # record_time_and_date, BCD: 2007-08-08 00:54:53
        0,
        0x90,  # AVCHD_character_set
        len(maker),
        maker,  # AVCHD_name
        0,  # no additional data
    )
    playlists = struct.pack(
        ">IIIHI5sB4x", 24, 2, 0, 2, 1, f"{playlist:05d}".encode("ascii"), 1
    )  # the table of PlayLists: its length, then what it holds
    info = struct.pack(">I", len(application)) + application
    head = 4 + 12 + 24  # "IDEX", two start addresses after a reserved word, 24 reserved bytes
    block = b"IDEX" + struct.pack(">III24x", 0, head + len(info), 0) + info + playlists
    entry = struct.pack(">HHII", 0x1000, 0x0100, 24, len(block))
    header = struct.pack(">II3xB", 8 + len(entry) + len(block), 24, 1)  # 24: where the block is
    return header + entry + block + bytes(2)


def finish(disc_dir: Path, playlist: int) -> None:
    """Makes the folder of a disc (``disc_dir``, which holds ``BDMV``) an AVCHD disc: versions
    ``0100``, the extension data of ``index.bdmv`` (listing ``playlist``, that of the first
    movie), the folders of the format. Doing it again changes nothing.

    Raises :class:`AvchdError` for a file that is not what bdmvkit writes, :class:`OSError` for
    one that cannot be read or written.
    """
    bdmv = disc_dir / "BDMV"
    for copy in (bdmv, bdmv / "BACKUP"):
        _set_version(copy / "index.bdmv", b"INDX")
        _set_version(copy / "MovieObject.bdmv", b"MOBJ")
        for path in sorted((copy / "PLAYLIST").glob("*.mpls")):
            _set_version(path, b"MPLS")
        for path in sorted((copy / "CLIPINF").glob("*.clpi")):
            _set_version(path, b"HDMV")
        _add_extension(copy / "index.bdmv", playlist)
    for folder in _FOLDERS:
        (disc_dir / folder).mkdir(parents=True, exist_ok=True)
    for folder in _BLURAY_FOLDERS:
        path = disc_dir / folder
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def _set_version(path: Path, magic: bytes) -> None:
    data = path.read_bytes()
    if data[:4] != magic or data[4:8] not in (_BLURAY_VERSION, _VERSION):
        raise AvchdError(
            tr("{name} n'est pas un fichier de navigation attendu").format(name=path.name)
        )
    if data[4:8] != _VERSION:
        path.write_bytes(magic + _VERSION + data[8:])


def _add_extension(path: Path, playlist: int) -> None:
    """Appends the extension data to the ``index.bdmv`` of ``path``, which ends with its
    Indexes, and notes where it starts (the header's ``extension_data_start_address``).
    """
    data = path.read_bytes()
    added = index_extension(playlist)
    indexes, start = struct.unpack_from(">II", data, 8)
    if start and data[start:] == added:
        return  # already there: finish() changes nothing the second time
    if start or indexes + 4 + int.from_bytes(data[indexes : indexes + 4], "big") != len(data):
        raise AvchdError(
            tr("{name} n'est pas un fichier de navigation attendu").format(name=path.name)
        )
    path.write_bytes(data[:12] + struct.pack(">I", len(data)) + data[16:] + added)
