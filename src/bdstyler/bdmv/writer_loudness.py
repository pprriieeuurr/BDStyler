"""The measure phase of the writer: the loudness of each sound it encodes, before it encodes any.

With ``DiscPlan.normalize_loudness`` (since 1.3.0, :mod:`bdstyler.bdmv.loudness`), the writer
reads each sound that it is about to encode once, through the meter of
:mod:`bdstyler.encoders.loudness`, and gives each the constant gain that brings it to the level of
the disc. :func:`measure_all` is that first pass: it measures

* every sound track that a clip encodes in AC-3 (``codec == "ac3"`` with a stream: a track that is
  copied, an LPCM or DTS track kept, a silence made up for a file without sound, are none of
  them: the writer gives a copy no gain, it has none to give);
* the music of every menu, as the stereo that ``bdmvkit`` encodes it as: as far as it is heard (a
  length chosen for the menu may cut it), without its fades, which come after the gain.

**Once per sound, as it will be written**: the same stream of the same file, written with the same
channels for as long, is measured once, whatever the number of titles that carry it; the same
stream written as stereo by one title and as 5.1 by another is two measures (the layout changes
the weights of the meter), and the measure reads exactly the seconds that the clip keeps.

**Nothing here can ruin a disc.** A sound that cannot be measured (silent, too short or too
faint, or that ffmpeg fails to read) is encoded with no gain, at its own level, and a notice
(:func:`bdstyler.bdmv.loudness.gain_notice`) says so, naming the title and the track: never a
silent skip, never a failed disc; so does a sound whose target cannot be reached without a peak
that is too high. It is still *encoded*: an AC-3 track that a disc without the setting copies, and
that the plan has announced as encoded again for its volume, stays encoded again whatever the
measure finds (the plan decides before the first measure; the writer does not go back to the copy).
What does stop the writing is the user's cancellation, and an ffmpeg that has no meter
(:class:`~bdstyler.tasks.BackendUnavailableError`): both are met before anything is encoded.

**Progress**: the pass reads whole sounds, which takes time that the bar must show. It takes the
share of the bar (:func:`measure_share`) that its cost, estimated from the seconds to measure
against the seconds to encode (:data:`MEASURE_COST`), gives it; each measure fills its part of
that share in proportion to its length, under a message of its own. With nothing to measure the
share is 0, and the bar is the one of a disc without the setting. No Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple

from bdstyler.bdmv.loudness import Gain, gain_for, gain_notice, menu_subject, title_subject
from bdstyler.encoders.loudness import LoudnessError, measure_loudness
from bdstyler.i18n import tr
from bdstyler.tasks import TaskContext

if TYPE_CHECKING:
    from collections.abc import Sequence

    from bdstyler.bdmv.bdmvkit_writer import _ClipJob, _ClipTrack
    from bdstyler.bdmv.plan import DiscPlan, MenuPlan

__all__ = ["MEASURE_COST", "MENU_CHANNELS", "LoudnessOutcome", "measure_all", "measure_share"]

#: What measuring one second of sound costs the progress, against encoding one second of picture
#: (1.0). Measured on the development machine: the meter reads a stereo track 142 times and a 5.1
#: track 47 times faster than it plays, a movie is encoded a few times faster than it plays: about
#: 2 to 6 % of the encoding, 7 to 20 % of a draft; a copy of the video costs a tenth of an encoding
#: (``_COPY_COST``), so the same sound weighs more on a disc of copies. An estimate: the bar only
#: has to be about right.
MEASURE_COST: Final = 0.05
#: The channels that ``bdmvkit`` encodes the music of a menu with.
MENU_CHANNELS: Final = 2


class _Sound(NamedTuple):
    """What a measure reads: audio stream ``stream`` of ``source`` (``None``: its first), brought
    to ``channels`` channels, for its first ``seconds`` (``None``: all of it). ``music``: it is
    the music of a menu, read as :data:`~bdstyler.encoders.tools.SOUND_INPUT` says. ``companion``:
    a stream that ffmpeg reads as well, the TrueHD of ``stream`` when that is its AC-3 core.
    """

    source: Path
    stream: int | None
    channels: int
    seconds: float | None
    music: bool = False
    companion: int | None = None


def _music_of(menu: MenuPlan) -> _Sound:
    """The music of ``menu``, as far as it is heard: a length chosen shorter cuts it."""
    assert menu.music is not None
    heard = menu.music_s
    if menu.length_s is not None:
        heard = menu.length_s if heard is None else min(heard, menu.length_s)
    return _Sound(menu.music, None, MENU_CHANNELS, heard, music=True)


@dataclass(frozen=True, slots=True)
class LoudnessOutcome:
    """What the measure phase makes of the jobs and menus of a disc: the same, their sound with
    the gain that was measured; ``notices``: what could not be done, for the user; ``share``: the
    part of the progress that the phase took (0.0 if it measured nothing).
    """

    jobs: list[_ClipJob]
    menus: tuple[MenuPlan, ...]
    notices: list[str]
    share: float


def measure_share(encode_share: float, encode_cost: float, seconds: float) -> float:
    """The part of ``encode_share`` (of the whole progress) that measuring ``seconds`` of sound
    takes, when encoding takes ``encode_cost`` seconds of picture (a copy counted as it costs).
    """
    cost = MEASURE_COST * seconds
    return encode_share * cost / (encode_cost + cost) if encode_cost + cost > 0 else 0.0


def _measured(track: _ClipTrack) -> bool:
    """Is this track a sound that the clip encodes in AC-3? Only that can be given a gain."""
    return track.codec == "ac3" and track.stream is not None


def _sound(job: _ClipJob, track: _ClipTrack) -> _Sound:
    return _Sound(
        job.title.source,
        track.stream,
        track.channels,
        job.duration_s,
        companion=track.companion,
    )


def _to_measure(plan: DiscPlan, jobs: Sequence[_ClipJob]) -> dict[_Sound, str]:
    """Each sound to measure once, in the order of the disc (movies, then menus), with the message
    of the progress of the first that carries it.
    """
    found: dict[_Sound, str] = {}
    for job in jobs:
        if any(_measured(track) for track in job.tracks):
            message = tr("Mesure du volume sonore du film {number}/{count} : {name}").format(
                number=job.title.number, count=len(plan.titles), name=job.title.name
            )
            for track in job.tracks:
                if _measured(track):
                    found.setdefault(_sound(job, track), message)
    for menu in plan.menus:
        if menu.music is not None:
            found.setdefault(
                _music_of(menu),
                tr("Mesure du volume sonore de la musique du menu « {menu} »").format(
                    menu=menu.name
                ),
            )
    return found


def measure_all(
    ffmpeg: str | None,
    plan: DiscPlan,
    jobs: Sequence[_ClipJob],
    context: TaskContext,
    *,
    encode_share: float,
    encode_cost: float,
) -> LoudnessOutcome:
    """Measures every sound of ``jobs`` that is encoded, and the music of the menus of ``plan``,
    and returns them with their gain (see the module).

    ``encode_share``: the part of the progress that encoding takes (what the measures come out
    of), ``encode_cost``: what it costs, in seconds of picture encoded. Raises
    :class:`~bdstyler.tasks.OperationCancelled` as soon as ``context`` says so, even in the
    middle of a measure, and :class:`~bdstyler.tasks.BackendUnavailableError` if ffmpeg cannot
    measure.
    """
    sounds = _to_measure(plan, jobs)
    if not sounds:
        return LoudnessOutcome(list(jobs), plan.menus, [], 0.0)
    lengths = [sound.seconds or 0.0 for sound in sounds]  # a window in proportion to each
    total = sum(lengths)
    share = measure_share(encode_share, encode_cost, total)
    gains: dict[_Sound, tuple[Gain, str | None]] = {}
    done = 0.0
    for (sound, message), length in zip(sounds.items(), lengths, strict=True):
        start = share * done / total if total > 0 else 0.0
        done += length
        end = share * done / total if total > 0 else 0.0
        context.report(message, start)  # a point of cancellation, and the message
        try:
            measure = measure_loudness(
                sound.source,
                stream=sound.stream,
                channels=sound.channels,
                duration_s=sound.seconds,
                sound=sound.music,
                companion=sound.companion,
                ffmpeg=ffmpeg,
                on_fraction=context.window(start, end, message),
                cancel=context.cancel,
            )
        except LoudnessError as error:
            gains[sound] = (gain_for(None), str(error))
        else:
            gains[sound] = (gain_for(measure), None)
    notices: list[str] = []
    leveled: list[_ClipJob] = []
    for job in jobs:
        tracks: list[_ClipTrack] = []
        for number, track in enumerate(job.tracks, 1):
            if _measured(track):
                gain, detail = gains[_sound(job, track)]
                notice = gain_notice(title_subject(job.title.name, number), gain, detail)
                notices += [notice] if notice is not None else []
                track = replace(track, gain_db=gain.db)
            tracks.append(track)
        leveled.append(replace(job, tracks=tuple(tracks)))
    menus: list[MenuPlan] = []
    for menu in plan.menus:
        if menu.music is not None:
            gain, detail = gains[_music_of(menu)]
            notice = gain_notice(menu_subject(menu.name), gain, detail)
            notices += [notice] if notice is not None else []
            menu = replace(menu, music_gain_db=gain.db)
        menus.append(menu)
    return LoudnessOutcome(leveled, tuple(menus), notices, share)
