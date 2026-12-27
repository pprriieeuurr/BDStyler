"""What a burn is asked and what it answers (``bdstyler.burn.job``), and what burns on each
system (``bdstyler.burn.backend``)."""

from __future__ import annotations

import inspect
import subprocess
import sys
from pathlib import Path

import pytest

from bdstyler import burn, i18n
from bdstyler.burn import engine, macos
from bdstyler.burn.job import (
    FASTEST_KBPS,
    Backend,
    BurnCancelled,
    BurnError,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    VerifyCancelled,
    VerifyReport,
    automatic_speed,
    find_drive,
    format_speed,
    speed_of,
)
from bdstyler.tasks import OperationCancelled, ToolError

BU40N = (26976, 17984, 8992)  # what the drive of the trials offers for a BD-R: 6×, 4×, 2×
DRIVE = Drive("\\\\?\\usbstor#cdrom", "HL-DT-ST BD-RE BU40N", "D:")


class TestTheSpeed:
    def test_by_itself_a_burn_does_not_exceed_2x(self) -> None:
        assert automatic_speed(BU40N) == 8992
        assert automatic_speed((53952, 35968, 26976, 17984, 8992)) == 8992
        assert automatic_speed((8992,)) == 8992
        assert automatic_speed((17984, 9261)) == 9261  # a 2× rounded up by its drive

    def test_a_drive_that_only_goes_faster_is_asked_its_slowest_speed(self) -> None:
        assert automatic_speed((53952, 35968)) == 35968

    def test_a_drive_that_offers_nothing(self) -> None:
        assert automatic_speed(()) is None

    @pytest.mark.parametrize(
        ("kbps", "text"),
        [(8992, "2×"), (17984, "4×"), (26976, "6×"), (11240, "2,5×"), (4496, "1×")],
    )
    def test_a_speed_is_shown_as_a_multiple(self, kbps: int, text: str) -> None:
        assert format_speed(kbps) == text

    def test_the_decimal_mark_follows_the_language(self) -> None:
        i18n.install("en")
        try:
            assert format_speed(11240) == "2.5×"
        finally:
            i18n.install("fr")

    def test_a_multiple_asks_for_the_speed_that_drives_give_it(self) -> None:
        # the "4×" of a drive is a little more than four times the nominal speed
        for factor, offered in ((2, 8992), (4, 17984), (6, 26976)):
            assert speed_of(factor) >= offered
            assert max(speed for speed in BU40N if speed <= speed_of(factor)) == offered
        assert max(BU40N) < FASTEST_KBPS


class TestTheDrive:
    def test_its_label(self) -> None:
        assert DRIVE.label == "D: — HL-DT-ST BD-RE BU40N"
        assert Drive("/dev/sr0", "", "/dev/sr0").label == "/dev/sr0"
        assert Drive("IOService:/x", "MATSHITA BD-MLT").label == "MATSHITA BD-MLT"
        assert Drive("IOService:/x", "").label == "IOService:/x"

    def test_its_key_is_where_the_user_knows_it_else_who_it_says_it_is(self) -> None:
        assert DRIVE.key == "D:"
        assert Drive("/dev/sr0", "ASUS BW-16D1HT", "/dev/sr0").key == "/dev/sr0"
        assert Drive("IOService:/x", "MATSHITA BD-MLT").key == "MATSHITA BD-MLT"
        assert Drive("IOService:/x", "").key == ""  # nothing that names it from one day to the next

    def test_its_key_is_never_its_address(self) -> None:
        assert DRIVE.address not in {DRIVE.key, DRIVE.name}
        assert Drive("\\\\?\\cdrom0", "", "").key == ""

    @pytest.mark.parametrize(
        "text", ["D:", "d:", "D", "d", " D: ", DRIVE.address, "hl-dt-st bd-re bu40n", DRIVE.name]
    )
    def test_the_user_can_name_it_in_any_of_its_ways(self, text: str) -> None:
        assert DRIVE.matches(text)

    @pytest.mark.parametrize("text", ["", "   ", "E:", "DD", ":", "BU40N", "HL-DT-ST"])
    def test_a_name_that_is_not_one_of_its_own_names_does_not_match(self, text: str) -> None:
        assert not DRIVE.matches(text)

    def test_a_drive_without_a_location_is_named_by_its_name_only(self) -> None:
        drive = Drive("IOService:/x", "MATSHITA BD-MLT")
        assert drive.matches("matshita bd-mlt") and not drive.matches("")
        assert not drive.matches(":")  # the empty location stripped of its colon is no name

    def test_the_key_of_a_drive_finds_it_again(self) -> None:
        other = Drive("/dev/sr1", "ASUS BW-16D1HT", "/dev/sr1")
        nameless = Drive("IOService:/x", "MATSHITA BD-MLT")
        for drive in (DRIVE, other, nameless):
            assert find_drive([other, nameless, DRIVE], drive.key) is drive

    def test_a_drive_that_is_gone_is_not_found(self) -> None:
        assert find_drive([DRIVE], "E:") is None
        assert find_drive([], "D:") is None

    @pytest.mark.parametrize("key", [None, "", "  "])
    def test_no_key_finds_no_drive(self, key: str | None) -> None:
        assert find_drive([DRIVE, Drive("IOService:/x", "")], key) is None

    def test_the_first_drive_that_the_key_names_is_found(self) -> None:
        twin = Drive("/dev/sr9", DRIVE.name, "E:")
        assert find_drive([twin, DRIVE], DRIVE.name) is twin  # the name does not tell them apart
        assert find_drive([twin, DRIVE], "D:") is DRIVE  # the location does


