"""The way to the drives of Linux (``bdstyler.burn.linux``): the structure of ``<scsi/sg.h>``,
the drives that ``/sys/block`` lists, and the transport on a pretend kernel that carries its
commands to a simulated drive — on every system, without a drive."""

from __future__ import annotations

import ctypes
import errno
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from bdstyler.burn import engine, linux
from bdstyler.burn.job import BurnOptions, DiscState, Drive
from bdstyler.burn.linux import LinuxTransport, SgIoHdr
from bdstyler.burn.mmc import Mmc
from bdstyler.burn.scsi import BUSY, ScsiError, TransportError
from bdstyler.burn.simulator import SimulatedDrive


class Kernel:
    """What Linux does with ``/dev/sr0``: opened, closed, and asked through ``SG_IO``."""

    def __init__(self, drive: SimulatedDrive) -> None:
        self.drive = drive
        self.descriptors: dict[int, bool] = {}  # descriptor -> opened for itself alone
        self.mounted = False  # a file system of the disc is mounted
        self.denied = False  # the user may not write to the device
        self.host_status = 0
        self.timeouts: list[int] = []
        self._next = 40

    def open(self, path: str, *, exclusive: bool) -> int:
        assert path == "/dev/sr0"
        if self.denied:
            raise linux._failure(path, PermissionError(errno.EACCES, "Permission denied"))
        if exclusive and (self.mounted or any(self.descriptors.values())):
            raise linux._failure(path, OSError(errno.EBUSY, "Device or resource busy"))
        self._next += 1
        self.descriptors[self._next] = exclusive
        return self._next

    def close(self, descriptor: int) -> None:
        del self.descriptors[descriptor]

    def ioctl(self, descriptor: int, request: int, header: SgIoHdr) -> None:
        assert descriptor in self.descriptors and request == linux.SG_IO
        assert header.interface_id == ord("S")
        self.timeouts.append(header.timeout)
        if self.host_status:
            header.host_status = self.host_status
            return
        cdb = ctypes.string_at(header.cmdp, header.cmd_len)
        size = int(header.dxfer_len)
        data_out = None
        if header.dxfer_direction == linux.SG_DXFER_TO_DEV:
            data_out = ctypes.string_at(header.dxferp, size)
        try:
            answer = self.drive.execute(
                cdb,
                data_in=size if header.dxfer_direction == linux.SG_DXFER_FROM_DEV else 0,
                data_out=data_out,
            )
        except ScsiError as exc:
            header.status = exc.status
            if exc.status != BUSY:
                sense = exc.sense
                fixed = bytes([0x70, 0, sense.key, 0, 0, 0, 0, 10, 0, 0, 0, 0, sense.asc])
                fixed += bytes([sense.ascq, 0, 0, 0, 0])
                ctypes.memmove(header.sbp, fixed, len(fixed))
                header.sb_len_wr = len(fixed)
                header.driver_status = linux.DRIVER_SENSE
            return
        if answer:
            ctypes.memmove(header.dxferp, answer, len(answer))
        header.resid = size - len(answer) if answer else 0


@pytest.fixture
def kernel(monkeypatch: pytest.MonkeyPatch) -> Kernel:
    """Linux, pretended: one simulated burner, ``/dev/sr0``; nobody to ask about sleep."""
    pretend = Kernel(SimulatedDrive(settle_polls=0))
    monkeypatch.setattr(linux, "_open", pretend.open)
    monkeypatch.setattr(linux, "_close", pretend.close)
    monkeypatch.setattr(linux, "_ioctl", pretend.ioctl)
    monkeypatch.setattr(linux.shutil, "which", lambda name: None)  # no systemd-inhibit
    return pretend


def block_devices(root: Path, **drives: tuple[str, str]) -> Path:
    """A pretend ``/sys/block``: each drive with its vendor and its model."""
    for name, (vendor, model) in drives.items():
        device = root / name / "device"
        device.mkdir(parents=True)
        (device / "vendor").write_text(f"{vendor}\n", encoding="ascii")
        (device / "model").write_text(f"{model}\n", encoding="ascii")
    (root / "sda").mkdir(exist_ok=True)  # a hard disk is no optical drive
    return root


