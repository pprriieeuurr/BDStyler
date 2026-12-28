"""The program tables (PAT, PMT) of the clips of a disc: their CRC, how the stream of a menu is
declared in them, and what they say of the video.

The clip of a menu carries it in an IG stream (PID 0x1400, stream type 0x91), which the PMT that
ffmpeg writes announces with that type and nothing else. FFmpeg, which reads the clips of a disc
for Kodi, knows no codec of that type: it guesses one from the bytes, takes the stream of the menu
for an MP3 track and waits for a sound that never comes. With Kodi 21.3, a disc whose first menu
had no music stayed behind the busy dialog.

A registration descriptor "KLVA", the mark of a data stream, on the entry of that stream stops the
guess: FFmpeg reads it as data and leaves it alone. The streams of a clip are told to a player of
discs by its clip information (CLPI), which this does not touch, and libbluray reads the menu by its
PID. No set-top player has been tried with this descriptor.

The entry of the video in the PMT that ffmpeg writes is bare. A disc declares the video there
too, with the HDMV video registration descriptor (Blu-ray, table 9-10), which tsMuxeR writes: the
coding type, the format, the rate and the aspect, as the CLIPINF of the clip says them. An Xbox One
was reported to play an interlaced video copied by BDStyler at twice its speed, and the same video
at its speed on a disc of tsMuxeR (issue 41): this descriptor is one difference between the two,
nothing shows yet that it is why, and no Xbox was tried with it.

Only the packets of the PMT change, where they are: the clip keeps its size, and the arrival times
of its packets.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from bdstyler.bdmv.ats import PACKET_SIZE
from bdstyler.i18n import tr

__all__ = ["PsiError", "declare_menu_streams", "video_declaration", "with_crc"]

#: The PID of the PMT of the clips of a disc (that of bdmvkit's clips, and of the pop-up menus).
_PMT_PID = 0x0100
#: The stream type of a menu (IG).
_IG = 0x91
#: "This stream is data": a registration descriptor (tag 5) with the mark of SMPTE KLV metadata.
_DATA = b"\x05\x04KLVA"
_TS_PACKET = PACKET_SIZE - 4
#: Packets read at once, as in :mod:`bdstyler.bdmv.ats`.
_CHUNK = 16_384 * PACKET_SIZE
#: The PID of the video of the clips of a disc.
_VIDEO_PID = 0x1011
#: By the second byte of a transport packet: whether it may be one of the PMT (the PID's first).
_PMT_FIRST = bytes(1 if byte & 0x1F == _PMT_PID >> 8 else 0 for byte in range(256))
#: The longest section a PMT may be: its ``section_length`` is at most 1021.
_LONGEST = 3 + 1021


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


def _video_attributes(clpi: bytes) -> bytes | None:
    """The coding type, the format and rate, and the aspect that ``clpi``, a CLIPINF, says of the
    video of its clip (in its ProgramInfo); ``None`` if it says none.
    """
    if clpi[:4] != b"HDMV":
        return None
    at = int.from_bytes(clpi[12:16], "big")  # ProgramInfo: its length, a byte, the programs
    programs = clpi[at + 5 : at + 6]
    at += 6
    for _ in range(programs[0] if programs else 0):
        count = clpi[at + 6 : at + 7]  # after the SPN and the PID of its PMT
        at += 8
        for _ in range(count[0] if count else 0):
            pid, length = int.from_bytes(clpi[at : at + 2], "big"), clpi[at + 2 : at + 3]
            if pid == _VIDEO_PID:
                found = clpi[at + 3 : at + 6]
                return found if len(found) == 3 and length >= b"\x03" else None
            at += 3 + (length[0] if length else 0)
    return None


def _payload_start(buffer: bytes | bytearray, at: int) -> int:
    """Where the payload of the transport packet at ``at`` starts (past its adaptation field)."""
    return at + 4 + (1 + buffer[at + 4] if buffer[at + 3] & 0x20 else 0)


def _first_pmt(data: bytes) -> list[bytes] | None:
    """The payloads of the packets of the first PMT section of ``data`` (source packets), each to
    the end of its packet; the first starts with the pointer field. ``None``: no whole section.
    """
    payloads: list[bytes] = []
    for at in range(4, len(data) - _TS_PACKET + 1, PACKET_SIZE):
        if (data[at + 1] & 0x1F) << 8 | data[at + 2] != _PMT_PID or not data[at + 3] & 0x10:
            continue
        starts = bool(data[at + 1] & 0x40)
        if payloads and starts:  # the next section: this one never ended
            return None
        if not payloads and not starts:
            continue
        payloads.append(data[_payload_start(data, at) : at + _TS_PACKET])
        joined = b"".join(payloads)
        section = 1 + joined[0] if joined else 0
        if len(joined) >= section + 3:
            end = section + 3 + ((joined[section + 1] & 0x0F) << 8 | joined[section + 2])
            if len(joined) >= end:
                return payloads
    return None


def _with_video(section: bytes, attributes: bytes, *, languages: bool = True) -> bytes | None:
    """``section`` (a PMT, its CRC included) with the registration descriptor that says
    ``attributes`` (:func:`_video_attributes`) on the entry of its video; ``None`` if nothing can
    be added: no video of that coding, or one declared already.

    ``languages``: whether to keep the language descriptors (tag 10) of the other streams; a disc
    says their languages in its CLIPINF and its PlayLists.
    """
    coding, rate, aspect = attributes
    registration = b"\x05\x08HDMV\xff" + bytes((coding, rate, aspect & 0xF0 | 0x0F))
    at = 12 + ((section[10] & 0x0F) << 8 | section[11])
    rebuilt, found = bytearray(section[:at]), False
    while at + 5 <= len(section) - 4:
        length = (section[at + 3] & 0x0F) << 8 | section[at + 4]
        head, described = section[at : at + 3], section[at + 5 : at + 5 + length]
        if head[0] == coding and (head[1] & 0x1F) << 8 | head[2] == _VIDEO_PID:
            if registration[:6] in described:
                return None
            described, found = described + registration, True
        elif not languages:
            described = _without_languages(described)
        rebuilt += head + (0xF000 | len(described)).to_bytes(2, "big") + described
        at += 5 + length
    rebuilt += section[at:-4]
    if not found:
        return None
    size = len(rebuilt) + 4 - 3  # the length that the section says, CRC included
    rebuilt[1], rebuilt[2] = (rebuilt[1] & 0xF0) | size >> 8, size & 0xFF
    return with_crc(bytes(rebuilt))


def _without_languages(descriptors: bytes) -> bytes:
    """``descriptors`` without the language descriptors (ISO 639, tag 10)."""
    kept, at = bytearray(), 0
    while at + 2 <= len(descriptors):
        end = at + 2 + descriptors[at + 1]
        if descriptors[at] != 10:
            kept += descriptors[at:end]
        at = end
    return bytes(kept)


def video_declaration(clip: Path, clpi: bytes) -> Callable[[bytearray], None] | None:
    """A change of the packets of ``clip`` (a patch of :func:`bdstyler.bdmv.ats.rewrite_ats`,
    which reads them all) that makes each PMT say the format, the rate and the aspect of the video
    as ``clpi``, its CLIPINF, does.

    ``None`` if there is nothing to change: no video in the CLIPINF, a PMT that says it already, no
    PMT where the clip begins; or no room in its packets, even without the languages: a player reads
    all this in the CLIPINF and in the video, and the clip is then left as it is.
    """
    if (attributes := _video_attributes(clpi)) is None:
        return None
    with clip.open("rb") as stream:
        old = _first_pmt(stream.read(_CHUNK))
    if old is None:
        return None
    joined = b"".join(old)
    start = 1 + joined[0]  # past the pointer field
    end = start + 3 + ((joined[start + 1] & 0x0F) << 8 | joined[start + 2])
    section = joined[start:end]
    if section[0] != 2 or len(section) < 16 or joined[end:].strip(b"\xff"):
        return None
    room = len(joined) - start
    for languages in (True, False):
        changed = _with_video(section, attributes, languages=languages)
        if changed is None:
            return None
        if len(changed) <= min(room, _LONGEST):
            break
    else:
        return None
    rewritten = joined[:start] + changed.ljust(room, b"\xff")
    new, at = [], 0
    for payload in old:
        new.append(rewritten[at : at + len(payload)])
        at += len(payload)
    position = len(old)  # of the packet in its section: none yet

    def declare(buffer: bytearray) -> None:
        nonlocal position
        # a whole movie goes through here: only the packets that may be the PMT's are read
        firsts = bytes(buffer[5::PACKET_SIZE]).translate(_PMT_FIRST)
        index = firsts.find(1)
        while index >= 0:
            at = index * PACKET_SIZE + 4
            if at + _TS_PACKET > len(buffer):
                break
            if buffer[at + 2] == _PMT_PID & 0xFF and buffer[at + 3] & 0x10:
                position = 0 if buffer[at + 1] & 0x40 else position + 1
                if position < len(old):
                    begin = _payload_start(buffer, at)
                    # a section that is not the first one is left as it is
                    if buffer[begin : at + _TS_PACKET] == old[position]:
                        buffer[begin : at + _TS_PACKET] = new[position]
            index = firsts.find(1, index + 1)

    return declare
