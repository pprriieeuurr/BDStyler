"""The burn on macOS (``bdstyler.burn.macos``): what is asked of ``hdiutil`` and what is read
of it, with a pretend hdiutil — on every system, without a Mac."""

from __future__ import annotations

import signal
import subprocess
import threading
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from bdstyler.burn import macos
from bdstyler.burn.job import (
    FASTEST_KBPS,
    BurnCancelled,
    BurnError,
    BurnOptions,
    DiscState,
    Drive,
    speed_of,
)
from bdstyler.burn.macos import HdiutilBackend, burn_command, parse_devices, parse_progress
from bdstyler.tasks import TaskContext

BURNER = Drive("IOService:/AppleACPI/PCI0@0/XHC1@14/USB/IOBDServices", "HL-DT-ST BD-RE BU40N")
LISTING = """\
OpenFirmware device paths for attached burners:
 1  HL-DT-ST BD-RE  BU40N
    IOService:/AppleACPI/PCI0@0/XHC1@14/USB/IOBDServices
 2  MATSHITA DVD-R   UJ-898
    IODeviceTree:/PCI0@0/SATA@B/PRT1@1/PMP@0
"""
BURNING = [
    "PERCENT:-1.000000\n",
    "MESSAGE:Preparing data for burn\n",
    "Please insert a disc:\n",
    "MESSAGE:Opening session\n",
    "PERCENT:0.000000\n",
    "MESSAGE:Writing track\n",
    "PERCENT:25.500000\n",
    "PERCENT:99.000000\n",
    "MESSAGE:Closing session\n",
    "MESSAGE:Verifying burn\n",
    "PERCENT:100.000000\n",
    "MESSAGE:Burn completed successfully\n",
]


class Hdiutil:
    """A pretend hdiutil: it says its lines and ends with ``code``.

    ``hangs``: after its lines it waits, as a burn that is not over; a Ctrl+C ends it then
    (``obeys``), or nothing short of being killed.
    """

    def __init__(
        self, lines: Sequence[str], code: int = 0, *, hangs: bool = False, obeys: bool = True
    ) -> None:
        self._lines = list(lines)
        self._code = code
        self._hangs = hangs
        self._obeys = obeys
        self._over = threading.Event()
        self.returncode: int | None = None
        self.signals: list[int] = []
        self.ended_by: list[str] = []
        self.stdout = self._output()  # type: ignore[assignment]

    def _output(self) -> Iterator[str]:
        yield from self._lines
        if self._hangs:
            self._over.wait(30)
            if self.signals and self._obeys:
                yield "hdiutil: burn: interrupted\n"

    def _end(self, code: int) -> None:
        if self.returncode is None:
            self.returncode = code
        self._over.set()

    def poll(self) -> int | None:
        if not self._hangs and self.returncode is None:
            self.returncode = self._code
        return self.returncode

    def wait(self, timeout: float | None = None) -> int:
        if not self._hangs:
            self._end(self._code)
        if self.returncode is None:
            raise subprocess.TimeoutExpired("hdiutil", timeout or 0)
        return self.returncode

    def send_signal(self, sig: int) -> None:
        self.signals.append(sig)
        if self._obeys:
            self._end(1)

    def terminate(self) -> None:
        self.ended_by.append("terminate")

    def kill(self) -> None:
        self.ended_by.append("kill")
        self._end(-9)


class Mac:
    """A pretend Mac: where hdiutil is, what it lists, and the hdiutil that a burn starts."""

    def __init__(self, process: Hdiutil | None = None, listing: str = LISTING) -> None:
        self.process = process
        self.listing = listing
        self.code = 0
        self.ran: list[list[str]] = []
        self.started: list[list[str]] = []
        self.backend = HdiutilBackend(
            which=lambda name: f"/usr/bin/{name}", run=self._run, start=self._start
        )

    def _run(self, command: Sequence[str]) -> tuple[int, str]:
        self.ran.append(list(command))
        return self.code, self.listing

    def _start(self, command: Sequence[str]) -> Hdiutil:
        self.started.append(list(command))
        assert self.process is not None
        return self.process


@pytest.fixture
def image(tmp_path: Path) -> Path:
    path = tmp_path / "film.iso"
    path.write_bytes(bytes(4096))
    return path


@pytest.fixture(autouse=True)
def impatient(monkeypatch: pytest.MonkeyPatch) -> None:
    """The tests do not wait half a minute for a pretend hdiutil."""
    monkeypatch.setattr(macos, "_POLL", 0.01)
    monkeypatch.setattr(macos, "_INTERRUPT_PATIENCE", 0.2)
    monkeypatch.setattr(macos, "_END_PATIENCE", 0.05)


