"""The program tables (PAT, PMT) of the clips of a disc: their CRC, and how the stream of a menu
is declared in them.

The clip of a menu carries it in an IG stream (PID 0x1400, stream type 0x91), which the PMT that
ffmpeg writes announces with that type and nothing else. FFmpeg, which reads the clips of a disc
for Kodi, knows no codec of that type: it guesses one from the bytes, takes the stream of the menu
for an MP3 track and waits for a sound that never comes. With Kodi 21.3, a disc whose first menu
had no music stayed behind the busy dialog.

A registration descriptor "KLVA", the mark of a data stream, on the entry of that stream stops the
guess: FFmpeg reads it as data and leaves it alone. The streams of a clip are told to a player of
discs by its clip information (CLPI), which this does not touch, and libbluray reads the menu by its
PID. No set-top player has been tried with this descriptor.

Only the packets of the PMT change, where they are: the clip keeps its size, and the arrival times
of its packets.
"""

from __future__ import annotations

from pathlib import Path

from bdstyler.bdmv.ats import PACKET_SIZE
from bdstyler.i18n import tr

__all__ = ["PsiError", "declare_menu_streams", "sit_section", "with_crc"]

#: The PID of the PMT of the clips of a disc (that of bdmvkit's clips, and of the pop-up menus).
_PMT_PID = 0x0100
#: The stream type of a menu (IG).
_IG = 0x91
#: "This stream is data": a registration descriptor (tag 5) with the mark of SMPTE KLV metadata.
_DATA = b"\x05\x04KLVA"
_TS_PACKET = PACKET_SIZE - 4
#: Packets read at once, as in :mod:`bdstyler.bdmv.ats`.
_CHUNK = 16_384 * PACKET_SIZE


class PsiError(ValueError):
    """The PMT of a clip cannot say what the stream of its menu is."""


def with_crc(section: bytes) -> bytes:
    """``section`` followed by its CRC (MPEG-2: polynomial 0x04C11DB7, not reflected)."""
    crc = 0xFFFFFFFF
    for byte in section:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if crc & 0x80000000 else crc << 1
    return section + crc.to_bytes(4, "big")


def sit_section(peak: int) -> bytes:
    """The SIT of a clip of a disc (DVB: the information of a partial transport stream), CRC
    included: its peak rate ``peak``, in units of 400 bit/s, nothing said of the least rate nor of
    the buffer; then one service (number 1), "running". tsMuxeR writes these bytes at 48 Mbit/s.
    """
    partial = b"\x63\x08" + (0xC00000 | peak).to_bytes(3, "big") + b"\xff" * 5
    body = b"\xff\xff\xc1\x00\x00\xf0" + bytes([len(partial)]) + partial + b"\x00\x01\x80\x00"
    return with_crc(b"\x7f\xf0" + bytes([len(body) + 4]) + body)


def _declared(packet: bytes) -> tuple[bytes, bool]:
    """The transport packet of a PMT with its menu streams declared, and whether it has any.

    The packet comes back as it is when nothing is to change.
    """
    start = 4
    if packet[3] & 0x20:  # an adaptation field comes first
        start += 1 + packet[4]
    if start >= len(packet):
        raise PsiError("PMT")
    start += 1 + packet[start]  # the pointer field
    section = packet[start:]
    if len(section) < 3 or section[0] != 2:
        raise PsiError("PMT")
    whole = 3 + ((section[1] & 0x0F) << 8 | section[2])
    # A section that runs over its packet lists a movie with many tracks: the PMT of the clip of a
    # menu (a picture, the menu, a sound at most) holds in one, or bdmvkit does not write it.
    if whole > len(section):
        return packet, False
    if whole < 16:
        raise PsiError("PMT")
    section = section[:whole]

    head = 12 + ((section[10] & 0x0F) << 8 | section[11])
    rebuilt, at, found = bytearray(section[:head]), head, False
    while at + 5 <= len(section) - 4:
        length = (section[at + 3] & 0x0F) << 8 | section[at + 4]
        entry = section[at : at + 5 + length]
        if entry[0] == _IG:
            found = True
            described = entry[5:]
            if _DATA not in described:
                described += _DATA
                entry = entry[:3] + (0xF000 | len(described)).to_bytes(2, "big") + described
        rebuilt += entry
        at += 5 + length
    rebuilt += section[at:-4]
    if bytes(rebuilt) == section[:-4]:
        return packet, found

    size = len(rebuilt) + 4 - 3  # the length that the section says: what follows it, CRC included
    rebuilt[1], rebuilt[2] = (rebuilt[1] & 0xF0) | size >> 8, size & 0xFF
    section = with_crc(bytes(rebuilt))
    if start + len(section) > len(packet):
        raise PsiError("PMT")
    return packet[:start] + section.ljust(len(packet) - start, b"\xff"), found


def declare_menu_streams(clip: Path) -> int:
    """Declares the streams of the menus of ``clip`` as data in each PMT of it, and returns how
    many PMT were changed.

    A clip whose first PMT names no menu is not read further: 0. Running this again changes
    nothing. Raises :class:`PsiError` when a PMT cannot take the declaration.
    """
    changed, offset, checked = 0, 0, False
    try:
        with clip.open("r+b") as stream:
            while chunk := stream.read(_CHUNK):
                buffer = bytearray(chunk)
                dirty = False
                for at in range(4, len(buffer) - _TS_PACKET + 1, PACKET_SIZE):
                    # the PID, and a section that starts here
                    if (buffer[at + 1] & 0x5F) << 8 | buffer[at + 2] != 0x4000 | _PMT_PID:
                        continue
                    packet = bytes(buffer[at : at + _TS_PACKET])
                    declared, has_menu = _declared(packet)
                    if not checked:
                        if not has_menu:
                            return 0
                        checked = True
                    if declared != packet:
                        buffer[at : at + _TS_PACKET] = declared
                        changed, dirty = changed + 1, True
                if dirty:
                    stream.seek(offset)
                    stream.write(buffer)
                    stream.seek(offset + len(buffer))
                offset += len(chunk)
    except PsiError as exc:
        raise PsiError(
            tr("{name} : la table des programmes (PMT) ne peut pas déclarer le menu").format(
                name=clip.name
            )
        ) from exc
    return changed
