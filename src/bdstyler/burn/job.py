"""What a burn is asked, and what it answers: the drive, its disc, the options, the report.

These are the words that the interface, the command line and the burning engines share. A
:class:`Backend` is what burns on one system: the MMC engine of BDStyler (:mod:`.engine`) through
the SCSI commands of Windows or Linux, or ``hdiutil`` on macOS (:mod:`.macos`).

No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from bdstyler.i18n import format_decimal, format_size, tr
from bdstyler.tasks import OperationCancelled, TaskContext, ToolError

__all__ = [
    "BD_1X_BYTES",
    "DVD_1X_BYTES",
    "FASTEST_KBPS",
    "MAX_COPIES",
    "PRUDENT_DVD_KBPS",
    "PRUDENT_KBPS",
    "Backend",
    "BurnCancelled",
    "BurnError",
    "BurnOptions",
    "BurnReport",
    "Disc",
    "DiscState",
    "Drive",
    "MediaChange",
    "VerifyCancelled",
    "VerifyReport",
    "automatic_speed",
    "find_drive",
    "format_duration",
    "format_speed",
    "next_disc_ok",
    "nominal_speed",
    "speed_of",
    "why_not_next",
]

#: Bytes per second of the nominal speed of a Blu-ray disc, "1×" (36 Mbit/s).
BD_1X_BYTES = 4_495_625
#: Bytes per second of the nominal speed of a DVD, "1×" (11.08 Mbit/s).
DVD_1X_BYTES = 1_385_000


#: Thousands of bytes per second that a burn of a Blu-ray disc does not exceed by itself: 2×,
#: and what drives round it to.
PRUDENT_KBPS = 9_300
#: The same for a DVD: 4×, the speed that players are usually said to read best (never tried
#: by BDStyler).
PRUDENT_DVD_KBPS = 5_700
#: A speed that no drive reaches: asked for, it means the fastest one of the drive.
FASTEST_KBPS = 1_000_000
#: Most discs that one burn burns in a row (the copies of the command line and of the dialog).
MAX_COPIES = 99


def nominal_speed(kind: str) -> int:
    """Bytes per second of "1×" on a disc of ``kind`` ("DVD+R", "BD-RE"…): the multiples that
    a DVD and a Blu-ray disc name are not the same speeds."""
    return DVD_1X_BYTES if kind.startswith("DVD") else BD_1X_BYTES


def speed_of(factor: float, kind: str = "") -> int:
    """Thousands of bytes per second of a multiple of the nominal speed of a disc of ``kind``,
    with what drives add when they round theirs: the "4×" of a BD-R is asked by
    ``speed_of(4)``."""
    return round(factor * nominal_speed(kind) / 1000 * 1.03)


def automatic_speed(speeds: Sequence[int], kind: str = "") -> int | None:
    """The speed of a burn when none is asked: the fastest one that the drive offers up to 2×
    (up to 4× on a DVD), the slowest one when all are faster; ``None`` when the drive offers
    none.

    The top speed of a drive is the one it can reach, not the one it does well. The drive of
    the trials (an HL-DT-ST BU40N) wrote a BD-R at its 6×, then took minutes to close it, did
    not record the closing, and stopped answering when asked to write on at that speed. Asked
    for 4×, it burned four BD-R well, then refused the first sector of three others of the same
    make, none of which could be used once burned after the refusal (docs/QUALIFICATION.md §2);
    at 2× it burned every BD-RE of the trials. A disc that is written once deserves the careful
    speed: the fast ones are for who asks for them.
    """
    if not speeds:
        return None
    limit = PRUDENT_DVD_KBPS if kind.startswith("DVD") else PRUDENT_KBPS
    prudent = [speed for speed in speeds if speed <= limit]
    return max(prudent) if prudent else min(speeds)


def format_speed(kbps: float, kind: str = "") -> str:
    """A writing speed as a multiple of the nominal one of a disc of ``kind``: "4×", "2,5×"."""
    factor = kbps * 1000 / nominal_speed(kind)
    decimals = 0 if abs(factor - round(factor)) < 0.08 else 1
    return tr("{factor}×").format(factor=format_decimal(factor, decimals))


@dataclass(frozen=True, slots=True)
class Drive:
    """An optical drive of the machine."""

    #: What opens it: a device interface path on Windows, ``/dev/sr0`` on Linux, the device
    #: path that ``hdiutil`` gives on macOS (empty: the burner that the system chooses).
    address: str
    #: Who it says it is: "HL-DT-ST BD-RE BU40N".
    name: str
    #: Where the user knows it: "D:" on Windows, "/dev/sr0" on Linux; may be empty.
    location: str = ""

    @property
    def label(self) -> str:
        """The drive as a list shows it: "D: — HL-DT-ST BD-RE BU40N"."""
        if self.location and self.name:
            return tr("{location} — {name}").format(location=self.location, name=self.name)
        return self.location or self.name or self.address

    @property
    def key(self) -> str:
        """What names the drive from one session to the next: where the user knows it, else
        who it says it is. Never :attr:`address`, which is a device interface path on Windows;
        empty when the drive has neither."""
        return self.location or self.name

    def matches(self, text: str) -> bool:
        """The user means this drive by ``text``: its location (with or without the colon of
        "D:"), its address or its name, case ignored."""
        wanted = text.strip().casefold()
        known = (self.location, self.location.rstrip(":"), self.address, self.name)
        return wanted in {word.casefold() for word in known if word}


def find_drive(drives: Iterable[Drive], key: str | None) -> Drive | None:
    """The first of ``drives`` that ``key`` (:attr:`Drive.key` of a drive seen earlier, or what a
    user typed) names; ``None``: none does, or there is no key."""
    if not key:
        return None
    return next((drive for drive in drives if drive.matches(key)), None)


class DiscState(enum.Enum):
    """What a burn can do with what is in the drive."""

    #: A blank BD-R or DVD±R, or a rewritable disc that holds nothing: it can be burned.
    BLANK = "blank"
    #: A rewritable disc that holds something: a burn erases it, once the user agrees.
    OVERWRITABLE = "overwritable"
    #: The drive is empty, or its tray is open.
    NO_DISC = "no-disc"
    #: The drive is still looking at its disc.
    NOT_READY = "not-ready"
    #: A disc written once that was written already, or a disc that says it is pressed.
    NOT_BLANK = "not-blank"
    #: A kind of disc that is not burned (a CD, a DVD-RAM, a DVD-R DL), or cannot be formatted.
    UNSUPPORTED = "unsupported"
    #: The drive burns neither Blu-ray discs nor DVD, or not the Blu-ray disc it holds.
    NOT_A_BURNER = "not-a-burner"
    #: The system does not let BDStyler look (macOS: ``hdiutil`` checks the disc itself).
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Disc:
    """What is in a drive, as far as a burn cares."""

    state: DiscState
    #: The kind of disc, as its case prints it ("BD-R", "DVD+RW"), or "BD-ROM" and "DVD-ROM",
    #: which a burned disc may read as; empty when unknown.
    kind: str = ""
    #: Bytes that can be written on it.
    capacity: int = 0
    #: Who made it, as the disc says it ("CMCMAG-BA5-000"); empty when it does not.
    media_id: str = ""
    #: Speeds at which the drive writes it, fastest first, in thousands of bytes per second.
    speeds: tuple[int, ...] = ()
    #: What the drive answered when it is not ready, for the journal.
    detail: str = ""
    #: A BD-RE, a DVD+RW or a DVD-RW: it can be written again.
    rewritable: bool = False
    #: A BD-RE or a DVD+RW that was never formatted: the burn formats it first.
    unformatted: bool = False
    #: The name of what a rewritable disc holds; empty when nothing or no name.
    label: str = ""
    #: A burner of DVD only that holds a Blu-ray disc (:attr:`DiscState.NOT_A_BURNER`).
    dvd_only: bool = False
    #: A DVD-R whose track a stopped burn reserved (:attr:`DiscState.NOT_BLANK`).
    reserved: bool = False
    #: A DVD-ROM, a pressed disc (:attr:`DiscState.NOT_BLANK`): the check of a burn takes a
    #: written disc over it. A BD-R that was burned may read as BD-ROM, so that is not told.
    pressed: bool = False

    @property
    def ready(self) -> bool:
        """A burn may start: a blank disc, a rewritable one — after the user agreed if it holds
        something (:attr:`erases`) —, or a disc that the system checks itself."""
        return self.state in (DiscState.BLANK, DiscState.OVERWRITABLE, DiscState.UNKNOWN)

    @property
    def erases(self) -> bool:
        """A burn erases what the disc holds: the user must agree first."""
        return self.state is DiscState.OVERWRITABLE

    def describe(self) -> str:
        """The disc in one sentence, for the user."""
        if self.state is DiscState.BLANK:
            if self.unformatted:
                text = tr("{kind} vierge, {capacity}, formaté avant la gravure")
            else:
                text = tr("{kind} vierge, {capacity}")
            text = text.format(kind=self.kind or "BD-R", capacity=format_size(self.capacity))
            return f"{text} ({self.media_id})" if self.media_id else text
        if self.state is DiscState.OVERWRITABLE:
            if self.label:
                return tr(
                    "{kind} contenant « {label} », {capacity} : la gravure l'effacera"
                ).format(kind=self.kind, label=self.label, capacity=format_size(self.capacity))
            return tr("{kind} contenant des données, {capacity} : la gravure les effacera").format(
                kind=self.kind, capacity=format_size(self.capacity)
            )
        if self.state is DiscState.NO_DISC:
            return tr("Aucun disque dans le graveur.")
        if self.state is DiscState.NOT_READY:
            return tr("Le graveur n'est pas prêt : il examine peut-être son disque.")
        if self.state is DiscState.NOT_BLANK:
            if self.reserved:
                return tr(
                    "Une piste est réservée sur le {kind} du graveur, après une gravure arrêtée "
                    "avant d'écrire : BDStyler ne le grave pas, prenez un disque vierge."
                ).format(kind=self.kind)
            if not self.kind or self.kind.endswith("-ROM"):  # a closed disc, whatever it was
                return tr(
                    "Le disque du graveur est déjà gravé : il faut un disque vierge ou "
                    "réinscriptible."
                )
            return tr(
                "Le {kind} du graveur a déjà été gravé : il faut un disque vierge ou "
                "réinscriptible."
            ).format(kind=self.kind)
        if self.state is DiscState.UNSUPPORTED:
            if self.rewritable:
                return tr("Le graveur ne sait pas formater ce {kind}.").format(kind=self.kind)
            if self.kind == "DVD-R DL":
                return tr(
                    "Le disque du graveur est un DVD-R DL, que BDStyler ne grave pas : prenez un "
                    "DVD+R DL."
                )
            if self.kind:
                return tr(
                    "Le disque du graveur est un {kind} : BDStyler grave les BD-R, les BD-RE, "
                    "les DVD±R et les DVD±RW."
                ).format(kind=self.kind)
            return tr("Le disque du graveur n'est ni un BD ni un DVD enregistrable.")
        if self.state is DiscState.NOT_A_BURNER:
            if self.dvd_only:
                return tr(
                    "Ce graveur ne grave pas les disques Blu-ray : il lui faut un DVD vierge ou "
                    "réinscriptible."
                )
            return tr("Ce lecteur ne grave ni les disques Blu-ray ni les DVD.")
        return tr("Le système vérifiera le disque au moment de graver.")

    def obstacle(self, image_size: int) -> str | None:
        """Why an image of ``image_size`` bytes cannot be burned on this disc; ``None``: it can,
        once the user agreed to what it erases (:attr:`erases`)."""
        if not self.ready:
            return self.describe()
        if self.state is not DiscState.UNKNOWN and image_size > self.capacity:
            return tr("L'image ({size}) ne tient pas sur le disque ({capacity}).").format(
                size=format_size(image_size, 2), capacity=format_size(self.capacity, 2)
            )
        return None


class MediaChange:
    """Tells, between two copies, whether the drive now holds another disc than the one just
    burned.

    A disc that was burned and put back reads as it did before — a BD-R that is closed is not
    blank, a BD-RE holds the copy —, and the drive never says "this is another disc": what a
    look shows is a state. What proves a change is therefore, when looked at again and again:

    * the drive was seen without a disc (:attr:`DiscState.NO_DISC`: its tray is open, or it is
      empty), however briefly — the disc that was taken out may be put back, but it was taken
      out;
    * or the disc reads a media id (:attr:`Disc.media_id`) that differs from the burned one's.

    The media id is only a second proof, and never an answer to "the same?": it is the maker,
    the type and the revision of the disc (READ DISC STRUCTURE), so it is the same for every disc
    of one make, and empty on a BD-R once it is closed. A disc without an id, or with the same
    id, is another one only if the drive was seen without a disc; a state that cannot be looked
    at (:attr:`DiscState.NOT_READY`, :attr:`DiscState.UNKNOWN`) proves nothing and loses
    nothing. Once seen, a change stays: the tracker of the next copy starts anew.

    Call :meth:`seen` with every look; :func:`next_disc_ok` says whether that disc may be burned.
    """

    def __init__(self, media_id: str = "") -> None:
        #: The media id of the disc that was burned (:attr:`BurnReport.media_id`).
        self._media_id = media_id
        self.changed = False

    def seen(self, disc: Disc) -> bool:
        """Takes what the drive holds now into account; ``True``: the disc was changed since the
        burn."""
        left_empty = disc.state is DiscState.NO_DISC
        other_make = bool(self._media_id and disc.media_id and disc.media_id != self._media_id)
        self.changed = self.changed or left_empty or other_make
        return self.changed


def next_disc_ok(disc: Disc, media: MediaChange) -> bool:
    """The drive holds the next disc to burn: another than the one just burned (``media`` has
    seen it change) and one on which a burn may start — a blank disc, or a rewritable one, whose
    data the user must still agree to erase (:attr:`Disc.erases`). A disc that the system checks
    itself (:attr:`DiscState.UNKNOWN`) never is: nothing says it was changed."""
    changed = media.seen(disc)  # every look counts, whatever the disc is
    return changed and disc.ready and disc.state is not DiscState.UNKNOWN


def why_not_next(disc: Disc) -> str | None:
    """Why the disc in the drive is not taken as the next one, for the user; ``None``: it is
    what is awaited (no disc: the tray is open or empty)."""
    if disc.state is DiscState.NO_DISC:
        return None
    if disc.ready:  # it could be burned, but nothing says that it is not the disc just burned
        return tr(
            "Le disque du graveur n'a pas été changé : ouvrez le tiroir, retirez le disque gravé, "
            "puis insérez le suivant."
        )
    return disc.describe()


@dataclass(frozen=True, slots=True)
class BurnOptions:
    """How to burn."""

    #: Thousands of bytes per second, one of :attr:`Disc.speeds`; ``None``: :attr:`factor`, or
    #: the careful speed of :func:`automatic_speed`.
    speed: int | None = None
    #: Read the whole disc again and compare it with the image.
    verify: bool = True
    #: Open the tray once everything is done.
    eject: bool = True
    #: A BD-RE that holds something may be erased: the user agreed (:attr:`Disc.erases`).
    overwrite: bool = False
    #: A multiple of the nominal speed of the disc, as ``--speed`` names it: it becomes a speed
    #: once the disc is known (:func:`speed_of`); ``speed`` wins over it.
    factor: float | None = None


@dataclass(frozen=True, slots=True)
class BurnReport:
    """A burn that reached its end."""

    drive: Drive
    #: Bytes of the image.
    size: int
    #: Seconds of the writing itself, and of the whole burn.
    write_seconds: float
    total_seconds: float
    #: ``True``: read again and identical; ``None``: the check was not asked.
    verified: bool | None = None
    media_id: str = ""
    ejected: bool = False
    #: The drive recorded the closing of the disc; ``False``: everything is written, but the
    #: disc stays open, and a player may refuse it.
    closed: bool = True

    @property
    def average_kbps(self) -> float:
        """Thousands of bytes written per second, on average."""
        return self.size / 1000 / self.write_seconds if self.write_seconds > 0 else 0.0

    def summary(self) -> str:
        """The burn in one sentence, for the user."""
        if self.verified:
            text = tr("Disque gravé et vérifié : il est identique à l'image.")
        else:
            text = tr("Disque gravé (non vérifié).")
        if not self.closed:
            text = tr(
                "{summary} Le graveur n'a toutefois pas pu fermer le disque : certains lecteurs "
                "peuvent le refuser."
            ).format(summary=text)
        return text

    def duration(self) -> str:
        """How long the whole burn took, for the user: "Durée : 3 min 07 s"."""
        return format_duration(self.total_seconds)


@dataclass(frozen=True, slots=True)
class VerifyReport:
    """A disc that was read and found identical to its image, nothing having been written."""

    drive: Drive
    #: Bytes of the image.
    size: int
    #: Seconds of the whole check.
    seconds: float
    media_id: str = ""
    ejected: bool = False
    #: Bytes that the drive says the disc holds, when that is more than the image and the padding
    #: of its last block: only the start of the disc was compared (a BD-RE, which is as large as
    #: it was formatted, or a disc with a longer session). 0: the disc is the image's size, or the
    #: drive did not say.
    disc_size: int = 0

    def summary(self) -> str:
        """The check in one sentence, for the user."""
        if self.disc_size:
            return tr(
                "Disque vérifié : l'image ({image}) se retrouve à l'identique sur le disque, "
                "qui contient {disc} ; le reste n'a pas été comparé."
            ).format(image=format_size(self.size, 2), disc=format_size(self.disc_size, 2))
        return tr("Disque vérifié : il est identique à l'image.")

    def duration(self) -> str:
        """How long the check took, for the user: "Durée : 3 min 07 s"."""
        return format_duration(self.seconds)


def format_duration(seconds: float) -> str:
    """A time taken, for the user: "Durée : 3 min 07 s"."""
    whole = max(0, round(seconds))
    return tr("Durée : {minutes} min {seconds} s").format(
        minutes=whole // 60, seconds=f"{whole % 60:02d}"
    )


class BurnError(ToolError):
    """The burn failed; the message is addressed to the user.

    ``written``: the disc received data — a write-once disc is therefore lost, a rewritable one
    must be burned again; ``False``: nothing of the image reached it.
    """

    def __init__(self, message: str, *, written: bool = False) -> None:
        super().__init__(message)
        self.written = written


class BurnCancelled(OperationCancelled):
    """The burn was stopped at the user's request.

    ``written``: the disc received data before the stop (a write-once disc is lost);
    ``complete``: everything was written and the disc was closed, only its check was stopped;
    ``rewritable``: the disc can be burned again; ``formatted``: it was formatted for this burn;
    ``erased``: it was blanked for this burn (a DVD-RW); ``reserved``: a DVD-R that holds the
    reservation of its track, and nothing else.
    """

    def __init__(
        self,
        *,
        written: bool,
        complete: bool = False,
        rewritable: bool = False,
        formatted: bool = False,
        erased: bool = False,
        reserved: bool = False,
    ) -> None:
        super().__init__()
        self.written = written
        self.complete = complete
        self.rewritable = rewritable
        self.formatted = formatted
        self.erased = erased
        self.reserved = reserved

    def describe(self) -> str:
        """What the stop leaves, for the user."""
        if self.complete:
            return tr("Vérification interrompue : le disque est gravé, mais n'a pas été relu.")
        if self.written:
            if self.rewritable:
                return tr(
                    "Gravure interrompue : le disque est incomplet ; il peut être gravé à nouveau."
                )
            return tr("Gravure interrompue : le disque est incomplet et ne peut plus servir.")
        if self.reserved and not self.rewritable:
            return tr(
                "Gravure annulée avant d'écrire, mais la piste était réservée : si le graveur ne "
                "dit plus le disque vierge, prenez-en un autre."
            )
        if self.erased:
            return tr("Gravure annulée avant d'écrire : le disque est effacé, rien n'y est gravé.")
        if self.formatted:
            return tr("Gravure annulée avant d'écrire : le disque est formaté, rien n'y est gravé.")
        return tr("Gravure annulée avant d'écrire : le disque n'a pas été touché.")


class VerifyCancelled(BurnCancelled):
    """The check of a disc was stopped at the user's request: a check never writes, the disc is
    as it was."""

    def __init__(self) -> None:
        super().__init__(written=False)

    def describe(self) -> str:
        return tr("Vérification interrompue : rien n'a été écrit, le disque n'a pas été touché.")


class Backend(Protocol):
    """What burns disc images on one operating system."""

    def drives(self) -> list[Drive]:
        """The optical drives of the machine; never raises."""
        ...

    def disc(self, drive: Drive) -> Disc:
        """What ``drive`` holds now; raises :class:`BurnError` when the drive cannot be asked."""
        ...

    def burn(
        self,
        image: Path,
        drive: Drive,
        options: BurnOptions,
        context: TaskContext | None = None,
    ) -> BurnReport:
        """Burns ``image`` on the disc of ``drive``.

        ``context`` receives the progress and says when the user wants to stop. Raises
        :class:`BurnError`, or :class:`BurnCancelled` after a stop.
        """
        ...

    def verify(
        self,
        image: Path,
        drive: Drive,
        context: TaskContext | None = None,
        *,
        eject: bool = False,
    ) -> VerifyReport:
        """Reads the disc of ``drive`` and compares it with ``image``, writing nothing.

        ``eject``: the tray is opened once the check is done. Raises :class:`BurnError` — the
        disc differs, does not read, is blank or absent; its ``written`` is always ``False`` —,
        or :class:`VerifyCancelled` after a stop.
        """
        ...