class TestWhatLinuxDocuments:
    def test_the_request(self) -> None:
        assert linux.SG_IO == 0x2285
        assert (linux.SG_DXFER_NONE, linux.SG_DXFER_TO_DEV, linux.SG_DXFER_FROM_DEV) == (
            -1,
            -2,
            -3,
        )

    @pytest.mark.skipif(ctypes.sizeof(ctypes.c_void_p) != 8, reason="the 64-bit layout")
    def test_the_layout_of_the_header(self) -> None:
        assert ctypes.sizeof(SgIoHdr) == 88
        assert (SgIoHdr.cmd_len.offset, SgIoHdr.mx_sb_len.offset) == (8, 9)
        assert (SgIoHdr.dxfer_len.offset, SgIoHdr.dxferp.offset) == (12, 16)
        assert (SgIoHdr.cmdp.offset, SgIoHdr.sbp.offset, SgIoHdr.timeout.offset) == (24, 32, 40)
        assert (SgIoHdr.status.offset, SgIoHdr.sb_len_wr.offset) == (64, 67)
        assert (SgIoHdr.host_status.offset, SgIoHdr.driver_status.offset) == (68, 70)
        assert (SgIoHdr.resid.offset, SgIoHdr.duration.offset, SgIoHdr.info.offset) == (72, 76, 80)


class TestTheDrives:
    def test_the_optical_drives_are_listed_in_order(self, tmp_path: Path) -> None:
        root = block_devices(
            tmp_path,
            sr10=("ASUS", "BW-16D1HT"),
            sr0=("HL-DT-ST", "BD-RE BU40N"),
            sr1=("", "Virtual CD"),
        )
        assert linux.drives(root) == [
            Drive("/dev/sr0", "HL-DT-ST BD-RE BU40N", "/dev/sr0"),
            Drive("/dev/sr1", "Virtual CD", "/dev/sr1"),
            Drive("/dev/sr10", "ASUS BW-16D1HT", "/dev/sr10"),
        ]

    def test_a_machine_without_an_optical_drive(self, tmp_path: Path) -> None:
        assert linux.drives(block_devices(tmp_path)) == []
        assert linux.drives(tmp_path / "absent") == []

    def test_what_a_command_may_carry(self, tmp_path: Path) -> None:
        queue = tmp_path / "sr0" / "queue"
        queue.mkdir(parents=True)
        assert linux._max_transfer("/dev/sr0", tmp_path) == 64 * 1024  # not told
        (queue / "max_sectors_kb").write_text("120\n", encoding="ascii")
        assert linux._max_transfer("/dev/sr0", tmp_path) == 120 * 1024
        (queue / "max_sectors_kb").write_text("1\n", encoding="ascii")
        assert linux._max_transfer("/dev/sr0", tmp_path) == 64 * 1024  # less than a sector


class TestTheCommands:
    def test_what_the_drive_answers_comes_back(self, kernel: Kernel) -> None:
        transport = linux.open_drive(Drive("/dev/sr0", "x", "/dev/sr0"))
        identity = Mmc(transport).inquiry()
        assert (identity.vendor, identity.product) == ("BDSTYLER", "SIMULATED BD-R")
        transport.close()
        assert kernel.descriptors == {}

    def test_what_the_drive_refuses_comes_back_as_its_sense(self, kernel: Kernel) -> None:
        kernel.drive.loaded = False
        transport = LinuxTransport("/dev/sr0")
        with pytest.raises(ScsiError) as refusal:
            Mmc(transport).test_unit_ready()
        assert refusal.value.sense.no_medium
        transport.close()

    def test_the_time_given_to_a_command_is_in_milliseconds(self, kernel: Kernel) -> None:
        transport = LinuxTransport("/dev/sr0")
        transport.execute(bytes(6), timeout=200.0)
        transport.execute(bytes(6), timeout=0.2)
        assert kernel.timeouts == [200_000, 1000]
        transport.close()

    def test_a_command_that_the_adapter_did_not_carry(self, kernel: Kernel) -> None:
        kernel.host_status = 0x03
        transport = LinuxTransport("/dev/sr0")
        with pytest.raises(TransportError, match="command timed out"):
            transport.execute(bytes(6))
        transport.close()

    def test_a_command_is_checked_before_it_is_sent(self, kernel: Kernel) -> None:
        transport = LinuxTransport("/dev/sr0")
        with pytest.raises(ValueError, match="one way only"):
            transport.execute(bytes(10), data_in=8, data_out=b"12345678")
        with pytest.raises(ValueError, match="6 to 16 bytes"):
            transport.execute(bytes(17))
        transport.close()
        with pytest.raises(TransportError, match="closed"):
            transport.execute(bytes(6))

    def test_a_short_answer_is_cut_where_it_ends(self) -> None:
        header = SgIoHdr()
        header.resid = 28
        data = (ctypes.c_ubyte * 36)(*range(36))
        assert linux._answer("/dev/sr0", bytes(6), header, b"", data, 36) == bytes(range(8))

    def test_a_busy_drive(self) -> None:
        header = SgIoHdr()
        header.status = BUSY
        with pytest.raises(ScsiError) as refusal:
            linux._answer("/dev/sr0", bytes(6), header, b"", None, 0)
        assert refusal.value.busy