class TestTheDisc:
    def test_a_blank_disc_can_be_burned(self) -> None:
        disc = Disc(DiscState.BLANK, "BD-R", 25_025_314_816, "CMCMAG-BA5-000", BU40N)
        assert disc.ready
        assert disc.describe() == "BD-R vierge, 25,0 Go (CMCMAG-BA5-000)"
        assert disc.obstacle(24_000_000_000) is None

    def test_an_image_that_does_not_fit(self) -> None:
        disc = Disc(DiscState.BLANK, "BD-R", 25_025_314_816)
        assert disc.obstacle(26_000_000_000) == (
            "L'image (26,00 Go) ne tient pas sur le disque (25,03 Go)."
        )

    @pytest.mark.parametrize(
        ("disc", "said"),
        [
            (Disc(DiscState.NO_DISC), "Aucun disque dans le graveur."),
            (
                Disc(DiscState.NOT_READY),
                "Le graveur n'est pas prêt : il examine peut-être son disque.",
            ),
            (
                Disc(DiscState.NOT_BLANK, "BD-R"),
                "Le BD-R du graveur a déjà été gravé : il faut un disque vierge ou réinscriptible.",
            ),
            (
                Disc(DiscState.NOT_BLANK),
                "Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible.",
            ),
            (
                Disc(DiscState.UNSUPPORTED, "DVD-RAM"),
                "Le disque du graveur est un DVD-RAM : BDStyler grave les BD-R, les BD-RE, les "
                "DVD±R et les DVD±RW.",
            ),
            (
                Disc(DiscState.UNSUPPORTED),
                "Le disque du graveur n'est ni un BD ni un DVD enregistrable.",
            ),
            (
                Disc(DiscState.NOT_A_BURNER, "BD-ROM"),
                "Ce lecteur ne grave ni les disques Blu-ray ni les DVD.",
            ),
        ],
    )
    def test_what_cannot_be_burned_says_why(self, disc: Disc, said: str) -> None:
        assert not disc.ready
        assert disc.describe() == said
        assert disc.obstacle(1) == said

    def test_a_disc_that_the_system_checks_itself(self) -> None:
        disc = Disc(DiscState.UNKNOWN)
        assert disc.ready and disc.obstacle(10**15) is None


class TestTheReport:
    @staticmethod
    def report(**changes: object) -> BurnReport:
        values: dict[str, object] = {
            "drive": DRIVE,
            "size": 1_800_000_000,
            "write_seconds": 100.0,
            "total_seconds": 187.4,
            "verified": True,
        }
        return BurnReport(**{**values, **changes})  # type: ignore[arg-type]

    def test_a_disc_that_was_checked(self) -> None:
        report = self.report()
        assert report.summary() == "Disque gravé et vérifié : il est identique à l'image."
        assert report.duration() == "Durée : 3 min 07 s"
        assert report.average_kbps == pytest.approx(18_000)

    def test_a_disc_that_was_not_checked(self) -> None:
        assert self.report(verified=None).summary() == "Disque gravé (non vérifié)."

    def test_a_disc_that_the_drive_could_not_close(self) -> None:
        assert self.report(closed=False).summary() == (
            "Disque gravé et vérifié : il est identique à l'image. Le graveur n'a toutefois pas "
            "pu fermer le disque : certains lecteurs peuvent le refuser."
        )

    def test_a_burn_that_took_no_time(self) -> None:
        assert self.report(write_seconds=0.0).average_kbps == 0.0


class TestTheCheckReport:
    @staticmethod
    def report(**changes: object) -> VerifyReport:
        values: dict[str, object] = {"drive": DRIVE, "size": 1_800_000_000, "seconds": 187.4}
        return VerifyReport(**{**values, **changes})  # type: ignore[arg-type]

    def test_a_disc_that_is_identical_to_its_image(self) -> None:
        report = self.report()
        assert report.summary() == "Disque vérifié : il est identique à l'image."
        assert report.duration() == "Durée : 3 min 07 s"
        assert report.media_id == "" and not report.ejected

    def test_a_disc_that_holds_more_than_the_image_says_what_was_compared(self) -> None:
        report = self.report(disc_size=23_652_352_000)
        assert report.summary() == (
            "Disque vérifié : l'image (1,80 Go) se retrouve à l'identique sur le disque, qui "
            "contient 23,65 Go ; le reste n'a pas été comparé."
        )
        i18n.install("en")
        try:
            assert report.summary() == (
                "Disc verified: the image (1.80 GB) is found identical on the disc, which holds "
                "23.65 GB; the rest was not compared."
            )
        finally:
            i18n.install(None)

    def test_a_check_that_took_no_time(self) -> None:
        assert self.report(seconds=-0.2).duration() == "Durée : 0 min 00 s"

    def test_the_words_follow_the_language(self) -> None:
        i18n.install("en")
        try:
            assert self.report().summary() == "Disc verified: it is identical to the image."
            assert self.report().duration() == "Duration: 3 min 07 s"
        finally:
            i18n.install(None)