class TestTheBurners:
    def test_each_burner_has_a_name_and_a_path(self) -> None:
        assert parse_devices(LISTING) == [
            BURNER,
            Drive("IODeviceTree:/PCI0@0/SATA@B/PRT1@1/PMP@0", "MATSHITA DVD-R UJ-898"),
        ]

    def test_a_path_without_a_name_is_still_a_burner(self) -> None:
        (drive,) = parse_devices("IOService:/A/B/IODVDServices\n")
        assert drive.address == "IOService:/A/B/IODVDServices" and drive.name == "IODVDServices"

    def test_a_name_without_a_path_cannot_be_chosen(self) -> None:
        assert parse_devices(" 1  HL-DT-ST BD-RE  BU40N\n") == []
        assert parse_devices("") == []
        assert parse_devices("hdiutil: burn: no burners found\n") == []

    def test_the_backend_asks_hdiutil(self) -> None:
        mac = Mac()
        assert mac.backend.drives()[0] == BURNER
        assert mac.ran == [["/usr/bin/hdiutil", "burn", "-list"]]

    def test_an_hdiutil_that_fails_or_is_missing_lists_nothing(self) -> None:
        mac = Mac()
        mac.code = 1
        assert mac.backend.drives() == []

        def broken(command: Sequence[str]) -> tuple[int, str]:
            raise OSError("no such program")

        assert HdiutilBackend(which=lambda name: "/usr/bin/hdiutil", run=broken).drives() == []
        assert HdiutilBackend(which=lambda name: None).drives() == []

    def test_the_disc_is_left_to_hdiutil(self) -> None:
        disc = Mac().backend.disc(BURNER)
        assert disc.state is DiscState.UNKNOWN and disc.ready
        assert disc.obstacle(10**12) is None  # hdiutil checks the room itself
        assert disc.describe() == "Le système vérifiera le disque au moment de graver."


class TestTheCheckOfADisc:
    def test_macos_does_not_read_a_disc_without_burning_it(self, image: Path) -> None:
        mac = Mac(Hdiutil(BURNING))
        with pytest.raises(BurnError) as refused:
            mac.backend.verify(image, BURNER, eject=True)
        assert str(refused.value) == (
            "macOS ne relit pas un disque sans le graver : hdiutil ne vérifie un disque que "
            "pendant la gravure, quand la vérification est demandée."
        )
        assert not refused.value.written
        assert mac.ran == [] and mac.started == []  # hdiutil is not even asked

    def test_the_refusal_comes_whatever_the_image(self, tmp_path: Path) -> None:
        mac = Mac(Hdiutil(BURNING))
        with pytest.raises(BurnError, match="macOS ne relit pas un disque"):
            mac.backend.verify(tmp_path / "absente.iso", BURNER)
        assert mac.ran == [] and mac.started == []


class TestTheCommand:
    def test_the_image_is_burned_as_it_is_and_the_disc_closed(self, image: Path) -> None:
        command = burn_command("/usr/bin/hdiutil", image, BURNER, BurnOptions())
        assert command == [
            "/usr/bin/hdiutil",
            "burn",
            "-puppetstrings",
            "-noaddpmap",
            "-nosynthesize",
            "-forceclose",
            "-speed",
            "2",  # the careful speed
            "-verifyburn",
            "-eject",
            "-device",
            BURNER.address,
            str(image),
        ]

    def test_the_options(self, image: Path) -> None:
        options = BurnOptions(speed=speed_of(2), verify=False, eject=False)
        command = burn_command("hdiutil", image, Drive("", "the burner of the system"), options)
        assert "-noverifyburn" in command and "-noeject" in command
        assert command[command.index("-speed") + 1] == "2"
        assert "-device" not in command  # hdiutil chooses the burner
        assert command[-1] == str(image)
        assert "-erase" not in command  # nothing is erased unasked
        asked = burn_command("hdiutil", image, Drive("", ""), BurnOptions(overwrite=True))
        assert "-erase" in asked and asked[-1] == str(image)

    @pytest.mark.parametrize(
        ("kbps", "argument"),
        [
            (None, "2"),
            (8992, "2"),
            (17984, "4"),
            (26976, "6"),
            (speed_of(12), "12"),
            (1000, "1"),
            (FASTEST_KBPS, "max"),
        ],
    )
    def test_the_speed_is_a_multiple_of_the_nominal_one(
        self, kbps: int | None, argument: str
    ) -> None:
        assert macos.speed_argument(kbps) == argument


class TestWhatHdiutilSays:
    def test_the_lines_made_for_a_program(self) -> None:
        assert parse_progress("PERCENT:12.500000\n") == ("percent", 12.5)
        assert parse_progress("PERCENT:-1.000000\n") == ("percent", -1.0)
        assert parse_progress("MESSAGE:Writing track\n") == ("message", "Writing track")

    def test_anything_else_is_no_progress(self) -> None:
        assert parse_progress("Please insert a disc:\n") is None
        assert parse_progress("PERCENT:soon\n") is None
        assert parse_progress("MESSAGE:\n") is None
        assert parse_progress("\n") is None