class TestTheClaim:
    def test_the_drive_is_opened_for_bdstyler_alone_then_given_back(self, kernel: Kernel) -> None:
        transport = LinuxTransport("/dev/sr0")
        assert list(kernel.descriptors.values()) == [False]
        transport.claim()
        assert list(kernel.descriptors.values()) == [True]
        transport.claim()  # twice is once
        Mmc(transport).test_unit_ready()  # the commands go on
        transport.release()
        assert list(kernel.descriptors.values()) == [False]
        transport.close()
        assert kernel.descriptors == {}

    def test_a_disc_that_is_mounted(self, kernel: Kernel) -> None:
        kernel.mounted = True
        transport = LinuxTransport("/dev/sr0")
        with pytest.raises(TransportError) as refusal:
            transport.claim()
        assert refusal.value.in_use
        Mmc(transport).test_unit_ready()  # the drive can still be looked at
        transport.close()

    def test_a_disc_that_the_desktop_mounted_is_unmounted(
        self, kernel: Kernel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ran: list[list[str]] = []

        def udisksctl(command: list[str]) -> int:
            ran.append(command)
            kernel.mounted = False
            return 0

        monkeypatch.setattr(
            linux.shutil,
            "which",
            lambda name: "/usr/bin/udisksctl" if name == "udisksctl" else None,
        )
        monkeypatch.setattr(linux, "_run", udisksctl)
        kernel.mounted = True
        transport = LinuxTransport("/dev/sr0")
        transport.claim()
        assert ran == [["/usr/bin/udisksctl", "unmount", "--no-user-interaction", "-b", "/dev/sr0"]]
        assert list(kernel.descriptors.values()) == [True]
        transport.close()

    @pytest.mark.parametrize("answer", [1, OSError("no such program"), "timeout"])
    def test_a_disc_that_stays_mounted(
        self, kernel: Kernel, monkeypatch: pytest.MonkeyPatch, answer: object
    ) -> None:
        def udisksctl(command: list[str]) -> int:
            if answer == "timeout":
                raise subprocess.TimeoutExpired(command, 30.0)
            if isinstance(answer, OSError):
                raise answer
            return int(str(answer))  # its files are open: the disc stays

        monkeypatch.setattr(linux.shutil, "which", lambda name: f"/usr/bin/{name}")
        monkeypatch.setattr(linux, "_run", udisksctl)
        kernel.mounted = True
        transport = LinuxTransport("/dev/sr0")
        with pytest.raises(TransportError) as refusal:
            transport.claim()
        assert refusal.value.in_use
        Mmc(transport).test_unit_ready()
        transport.close()

    def test_a_drive_that_is_free_is_not_unmounted(
        self, kernel: Kernel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(linux, "_run", lambda command: pytest.fail("nothing to unmount"))
        transport = LinuxTransport("/dev/sr0")
        transport.claim()
        transport.close()

    def test_a_device_that_the_user_may_not_write_to(self, kernel: Kernel) -> None:
        kernel.denied = True
        with pytest.raises(TransportError) as refusal:
            LinuxTransport("/dev/sr0")
        assert refusal.value.denied and "« cdrom »" in str(refusal.value)

    def test_the_session_is_asked_not_to_sleep_during_the_claim(
        self, kernel: Kernel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        started: list[list[str]] = []
        ended: list[str] = []

        class Pipe:
            def close(self) -> None:
                ended.append("pipe closed")

        class Inhibitor:
            stdin = Pipe()

            def terminate(self) -> None:
                ended.append("terminated")

            def wait(self, timeout: float | None = None) -> int:
                ended.append("waited for")
                return 0

        def popen(command: list[str], **options: object) -> Inhibitor:
            started.append(command)
            # a pipe that BDStyler alone writes to: the request cannot outlive BDStyler
            assert options["stdin"] is subprocess.PIPE
            return Inhibitor()

        monkeypatch.setattr(linux.shutil, "which", lambda name: f"/usr/bin/{name}")
        monkeypatch.setattr(linux.subprocess, "Popen", popen)
        transport = LinuxTransport("/dev/sr0")
        transport.claim()
        assert started[0][0] == "/usr/bin/systemd-inhibit"
        assert "--what=sleep:idle" in started[0] and started[0][-1] == "cat" and ended == []
        transport.close()
        assert ended == ["pipe closed", "waited for"]  # it ended by itself: nothing to end
        transport.close()
        assert ended == ["pipe closed", "waited for"]  # and it is ended once

    def test_a_request_that_does_not_end_by_itself_is_ended(
        self, kernel: Kernel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ended: list[str] = []

        class Stubborn:
            stdin = None

            def terminate(self) -> None:
                ended.append("terminated")

            def wait(self, timeout: float | None = None) -> int:
                if not ended:
                    raise subprocess.TimeoutExpired("systemd-inhibit", timeout or 0.0)
                ended.append("waited for")
                return -15

        monkeypatch.setattr(linux.shutil, "which", lambda name: f"/usr/bin/{name}")
        monkeypatch.setattr(linux.subprocess, "Popen", lambda command, **options: Stubborn())
        transport = LinuxTransport("/dev/sr0")
        transport.claim()
        transport.release()  # which says nothing of it: the burn is over all the same
        assert ended == ["terminated", "waited for"]
        Mmc(transport).test_unit_ready()
        transport.close()

    def test_without_systemd_nobody_is_asked(self, kernel: Kernel) -> None:
        assert linux._keep_awake() is None
        transport = LinuxTransport("/dev/sr0")
        transport.claim()  # and the claim goes on without it
        transport.close()


class TestABurnThroughLinux:
    def test_the_whole_burn(self, kernel: Kernel, tmp_path: Path) -> None:
        image = tmp_path / "image.iso"
        image.write_bytes(bytes(range(256)) * 8 * 70 + b"end")
        root = block_devices(tmp_path / "sys", sr0=("BDSTYLER", "SIMULATED BD-R"))
        backend = engine.MmcBackend(lambda: linux.drives(root), linux.open_drive)
        (drive,) = backend.drives()
        assert drive.label == "/dev/sr0 — BDSTYLER SIMULATED BD-R"
        assert backend.disc(drive).state is DiscState.BLANK
        report = backend.burn(image, drive, BurnOptions())
        assert report.verified is True and report.closed and report.ejected
        data = image.read_bytes()
        assert kernel.drive.image == data + bytes(-len(data) % 2048)
        assert kernel.descriptors == {}


def pretend_inhibit(folder: Path) -> Path:
    """A ``systemd-inhibit`` that does with its command what the real one does — it runs it on
    its own input and ends with it — and that says in a file when that is over."""
    script = folder / "systemd-inhibit"
    script.write_text(
        '#!/bin/sh\nfor last; do :; done\n"$last"\necho over > "$BDSTYLER_TEST_OVER"\n',
        encoding="ascii",
        newline="\n",
    )
    script.chmod(0o755)
    return script


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script stands for systemd-inhibit")
class TestTheRequestNotToSleepWithRealPrograms:
    """A real pipe and real programs, where there is a shell: only ``systemd-inhibit`` itself
    is replaced, by a script that runs its command as it does."""

    def test_it_holds_until_bdstyler_ends_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        over = tmp_path / "over"
        script = pretend_inhibit(tmp_path)
        monkeypatch.setenv("BDSTYLER_TEST_OVER", str(over))
        monkeypatch.setattr(linux.shutil, "which", lambda name: str(script))
        program = linux._keep_awake()
        assert program is not None
        try:
            time.sleep(0.3)
            assert program.poll() is None and not over.exists()  # it holds
        finally:
            linux._let_sleep(program)
        assert program.poll() == 0 and over.exists()

    def test_it_ends_with_bdstyler(self, tmp_path: Path) -> None:
        # a BDStyler that dies in the middle of a burn ends nothing itself: the machine must
        # not stay awake for it
        over = tmp_path / "over"
        script = pretend_inhibit(tmp_path)
        code = (
            "import sys, time\n"
            "from bdstyler.burn import linux\n"
            "linux.shutil.which = lambda name: sys.argv[1]\n"
            "program = linux._keep_awake()\n"
            "print('held' if program is not None else 'nobody', flush=True)\n"
            "time.sleep(120)\n"
        )
        with subprocess.Popen(
            [sys.executable, "-c", code, str(script)],
            stdout=subprocess.PIPE,
            text=True,
            env={**os.environ, "BDSTYLER_TEST_OVER": str(over)},
        ) as holder:
            try:
                assert holder.stdout is not None
                assert holder.stdout.readline().strip() == "held"
                time.sleep(0.3)
                assert not over.exists()  # held for as long as BDStyler lives
            finally:
                holder.kill()  # no time left to end anything
        deadline = time.monotonic() + 30.0
        while not over.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert over.exists()
