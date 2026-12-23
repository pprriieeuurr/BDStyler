"""What the tests of a pop-up menu share: pictures to put in one, and readers of what is written:
the stream of the menu, the packets of its clip, what its buttons run.

The readers are made from the format (the tables of the interactive graphics stream, ISO 13818-1 for
the packets, the list of the navigation commands), not from the modules that write: what these get
wrong is not read back as right.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from bdstyler.bdmv.popup_stream import Part, PopupButton, Segment
from bdstyler.models import Rect

Color = tuple[int, int, int, int]

CLEAR: Color = (0, 0, 0, 0)
#: The bar of a menu, translucent over the movie, and the three states of a button over it.
BAR: Color = (16, 32, 48, 192)
NORMAL: Color = (60, 70, 80, 255)
SELECTED: Color = (30, 90, 220, 255)
ACTIVATED: Color = (250, 250, 250, 255)

#: Types of the segments of the stream.
ICS, PDS, ODS, END = 0x18, 0x14, 0x15, 0x80


# --------------------------------------------------------------------------- #
# Pictures
# --------------------------------------------------------------------------- #
def flat(rect: Rect, color: Color) -> bytes:
    """An RGBA picture of the size of ``rect``, of one color."""
    return bytes(color) * (rect.width * rect.height)


def painted(size: tuple[int, int], *fills: tuple[Rect, Color]) -> bytes:
    """An RGBA picture of ``size``, transparent but where rectangles are filled, in this order."""
    width, height = size
    rows = [bytearray(4 * width) for _ in range(height)]
    for rect, color in fills:
        for row in rows[rect.y : rect.bottom]:
            row[4 * rect.x : 4 * rect.right] = bytes(color) * rect.width
    return b"".join(rows)


def popup_button(
    name: str,
    rect: Rect,
    neighbors: tuple[str | None, str | None, str | None, str | None] = (None,) * 4,
) -> PopupButton:
    """A button whose three states are of one color each."""
    return PopupButton(
        id=name,
        rect=rect,
        normal=flat(rect, NORMAL),
        selected=flat(rect, SELECTED),
        activated=flat(rect, ACTIVATED),
        neighbors=neighbors,
    )


def pixels_of(size: tuple[int, int], parts: Iterable[Part]) -> bytes:
    """What the parts show, drawn in a transparent picture of ``size``."""
    width, height = size
    frame = bytearray(4 * width * height)
    for part in parts:
        line = 4 * part.rect.width
        for row in range(part.rect.height):
            at = 4 * ((part.rect.y + row) * width + part.rect.x)
            frame[at : at + line] = part.picture[row * line : (row + 1) * line]
    return bytes(frame)


# --------------------------------------------------------------------------- #
# The stream of the menu
# --------------------------------------------------------------------------- #
class Fields:
    """The fields of a segment, one after the other; there is none after the last byte."""

    def __init__(self, data: bytes) -> None:
        self._data, self._at = data, 0

    def take(self, size: int) -> bytes:
        assert self._at + size <= len(self._data), "a field goes past the end"
        self._at += size
        return self._data[self._at - size : self._at]

    def number(self, size: int) -> int:
        return int.from_bytes(self.take(size), "big")

    @property
    def left(self) -> int:
        return len(self._data) - self._at


@dataclass(frozen=True)
class ReadButton:
    """A button of the stream; its pictures are the first and the last object of each state."""

    id: int
    digit: int
    auto: int
    place: tuple[int, int]
    neighbors: tuple[int, int, int, int]  # up, down, left, right
    normal: tuple[int, int]
    selected: tuple[int, int]
    activated: tuple[int, int]
    repeated: tuple[int, int]
    sounds: tuple[int, int]
    commands: tuple[bytes, ...]


@dataclass(frozen=True)
class ReadGroup:
    default: int
    buttons: tuple[ReadButton, ...]


@dataclass(frozen=True)
class ReadPage:
    id: int
    version: int
    masked: bytes
    animation: int
    selected: int
    activated: int
    palette: int
    groups: tuple[ReadGroup, ...]


@dataclass(frozen=True)
class ReadComposition:
    size: tuple[int, int]
    rate: int
    number: int
    state: int
    preloaded: bool
    popup: bool
    user_timeout: int
    pages: tuple[ReadPage, ...]


def read_composition(payload: bytes) -> ReadComposition:
    """The interactive composition of an ICS that holds it whole."""
    fields = Fields(payload)
    size = (fields.number(2), fields.number(2))
    rate = fields.number(1)
    assert rate & 0x0F == 0
    number, state = fields.number(2), fields.number(1)
    assert state & 0x3F == 0
    assert fields.number(1) == 0xC0  # the first segment of the composition, and the last
    assert fields.number(3) == fields.left
    model = fields.number(1)
    assert model & 0x3F == 0
    preloaded, popup = bool(model & 0x80), bool(model & 0x40)
    if not preloaded:  # only a multiplexed menu has these two time-outs, of 33 bits each
        fields.take(10)
    timeout = fields.number(3)
    pages = tuple(_read_page(fields) for _ in range(fields.number(1)))
    assert fields.left == 0
    return ReadComposition(size, rate >> 4, number, state >> 6, preloaded, popup, timeout, pages)


def _read_page(fields: Fields) -> ReadPage:
    ident, version, masked = fields.number(1), fields.number(1), fields.take(8)
    # neither effect, as the page comes and as it goes: no window, no composition
    assert fields.take(4) == bytes(4)
    animation, selected = fields.number(1), fields.number(2)
    activated, palette = fields.number(2), fields.number(1)
    groups = []
    for _ in range(fields.number(1)):
        default = fields.number(2)
        buttons = tuple(_read_button(fields) for _ in range(fields.number(1)))
        groups.append(ReadGroup(default, buttons))
    return ReadPage(ident, version, masked, animation, selected, activated, palette, tuple(groups))


def _read_button(fields: Fields) -> ReadButton:
    ident, digit, auto = fields.number(2), fields.number(2), fields.number(1)
    place = (fields.number(2), fields.number(2))
    up, down, left, right = (fields.number(2) for _ in range(4))
    normal, first = (fields.number(2), fields.number(2)), fields.number(1)
    sound = fields.number(1)
    selected, second = (fields.number(2), fields.number(2)), fields.number(1)
    pressed = fields.number(1)
    activated = (fields.number(2), fields.number(2))
    commands = tuple(fields.take(12) for _ in range(fields.number(2)))
    return ReadButton(
        id=ident,
        digit=digit,
        auto=auto,
        place=place,
        neighbors=(up, down, left, right),
        normal=normal,
        selected=selected,
        activated=activated,
        repeated=(first, second),
        sounds=(sound, pressed),
        commands=commands,
    )


def read_palette(payload: bytes) -> dict[int, tuple[int, int, int, int]]:
    """The entries of the palette 0: Y, Cr, Cb and opacity, in the order of the stream."""
    fields = Fields(payload)
    assert (fields.number(1), fields.number(1)) == (0, 0)  # its number and its version
    entries: dict[int, tuple[int, int, int, int]] = {}
    while fields.left:
        entry = fields.number(1)
        assert entry not in entries
        y, cr, cb, opacity = fields.take(4)
        entries[entry] = (y, cr, cb, opacity)
    return entries


@dataclass(frozen=True)
class ReadObject:
    width: int
    height: int
    pixels: bytes  # entries of the palette


def read_objects(stream: Sequence[Segment]) -> dict[int, ReadObject]:
    """The objects of the stream, those cut into several segments put together again."""
    objects: dict[int, ReadObject] = {}
    data = b""
    for segment in stream:
        if segment.kind != ODS:
            continue
        fields = Fields(segment.payload)
        number, version, position = fields.number(2), fields.number(1), fields.number(1)
        assert version == 0 and number not in objects and position & 0x3F == 0
        assert bool(position & 0x80) == (not data)  # the first segment of an object
        data += fields.take(fields.left)
        if not position & 0x40:
            continue
        coded = Fields(data)
        assert coded.number(3) == coded.left
        width, height = coded.number(2), coded.number(2)
        objects[number] = ReadObject(width, height, _uncoded(coded.take(coded.left), width, height))
        data = b""
    assert not data, "the last object has no end"
    return objects


def _uncoded(data: bytes, width: int, height: int) -> bytes:
    """The pixels of an object: each line is made of runs, and ends with two zero bytes."""
    fields = Fields(data)
    lines = []
    for _ in range(height):
        line = b""
        while True:
            entry = fields.number(1)
            if entry:
                line += bytes([entry])
                continue
            head = fields.number(1)
            if not head:
                break  # the end of the line
            count = head & 0x3F
            if head & 0x40:
                count = count << 8 | fields.number(1)
            line += bytes([fields.number(1) if head & 0x80 else 0]) * count
        assert len(line) == width
        lines.append(line)
    assert fields.left == 0
    return b"".join(lines)


def shown(
    stream: Sequence[Segment], selected: int | None = None
) -> list[tuple[int, int, int, int]]:
    """What a player shows of the page as it opens: the pixels of the frame, in Y, Cr, Cb and
    opacity, line after line, one button of each group, ``selected`` in this state and all the
    others in the normal one.
    """
    palette = read_palette(stream[1].payload)
    return [palette[entry] for entry in _frame(stream, selected)]


def screen_of(stream: Sequence[Segment], selected: int | None = None) -> bytes:
    """The pixels of :func:`shown`, four bytes each, all of them zero where nothing is seen."""
    colors = [(0, 0, 0, 0)] * 256
    for entry, color in read_palette(stream[1].payload).items():
        if color[3]:
            colors[entry] = color
    frame = _frame(stream, selected)
    screen = bytearray(4 * len(frame))
    for place, values in enumerate(zip(*colors, strict=True)):
        screen[place::4] = frame.translate(bytes(values))
    return bytes(screen)


def _frame(stream: Sequence[Segment], selected: int | None) -> bytes:
    """The pixels of the frame, as entries of the palette."""
    composition, objects = read_composition(stream[0].payload), read_objects(stream)
    width, height = composition.size
    frame = bytearray(width * height)
    for group in composition.pages[0].groups:
        (each,) = (button for button in group.buttons if button.id == group.default)
        first, _ = each.selected if each.id == selected else each.normal
        drawn = objects[first]
        for row in range(drawn.height):
            at = (each.place[1] + row) * width + each.place[0]
            line = drawn.pixels[row * drawn.width : (row + 1) * drawn.width]
            frame[at : at + drawn.width] = line
    return bytes(frame)


# --------------------------------------------------------------------------- #
# The packets of the clip
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Packet:
    """A transport packet, with the 30 bits of the time at which it arrives (27 MHz)."""

    arrival: int
    pid: int
    starts: bool
    counter: int
    adaptation: bytes | None  # without the byte of its length
    payload: bytes


def packets_of(data: bytes) -> list[Packet]:
    """The packets of a clip: 192 bytes each, the first 4 for the arrival."""
    assert len(data) % 192 == 0
    packets = []
    for at in range(0, len(data), 192):
        source = data[at : at + 192]
        stamp = int.from_bytes(source[:4], "big")
        assert stamp >> 30 == 0  # copying is not restricted
        assert source[4] == 0x47
        assert source[5] & 0xA0 == 0  # no error, no priority
        assert source[7] & 0xC0 == 0  # not scrambled
        adaptation, rest = None, source[8:]
        if source[7] & 0x20:
            adaptation, rest = rest[1 : 1 + rest[0]], rest[1 + rest[0] :]
            assert len(adaptation) == source[8]
        assert bool(source[7] & 0x10) == bool(rest)
        packets.append(
            Packet(
                arrival=stamp,
                pid=(source[5] & 0x1F) << 8 | source[6],
                starts=bool(source[5] & 0x40),
                counter=source[7] & 0x0F,
                adaptation=adaptation,
                payload=rest,
            )
        )
    return packets


def remainder(section: bytes) -> int:
    """That of ``section``, its CRC included, divided by the polynomial of MPEG-2: 0 when the CRC
    is right."""
    value = int.from_bytes(section, "big") ^ (0xFFFFFFFF << 8 * (len(section) - 4))
    while (bits := value.bit_length()) > 32:
        value ^= 0x104C11DB7 << (bits - 33)
    return value


@dataclass(frozen=True)
class Pes:
    """A packet of the stream of the menu: its times (90 kHz), what it carries and the positions of
    its first and last transport packets."""

    pts: int
    dts: int
    payload: bytes
    first: int
    last: int


def pes_of(packets: Sequence[Packet], pid: int) -> list[Pes]:
    """The PES packets of the stream ``pid``, private stream 1, each of the length it says."""
    starts = [n for n, packet in enumerate(packets) if packet.pid == pid and packet.starts]
    found = []
    for first, after in zip(starts, [*starts[1:], len(packets)], strict=True):
        own = [n for n in range(first, after) if packets[n].pid == pid]
        data = b"".join(packets[n].payload for n in own)
        assert data[:4] == b"\x00\x00\x01\xbd"
        assert int.from_bytes(data[4:6], "big") == len(data) - 6
        assert data[6] >> 6 == 2 and data[7] & 0x3F == 0
        both, stamps = data[7] >> 6 == 3, data[9 : 9 + data[8]]
        assert data[7] >> 6 in (2, 3) and data[8] == (10 if both else 5)
        pts = _time(stamps[:5], 3 if both else 2)
        dts = _time(stamps[5:], 1) if both else pts
        found.append(Pes(pts, dts, data[9 + data[8] :], own[0], own[-1]))
    return found


def _time(stamp: bytes, mark: int) -> int:
    """The 33 bits of a PTS or DTS, between its marker bits."""
    assert stamp[0] >> 4 == mark
    assert stamp[0] & stamp[2] & stamp[4] & 1 == 1
    high, middle, low = stamp[0] >> 1 & 7, stamp[1:3], stamp[3:5]
    return high << 30 | int.from_bytes(middle, "big") >> 1 << 15 | int.from_bytes(low, "big") >> 1


# --------------------------------------------------------------------------- #
# What the buttons run
# --------------------------------------------------------------------------- #
@dataclass
class Player:
    """A player during a movie, as far as the buttons of a pop-up menu can change it: the tracks
    that it plays and shows, by their places in the PlayList, its general registers, and what has
    been asked of it.

    A SET_STREAM is understood as libbluray does: it always says whether the subtitles are shown,
    even when it only asks for a sound track.

    A set-top player leaves the commands of a button at a jump, even in the movie, and at the end of
    the menu: it runs nothing of what follows (docs/QUALIFICATION.md §5). libbluray ``goes_on``.
    """

    goes_on: bool = False
    sound: int = 1
    subtitle: int = 1
    subtitles_shown: bool = False
    registers: dict[int, int] = field(default_factory=dict)
    closed: bool = False
    #: Where the movie was sent: ("mark", n), ("title", n), ("object", n), or ``None``.
    went: tuple[str, int] | None = None
    #: The button that its group shows, once a command has chosen it.
    enabled: int | None = None

    def press(self, group: ReadGroup) -> Player:
        """Presses the button that ``group`` shows as the menu opens. The button that it enables in
        the group is selected in its place, and runs by itself once the first one is left.

        In libbluray, a key or the mouse can select another button before the first one is left: the
        second one never runs. The first one alone has to come to the same there."""
        buttons = {button.id: button for button in group.buttons}
        self.enabled = pressed = group.default
        assert buttons[pressed].auto == 0
        alone = replace(self, goes_on=True, registers=dict(self.registers))
        alone.run(buttons[pressed].commands)
        self.run(buttons[pressed].commands)
        while self.enabled != pressed and not self.closed:
            pressed = self.enabled
            assert buttons[pressed].auto == 0x80, "the menu waits for a key"
            self.run(buttons[pressed].commands)
        assert replace(alone, goes_on=False) == self, "libbluray does otherwise"
        return self

    def run(self, commands: Sequence[bytes]) -> Player:
        """Runs the commands of a button, up to the one where the player leaves them."""
        position = 0
        while position < len(commands):
            command = commands[position]
            code = command[:4]
            first = int.from_bytes(command[4:8], "big")
            second = int.from_bytes(command[8:12], "big")
            position += 1
            if code[:2] == b"\x48\x40":  # compare a register with a number
                tests = {2: self.read(first) == second, 4: self.read(first) >= second}
                tests |= {3: not tests[2], 7: not tests[4]}
                position += 0 if tests[code[2]] else 1  # else the next command is skipped
            elif code == b"\x51\xc0\x00\x01":  # SET_STREAM, two numbers
                assert second == 0  # neither a menu nor an angle
                if first & 0x80000000:
                    self.sound = first >> 16 & 0xFFF
                if first & 0x8000:
                    self.subtitle = first & 0xFFF
                self.subtitles_shown = bool(first & 0x4000)
            elif code == b"\x50\x40\x00\x01":  # MOVE a number into a general register
                assert first < 4096
                self.registers[first] = second
            elif code == b"\x31\x80\x00\x04":  # ENABLE_BUTTON: the commands go on
                self.enabled = first
            elif code == b"\x11\x00\x00\x07":  # POPUP_OFF
                assert position == len(commands), "commands after the end of the menu are lost"
                self.closed = True
            elif code == b"\x22\x85\x00\x00":  # LINK_MK: the movie goes on from there
                self.went = ("mark", first)
                if not self.goes_on:
                    break
            else:
                kinds = {
                    b"\x21\x81\x00\x00": "title",  # JUMP_TITLE
                    b"\x21\x80\x00\x00": "object",  # JUMP_OBJECT
                }
                assert code in kinds, f"{command.hex(' ', 4)} is not for a button of a pop-up menu"
                assert position == len(commands), "the movie has ended: nothing more is run"
                self.went = (kinds[code], first)
        return self

    def read(self, register: int) -> int:
        """A register as a command names it: those of the player have their highest bit set."""
        if register == 0x80000002:
            return (0x80000000 if self.subtitles_shown else 0) | self.subtitle
        assert register < 4096
        return self.registers.get(register, 0)
