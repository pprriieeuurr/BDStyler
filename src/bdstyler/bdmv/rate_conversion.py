"""What becomes of a video whose frame rate is not the disc's: the one place for the numbers.

A disc has one rate (23.976, 25 or 29.97 pictures a second), and the video of a title has its own.
The picture is brought to the rate of the disc by the ``fps`` filter at the end of the fit filter
of ``bdmvkit``: it shows, for each picture of the disc, the picture of the source that is closest
in time, so it drops pictures of a faster source and shows pictures of a slower one twice. The
duration, the sound, the chapters and the subtitles do not move (that is why this is the
conversion that is offered; a change of speed would move all of them). How much is dropped or
repeated, and whether it is evenly spaced, follows from the two rates alone:
:func:`conversion` says it, :func:`describe` tells it, and the plan, the report of the analysis
and the tests all read this table.

Measured with ffmpeg 6.1 on a clip whose pictures are numbered (``tests/integration/
test_rate_conversion.py`` measures it again, so that this table cannot drift from ffmpeg): in 10
seconds, 25 to 23.976 drops 10 pictures (one in 25), 23.976 to 25 repeats 10, 23.976 to 29.97
repeats 60 (one in 4), 29.97 to 23.976 drops 60 (one in 5), 29.97 to 25 drops 50, 25 to 29.97
repeats 50; 24 to 23.976 and 30 to 29.97 drop nothing in 10 seconds (one picture in 42 and in 33
seconds); a source at twice the rate of the disc (50 to 25, 59.94 to 29.97) loses one picture in
two, and 59.94 or 60 to 25, 50 or 59.94 to 23.976 choose their pictures two, then three source
pictures apart, which a viewer sees as a judder.

A source at an exact multiple of the rate of the disc (twice: 50 on 25, 59.94 or 60 on 29.97;
four times: 119.88 on 29.97) is the one case where the plain ``fps`` filter is not enough: the
pictures of the source then fall exactly between two pictures of the disc, and a container that
rounds the times of its pictures to the millisecond (Matroska) decides by chance which one is
shown, giving steps of one, two and three source pictures (measured on 59.94 and 60 fps in an MKV
on a 29.97 disc, and on 119.88 fps; the same material in MP4 or TS has steps of 2 and of 4).
:func:`frame_pick` says when the plan must choose the pictures itself, before the ``fps`` filter
(:mod:`bdstyler.bdmv.video_chain`).

The pictures of a source are chosen by their count only when they really come at the rate that
the file claims. A variable-rate video (a screen recording, a phone video) does not: ffprobe gives
it the finest grid of its times as its rate (60, 600, 2000 a second) while it has about 30
pictures a second, and keeping one in 20 of them would leave a slideshow. The average rate of the
stream (:attr:`~bdstyler.models.VideoStreamInfo.average_frame_rate`) says it: :func:`timing_of`
tells whether the two agree, a title that does not agree is :attr:`Kind.VARIABLE` (the plain
``fps`` filter chooses its pictures by their times, as it always did), and one whose average is
unknown (an analysis made before it was kept) is left to that filter too. For a source at a whole
multiple of the rate of the disc that is the case where the filter can leave uneven steps, so the
sentence does not promise regular intervals (``left_to_filter``): it says so and asks to analyse
the file again, which gives the average and the regular choice.

A source at twice the rate of the disc (a disc at 25 or 29.97 has fields) has a better conversion,
EXPERIMENTAL and chosen by the user: its pictures become the fields of the pictures of the disc,
and none of its motion is lost (:mod:`bdstyler.bdmv.field_coding`). That is the other sentence
this module tells for such a title (:func:`describe_fields`), under its own code
(:data:`INTERLACED`), and the plain conversion points to it when it is possible
(``fields_possible``).

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum

from bdstyler.i18n import tr
from bdstyler.models import FrameRate, ScanType, VideoStreamInfo

__all__ = [
    "INTERLACED",
    "RESAMPLED",
    "Conversion",
    "Kind",
    "Timing",
    "conversion",
    "conversion_of",
    "describe",
    "describe_fields",
    "effective_rate",
    "frame_pick",
    "report_line",
    "resample_note",
    "steady",
    "timing_of",
]

#: Within this share of the rate of the disc, a source runs at that rate for any practical purpose:
#: 24 on 23.976, 30 on 29.97 (one picture dropped in 42 and in 33 seconds).
_NEAR = 0.002
#: Within this share of a whole ratio (2 to 1, 4 to 1), a rate is exactly that multiple of the
#: other: 60 on 29.97 is 2.002 times it.
_WHOLE = 0.004
#: Up to this ratio of the faster rate to the slower, the pictures dropped or repeated are single
#: ones, spread out; above, the steps between the pictures that stay alternate (2 then 3).
_SPREAD_OUT = 1.5
#: Within this share of the rate of a video, its average rate says that its pictures come at that
#: rate (a file counts its pictures over a length it only knows to a picture or two). The
#: variable-rate videos measured are at half of it or far below (30 on average for 60, 600 or
#: 2000), a constant-rate one is within a thousandth.
_STEADY = 0.02

#: The code of the warning about a title whose rate is converted (``Issue.code``).
RESAMPLED = "title.frame_rate_resampled"
#: The code of the warning about a title whose fields are built from the pictures of its source.
INTERLACED = "title.frame_rate_interlaced"


class Kind(StrEnum):
    #: The rate of the disc: nothing is done.
    SAME = "same"
    #: Within 0.2% of the rate of the disc (24 on 23.976, 30 on 29.97): one picture in some seconds.
    NEAR = "near"
    #: Twice the rate of the disc (50 on 25, 59.94 or 60 on 29.97): one picture in two is dropped.
    HALF = "half"
    #: Faster than the disc: pictures are dropped.
    DROP = "drop"
    #: Slower than the disc: pictures are shown twice.
    REPEAT = "repeat"
    #: The pictures of the source do not come at the rate it claims (variable rate): each picture
    #: of the disc shows the one of the source that is closest in time; some are shown twice,
    #: some are dropped, without a pattern.
    VARIABLE = "variable"


class Timing(StrEnum):
    """Whether the pictures of a video come at the rate that its file claims."""

    #: Its average rate agrees with it: the pictures come at regular times.
    STEADY = "steady"
    #: Its average rate is far from it: a variable-rate video.
    IRREGULAR = "irregular"
    #: The file gave no average rate (or the analysis was made before it was kept).
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Conversion:
    """How a source at ``source`` pictures a second is brought to a disc at ``disc``."""

    source: FrameRate
    disc: FrameRate
    kind: Kind
    #: Pictures dropped (a faster source) or shown twice (a slower one), in a second.
    per_second: float
    #: Pictures of the source for each one dropped or repeated (infinite: none).
    every: float
    #: Whether the pictures that stay are evenly spaced: always for a whole ratio and for a
    #: source close to the disc, never when the steps alternate (2 then 3 source pictures).
    regular: bool
    #: For a source at a whole multiple of the rate of the disc (2, 3, 4...): that number, the
    #: pictures to let go by for each one kept (:func:`frame_pick`); 1 for the others.
    pick: int
    #: A whole multiple (``pick`` above 1) whose pictures the plan does not choose, because the
    #: average rate of the source is not known (an analysis made before it was kept): the rate
    #: filter alone chooses them, and on an exact multiple its steps can be uneven (measured in
    #: Matroska, see the module). ``regular`` is then False; analysing the file again lifts it.
    left_to_filter: bool = False

    @property
    def faster(self) -> bool:
        """The source has more pictures a second than the disc: pictures are dropped."""
        return self.source.value > self.disc.value

    @property
    def ratio(self) -> float:
        """The faster rate over the slower one (1 or more)."""
        return _ratio(self.source, self.disc)


def _ratio(one: FrameRate, other: FrameRate) -> float:
    return max(one.value, other.value) / min(one.value, other.value)


def conversion(source: FrameRate | None, disc: FrameRate) -> Conversion | None:
    """How ``source`` is brought to ``disc``; ``None`` when the rate of the source is unknown."""
    if source is None:
        return None
    gap = abs(source.value - disc.value)
    ratio = _ratio(source, disc)
    whole = round(ratio)
    is_whole = whole >= 2 and abs(ratio / whole - 1) <= _WHOLE
    faster = source.value > disc.value
    pick = whole if is_whole and faster else 1
    if source == disc:
        kind = Kind.SAME
    elif gap / disc.value <= _NEAR:
        kind = Kind.NEAR
    elif pick == 2:
        kind = Kind.HALF
    else:
        kind = Kind.DROP if faster else Kind.REPEAT
    regular = kind in (Kind.SAME, Kind.NEAR, Kind.HALF) or ratio <= _SPREAD_OUT or is_whole
    every = source.value / gap if gap else math.inf
    return Conversion(source, disc, kind, gap, every, regular, pick)


def steady(average: float, rate: float) -> bool:
    """Whether pictures that come ``average`` a second on average come at the constant ``rate``."""
    return abs(average / rate - 1) <= _STEADY


def timing_of(video: VideoStreamInfo) -> Timing:
    """Whether the pictures of ``video`` come at the rate that its analysis gives for it: its
    average rate (``average_frame_rate``) against that rate (``frame_rate``).
    """
    rate, average = video.frame_rate, video.average_frame_rate
    if rate is None or average is None:
        return Timing.UNKNOWN
    return Timing.STEADY if steady(average.value, rate.value) else Timing.IRREGULAR


def effective_rate(video: VideoStreamInfo) -> FrameRate | None:
    """The pictures a second that ``video`` really has: the rate of its analysis, or, for a
    variable-rate video, its average (the rate of its analysis is then only the grid of its times);
    ``None``: it is not known.
    """
    if timing_of(video) is Timing.IRREGULAR:
        return video.average_frame_rate
    return video.frame_rate


def conversion_of(video: VideoStreamInfo | None, disc: FrameRate) -> Conversion | None:
    """How ``video`` (as the analysis sees it) is brought to ``disc``; ``None``: no video or its
    rate is unknown. A variable-rate video is :attr:`Kind.VARIABLE` (its source rate is then its
    average); a progressive one at a whole multiple of the rate of the disc whose average rate is
    unknown has its pictures chosen by the rate filter alone, as it was before the average was
    kept: ``left_to_filter``, and its steps are not said to be regular.
    """
    if video is None or video.frame_rate is None:
        return None
    timing = timing_of(video)
    if timing is Timing.IRREGULAR:
        average = video.average_frame_rate
        assert average is not None  # IRREGULAR says so
        return Conversion(
            average, disc, Kind.VARIABLE, abs(average.value - disc.value), math.inf, False, 1
        )
    found = conversion(video.frame_rate, disc)
    # an interlaced video is left to the filter whatever its timing (:func:`frame_pick`): analysing
    # it again would change nothing, so it is not told to
    if (
        found is not None
        and timing is Timing.UNKNOWN
        and found.pick > 1
        and video.scan_type is not ScanType.INTERLACED
    ):
        return replace(found, regular=False, left_to_filter=True)
    return found


def frame_pick(video: VideoStreamInfo | None, disc: FrameRate) -> int:
    """How many pictures of ``video`` go by for each one kept, before the rate filter: 2 for a
    progressive video at twice the rate of the disc (50 on 25, 59.94 or 60 on 29.97), 3 or 4 for
    a whole multiple of it, 1 for all the others (the rate filter alone does the conversion).

    The pictures are chosen by their count only for a video that is known to have as many a
    second as its analysis says (:func:`timing_of`: ``STEADY``); the count of a variable-rate
    video is not that of its times. An interlaced video is left to the rate filter too: the rate
    that the analysis gives for it can be that of its fields, and the filter then changes nothing.
    """
    if video is None or video.scan_type is ScanType.INTERLACED:
        return 1
    found = conversion_of(video, disc)
    return 1 if found is None or found.left_to_filter else found.pick


def _count(number: float) -> str:
    """``number`` with at most one decimal (``1.024``: "1", ``34.94``: "34.9")."""
    return f"{number:.1f}".removesuffix(".0")


def describe(found: Conversion, *, fields_possible: bool = False) -> str:
    """What is done to the pictures of a video, with the numbers, in one French sentence.
    ``fields_possible``: the video can have its fields built instead (see the module): a source at
    twice the rate of the disc is told so.

    Raises :class:`ValueError` for :attr:`Kind.SAME`: nothing is done, so there is nothing to tell.
    """
    if found.kind is Kind.SAME:
        raise ValueError("a video at the rate of the disc is not converted")
    if found.kind is Kind.VARIABLE:
        return tr(
            "chaque image du disque montre l'image de la source la plus proche dans le temps ; "
            "des images sont répétées ou supprimées, sans régularité (mouvement par pas "
            "inégaux)."
        )
    if found.left_to_filter:
        return tr(
            "une image de la source sur {pick} environ est gardée, mais ce choix est laissé au "
            "filtre de cadence (la cadence moyenne de la source n'est pas connue) et peut se "
            "faire par pas irréguliers, avec une saccade possible ; analysez de nouveau le "
            "fichier pour un choix à intervalles réguliers."
        ).format(pick=found.pick)
    count = _count(found.per_second)
    every = f"{found.every:.0f}"
    ratio = found.ratio
    low, high = math.floor(ratio), math.floor(ratio) + 1
    if found.kind is Kind.NEAR:
        seconds = f"{1 / found.per_second:.0f}"
        if found.faster:
            return tr("une image supprimée toutes les {seconds} s environ, imperceptible.").format(
                seconds=seconds
            )
        return tr("une image dupliquée toutes les {seconds} s environ, imperceptible.").format(
            seconds=seconds
        )
    if found.kind is Kind.HALF:
        text = tr(
            "une image sur deux supprimée à intervalles réguliers, la moitié des positions du "
            "mouvement est perdue."
        )
        if fields_possible:
            text += " " + tr(
                "Le choix « 1080i natif (expérimental) » du titre garde tout le mouvement."
            )
        return text
    if found.faster:
        if found.pick > 1:
            return tr(
                "une image de la source sur {pick} seulement est gardée, à intervalles réguliers."
            ).format(pick=found.pick)
        if found.regular:
            return tr(
                "images supprimées au rythme de {count} par seconde (une sur {every}), léger "
                "à-coup à chaque fois."
            ).format(count=count, every=every)
        return tr(
            "images supprimées au rythme de {count} par seconde, en avançant tantôt de {low} "
            "tantôt de {high} images de la source ; mouvement par pas inégaux, "
            "saccade visible."
        ).format(count=count, low=low, high=high)
    if found.regular and ratio > _SPREAD_OUT:
        return tr("chaque image de la source est affichée {times} fois.").format(times=round(ratio))
    if found.regular:
        return tr(
            "images dupliquées au rythme de {count} par seconde (une sur {every}), léger "
            "à-coup à chaque fois."
        ).format(count=count, every=every)
    return tr(
        "images dupliquées au rythme de {count} par seconde, certaines affichées {low} fois et "
        "d'autres {high} fois ; mouvement par pas inégaux, saccade visible."
    ).format(count=count, low=low, high=high)


def describe_fields(found: Conversion) -> str:
    """What is done to the pictures of a video whose fields are built from them (a source at
    twice the rate of the disc, see the module), in one French sentence.
    """
    if found.kind is not Kind.HALF:
        raise ValueError("only a video at twice the rate of the disc has its fields built")
    positions = FrameRate(found.disc.numerator * 2, found.disc.denominator)
    return tr(
        "vraies trames, 1080i : {positions} positions de mouvement par seconde, la trame du haut "
        "en premier ; expérimental, non essayé sur une platine."
    ).format(positions=positions.label)


def _sentence(found: Conversion, fields: bool, fields_possible: bool) -> str:
    return describe_fields(found) if fields else describe(found, fields_possible=fields_possible)


def resample_note(
    found: Conversion | None, *, fields: bool = False, fields_possible: bool = False
) -> tuple[str, str] | None:
    """The warning (code, text) about a title whose rate is converted; ``None``: nothing to say
    (the rate of the disc, or unknown). The plan adds the name of the title to the text.
    ``fields``: its fields are built from its pictures (the code is then :data:`INTERLACED`);
    ``fields_possible``: they could be.
    """
    if found is None or found.kind is Kind.SAME:
        return None
    if found.kind is Kind.VARIABLE:
        text = tr(
            "cadence variable ({source} i/s en moyenne) convertie en {disc} i/s pour le "
            "disque : {sentence}"
        )
    else:
        text = tr("{source} i/s convertis en {disc} i/s pour le disque : {sentence}")
    return INTERLACED if fields else RESAMPLED, text.format(
        source=found.source.label,
        disc=found.disc.label,
        sentence=_sentence(found, fields, fields_possible),
    )


def report_line(
    found: Conversion | None, *, fields: bool = False, fields_possible: bool = False
) -> str | None:
    """The line of the report of the analysis about the rate of a video (``None``: nothing)."""
    if found is None or found.kind is Kind.SAME:
        return None
    if found.kind is Kind.VARIABLE:
        text = tr(
            "Cadence : variable ({source} i/s en moyenne), convertie en {disc} i/s pour le "
            "disque — {sentence}"
        )
    else:
        text = tr("Cadence : {source} i/s convertis en {disc} i/s pour le disque — {sentence}")
    return text.format(
        source=found.source.label,
        disc=found.disc.label,
        sentence=_sentence(found, fields, fields_possible),
    )