class TestTheErrors:
    def test_a_failure_says_what_is_left_of_the_disc(self) -> None:
        assert not BurnError("pas de disque").written
        lost = BurnError("erreur d'écriture", written=True)
        assert lost.written and str(lost) == "erreur d'écriture"
        assert isinstance(lost, ToolError)  # shown to the user as any failure of a tool

    def test_a_stop_says_what_is_left_of_the_disc(self) -> None:
        before = BurnCancelled(written=False)
        during = BurnCancelled(written=True)
        after = BurnCancelled(written=True, complete=True)
        assert isinstance(before, OperationCancelled)
        assert before.describe() == "Gravure annulée avant d'écrire : le disque n'a pas été touché."
        assert during.describe() == (
            "Gravure interrompue : le disque est incomplet et ne peut plus servir."
        )
        assert after.describe() == (
            "Vérification interrompue : le disque est gravé, mais n'a pas été relu."
        )

    def test_the_stop_of_a_check_says_that_nothing_was_written(self) -> None:
        stop = VerifyCancelled()
        assert isinstance(stop, BurnCancelled)  # what stops a burn stops a check
        assert not stop.written and not stop.complete and not stop.rewritable
        assert stop.describe() == (
            "Vérification interrompue : rien n'a été écrit, le disque n'a pas été touché."
        )


class TestWhatBurnsOnEachSystem:
    """The fixture ``no_real_drive`` replaces ``burn.backend`` for every test: the real one is
    reached through the function that it replaced."""

    @pytest.fixture
    def backend(self, monkeypatch: pytest.MonkeyPatch) -> object:
        monkeypatch.undo()  # the real function; none of these tests opens a drive
        return burn.backend

    def test_windows_and_linux_command_the_drive(self, backend: object) -> None:
        assert callable(backend)
        assert isinstance(backend("win32"), engine.MmcBackend)
        assert isinstance(backend("linux"), engine.MmcBackend)

    def test_macos_follows_hdiutil(self, backend: object) -> None:
        assert callable(backend)
        assert isinstance(backend("darwin"), macos.HdiutilBackend)

    def test_elsewhere_only_the_tool_of_the_system_burns(self, backend: object) -> None:
        assert callable(backend)
        assert backend("freebsd14") is None and backend("sunos5") is None

    @pytest.mark.parametrize("backend", [engine.MmcBackend, macos.HdiutilBackend])
    def test_every_backend_reads_a_disc_as_the_protocol_says(self, backend: type) -> None:
        # Backend is no runtime protocol: what makes a backend one is read from the classes
        wanted = inspect.signature(Backend.verify)
        given = inspect.signature(backend.verify)
        assert list(given.parameters) == list(wanted.parameters)
        assert [(p.name, p.kind, p.default) for p in given.parameters.values()] == [
            (p.name, p.kind, p.default) for p in wanted.parameters.values()
        ]

    def test_the_name_of_the_engine(self) -> None:
        assert "Windows" in burn.backend_name("win32")
        assert "SG_IO" in burn.backend_name("linux")
        assert "hdiutil" in burn.backend_name("darwin")
        assert burn.backend_name("freebsd14") == ""

    def test_no_test_reaches_a_real_drive(self, no_real_drive: list[str]) -> None:
        from bdstyler.burn import linux, windows

        assert burn.backend() is None
        for door in (windows._kernel32, windows._cfgmgr32, linux._ioctl, macos._run):
            with pytest.raises(AssertionError, match="optical drive"):
                door()
        assert no_real_drive == [
            "bdstyler.burn.windows._kernel32",
            "bdstyler.burn.windows._cfgmgr32",
            "bdstyler.burn.linux._ioctl",
            "bdstyler.burn.macos._run",
        ]
        no_real_drive.clear()  # reached on purpose: the test must not fail at its end for it

    def test_every_module_is_imported_on_every_system_and_without_qt(self) -> None:
        # the command line burns without Qt, and the tests of a system read the code of the others
        folder = Path(burn.__file__).parent
        names = sorted(path.stem for path in folder.glob("*.py") if path.stem != "__init__")
        assert {"engine", "linux", "macos", "readback", "windows", "system_tool"} <= set(names)
        code = (
            "import sys\n"
            + "".join(f"import bdstyler.burn.{name}\n" for name in names)
            + "print(','.join(m for m in ('PySide6', 'bdmvkit', 'udfkit') if m in sys.modules))\n"
        )
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stderr
        assert done.stdout.strip() == ""
