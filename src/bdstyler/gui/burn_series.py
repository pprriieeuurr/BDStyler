"""The copies that one "Burn" of the dialog makes in a row: how many are burned, and when the disc
of the next one is in the drive.

A copy is burned as any disc is. What the series adds is the rule that the disc that was just
burned is never burned again, by mistake, in the place of the next one: a BD-R that is closed is
not blank, but a BD-RE holds the copy and may be erased. The drive never says "this is another
disc", so the series follows what the looks at the drive show (:class:`~bdstyler.burn.MediaChange`):
the next disc is the one that comes after the drive was seen empty, or after another make of disc.

No Qt: the dialog (:mod:`.burn_dialog`) owns a series and asks it.
"""

from __future__ import annotations

from bdstyler.burn import BurnReport, Disc, Drive, MediaChange, next_disc_ok

__all__ = ["Series"]


class Series:
    """``copies`` discs burned one after the other, on ``drive``, from the same image.

    ``done`` copies are burned and closed; :attr:`number` is the one that is burned now, or that
    is awaited. After a copy that leaves more to burn, the series :attr:`waits` for a disc that is
    not the one just burned: :meth:`seen` follows what the drive holds, and says when it is there.
    """

    def __init__(self, copies: int, drive: Drive) -> None:
        self.copies = copies
        self.drive = drive
        self.done = 0
        self._media: MediaChange | None = None

    @property
    def number(self) -> int:
        """The copy that is burned now, or awaited (1 for the first)."""
        return self.done + 1

    @property
    def last(self) -> bool:
        """It is the last copy: the disc is ejected only if the user asked."""
        return self.number >= self.copies

    @property
    def several(self) -> bool:
        """The series has more than one copy: it says so, where a single disc does not."""
        return self.copies > 1

    @property
    def waiting(self) -> bool:
        """A copy was burned, and the disc of the next one is awaited."""
        return self._media is not None

    def burned(self, report: BurnReport) -> bool:
        """A copy has been burned; ``True``: the series goes on and waits for the next disc. A
        disc that the drive did not close is not a copy, and ends the series."""
        if not report.closed:
            return False
        self.done += 1
        if self.done >= self.copies:
            return False
        self._media = MediaChange(report.media_id)
        return True

    def seen(self, disc: Disc) -> bool:
        """The drive holds ``disc`` now. ``True``: it is the disc of the next copy — another than
        the one just burned (:func:`~bdstyler.burn.next_disc_ok`), on which a burn may start; a
        BD-RE that holds data still has to be agreed to. Every look at the drive must be told,
        whatever it shows: the proof of a change is often a look at the open tray."""
        return self._media is not None and next_disc_ok(disc, self._media)

    @property
    def changed(self) -> bool:
        """The disc was changed since the last copy was burned (nothing awaited: it was)."""
        return self._media is None or self._media.changed

    def await_another(self) -> None:
        """The disc in the drive was refused: another is awaited, the one that was refused having
        to leave the drive first. Only the drive seen empty says that it did: the refused disc may
        be of another make than the one just burned."""
        self._media = MediaChange()

    def start(self) -> None:
        """The disc of the next copy is being burned: nothing is awaited any more."""
        self._media = None