class TestABurn:
    def test_the_progress_of_hdiutil_is_told(self, image: Path) -> None:
        mac = Mac(Hdiutil(BURNING))
        told: list[tuple[str, float]] = []
        context = TaskContext(progress=lambda message, fraction: told.append((message, fraction)))
        report = mac.backend.burn(image, BURNER, BurnOptions(), context)
        assert report.verified is True and report.closed and report.ejected
        assert report.size == 4096 and report.drive == BURNER
        assert mac.started[0][:3] == ["/usr/bin/hdiutil", "burn", "-puppetstrings"]
        assert mac.started[0][-1] == str(image.absolute())
        said = [message for message, _fraction in told]
        assert said[0] == "Gravure par hdiutil…"
        assert "Please insert a disc:" in said  # what hdiutil asks is shown too
        assert ("Writing track", 0.255) in told and ("Verifying burn", 1.0) in told
        assert told[-1] == ("Disque gravé et vérifié : il est identique à l'image.", 1.0)

    def test_without_the_check_the_disc_is_not_said_verified(self, image: Path) -> None:
        mac = Mac(Hdiutil(BURNING))
        report = mac.backend.burn(image, BURNER, BurnOptions(verify=False, eject=False))
        assert report.verified is None and not report.ejected
        assert report.summary() == "Disque gravé (non vérifié)."

    def test_a_failure_before_anything_was_written(self, image: Path) -> None:
        lines = ["PERCENT:-1.000000\n", "hdiutil: burn failed - no burners found\n"]
        mac = Mac(Hdiutil(lines, code=1))
        with pytest.raises(BurnError) as failure:
            mac.backend.burn(image, BURNER, BurnOptions())
        assert str(failure.value) == (
            "hdiutil n'a pas gravé le disque (code 1) : hdiutil: burn failed - no burners found"
        )
        assert not failure.value.written

    def test_a_failure_once_the_writing_has_begun(self, image: Path) -> None:
        lines = [*BURNING[:7], "hdiutil: burn failed - The disc drive reported an error\n"]
        mac = Mac(Hdiutil(lines, code=1))
        with pytest.raises(BurnError) as failure:
            mac.backend.burn(image, BURNER, BurnOptions())
        assert failure.value.written  # a disc that is written once is lost
        assert "The disc drive reported an error" in str(failure.value)

    def test_a_failure_without_a_word(self, image: Path) -> None:
        with pytest.raises(BurnError, match="aucune explication"):
            Mac(Hdiutil([], code=70)).backend.burn(image, BURNER, BurnOptions())

    def test_an_image_or_an_hdiutil_that_is_missing(self, image: Path, tmp_path: Path) -> None:
        mac = Mac(Hdiutil(BURNING))
        with pytest.raises(BurnError, match="illisible"):
            mac.backend.burn(tmp_path / "absente.iso", BURNER, BurnOptions())
        assert mac.started == []
        with pytest.raises(BurnError, match="hdiutil, l'outil de gravure de macOS"):
            HdiutilBackend(which=lambda name: None).burn(image, BURNER, BurnOptions())

    def test_an_hdiutil_that_does_not_start(self, image: Path) -> None:
        def refuse(command: Sequence[str]) -> Hdiutil:
            raise OSError(13, "Permission denied")

        backend = HdiutilBackend(which=lambda name: "/usr/bin/hdiutil", start=refuse)
        with pytest.raises(BurnError, match="Impossible de lancer « hdiutil » : Permission"):
            backend.burn(image, BURNER, BurnOptions())


class TestAStop:
    def test_a_stop_is_a_ctrl_c_for_hdiutil(self, image: Path) -> None:
        process = Hdiutil(BURNING[:7], hangs=True)
        mac = Mac(process)
        context = TaskContext(cancel=lambda: True)
        with pytest.raises(BurnCancelled) as stop:
            mac.backend.burn(image, BURNER, BurnOptions(), context)
        assert process.signals == [signal.SIGINT] and process.ended_by == []
        assert stop.value.written and not stop.value.complete

    def test_a_stop_while_hdiutil_waits_for_a_disc(self, image: Path) -> None:
        process = Hdiutil(BURNING[:3], hangs=True)
        with pytest.raises(BurnCancelled) as stop:
            Mac(process).backend.burn(
                image, BURNER, BurnOptions(), TaskContext(cancel=lambda: True)
            )
        assert not stop.value.written  # nothing was written yet: the disc is as it was

    def test_an_hdiutil_that_does_not_obey_is_ended(self, image: Path) -> None:
        process = Hdiutil(BURNING[:7], hangs=True, obeys=False)
        with pytest.raises(BurnCancelled):
            Mac(process).backend.burn(
                image, BURNER, BurnOptions(), TaskContext(cancel=lambda: True)
            )
        assert process.signals == [signal.SIGINT]
        assert process.ended_by == ["terminate", "kill"]
