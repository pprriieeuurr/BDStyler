"""``Series``: the copies that one "Burn" of the dialog makes in a row — how many are done, which
one comes, and when the disc in the drive is the one of the next (no Qt: the dialog owns one)."""

from __future__ import annotations

from bdstyler.burn import BurnReport, Disc, DiscState, Drive
from bdstyler.gui.burn_series import Series

DRIVE = Drive("sim:0", "BDSTYLER SIMULATED 0", "S:")
MAKE = "BDSTYL-SIM-000"
OTHER_MAKE = "CMCMAG-BA5-000"


def report(*, closed: bool = True, media_id: str = MAKE) -> BurnReport:
    return BurnReport(DRIVE, 2048, 1.0, 2.0, media_id=media_id, closed=closed)


def disc(state: DiscState, media_id: str = MAKE) -> Disc:
    return Disc(state, media_id=media_id)


class TestTheCopies:
    def test_a_single_disc_is_not_a_series(self) -> None:
        series = Series(1, DRIVE)
        assert (series.number, series.done) == (1, 0)
        assert series.last and not series.several and not series.waiting
        assert series.burned(report()) is False
        assert series.done == 1 and not series.waiting

    def test_the_copies_follow_one_another(self) -> None:
        series = Series(3, DRIVE)
        assert series.several and not series.last and not series.waiting
        assert series.burned(report()) is True
        assert (series.done, series.number) == (1, 2) and series.waiting and not series.last
        series.start()
        assert not series.waiting
        assert series.burned(report()) is True
        assert (series.done, series.number) == (2, 3) and series.last
        series.start()
        assert series.burned(report()) is False  # the last copy ends the series
        assert series.done == 3 and not series.waiting

    def test_a_disc_that_the_drive_did_not_close_is_not_a_copy(self) -> None:
        series = Series(3, DRIVE)
        assert series.burned(report(closed=False)) is False
        assert series.done == 0 and not series.waiting and series.number == 1
        assert series.burned(report()) is True
        assert series.burned(report(closed=False)) is False
        assert series.done == 1 and series.number == 2

    def test_the_series_is_tied_to_its_drive(self) -> None:
        assert Series(2, DRIVE).drive is DRIVE


class TestTheDiscOfTheNextCopy:
    def test_nothing_is_awaited_before_a_copy_is_burned(self) -> None:
        series = Series(3, DRIVE)
        assert series.changed  # nothing is awaited: the disc in the drive is the first one
        assert series.seen(disc(DiscState.NO_DISC)) is False
        assert series.seen(disc(DiscState.BLANK, OTHER_MAKE)) is False

    def test_the_disc_just_burned_is_not_the_next_one(self) -> None:
        series = Series(3, DRIVE)
        series.burned(report())
        assert not series.changed
        for state in (DiscState.NOT_BLANK, DiscState.OVERWRITABLE, DiscState.BLANK):
            assert series.seen(disc(state)) is False
        assert not series.changed  # still the same disc, as far as the drive says

    def test_the_drive_seen_empty_proves_the_change(self) -> None:
        series = Series(3, DRIVE)
        series.burned(report())
        assert series.seen(disc(DiscState.NO_DISC)) is False  # nothing to burn in an empty drive
        assert series.changed
        assert series.seen(disc(DiscState.BLANK)) is True
        assert series.seen(disc(DiscState.OVERWRITABLE)) is True  # a BD-RE, which may hold data
        assert series.seen(disc(DiscState.NOT_BLANK)) is False  # one that cannot be burned

    def test_a_disc_of_another_make_is_the_next_one_by_itself(self) -> None:
        series = Series(3, DRIVE)
        series.burned(report())
        assert series.seen(disc(DiscState.BLANK, OTHER_MAKE)) is True and series.changed

    def test_a_disc_that_was_refused_must_leave_the_drive_first(self) -> None:
        series = Series(3, DRIVE)
        series.burned(report())
        series.seen(disc(DiscState.NO_DISC))
        assert series.seen(disc(DiscState.OVERWRITABLE)) is True  # the user said no
        series.await_another()
        assert not series.changed
        assert series.seen(disc(DiscState.OVERWRITABLE)) is False  # not asked again
        assert series.seen(disc(DiscState.NO_DISC)) is False
        assert series.seen(disc(DiscState.OVERWRITABLE)) is True  # taken out and put back

    def test_starting_a_copy_ends_the_wait(self) -> None:
        series = Series(3, DRIVE)
        series.burned(report())
        series.seen(disc(DiscState.NO_DISC))
        series.start()
        assert series.changed and not series.waiting
        assert series.seen(disc(DiscState.BLANK)) is False
        series.burned(report())  # the next wait is a new one
        assert not series.changed
