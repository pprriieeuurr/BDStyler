"""Sound and subtitles chosen by their language ("French audio"), whatever the order of the
tracks of each movie.

A command cannot ask a player for a language, only for a track by its number. So the disc keeps
the language chosen in the registers of :mod:`bdstyler.bdmv.stream_memory`, as a value of its own
that no track number and no "subtitles off" takes (from :data:`LANGUAGE_BASE` up), and each movie,
as it starts, looks for its own track of that language (:class:`DiscLanguages` knows which).

``bdmvkit`` does not know of languages: the action of a button that chooses one carries the values
(:class:`LanguageChoice`), as :mod:`bdstyler.bdmv.title_sequences` does for a list of titles.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

from bdstyler.bdmv.plan import DiscPlan

__all__ = ["LANGUAGE_BASE", "DiscLanguages", "LanguageChoice"]

#: The value of the first language of a disc in a register that holds a choice: above any track
#: number and "subtitles off", so that a comparison "at least" tells a language from them, and
#: without a byte 0xFF (:data:`~bdstyler.bdmv.stream_memory.SUBTITLES_OFF` says why).
LANGUAGE_BASE = 0x2000


class LanguageChoice(str):
    """The action of a button that chooses tracks by their language: the action that ``bdmvkit``
    reads as any other ("stop" for a button that goes nowhere), with the register values of the
    languages chosen (``None``: not by language) and the list of titles that it starts, if any
    (:class:`~bdstyler.bdmv.title_sequences.SequenceStart`).
    """

    audio_value: int | None
    subtitle_value: int | None
    sequence: int

    def __new__(
        cls,
        action: str,
        audio_value: int | None,
        subtitle_value: int | None,
        sequence: int | None = None,
    ) -> LanguageChoice:
        made = super().__new__(cls, action)
        made.audio_value = audio_value
        made.subtitle_value = subtitle_value
        made.sequence = getattr(action, "sequence", 0) if sequence is None else sequence
        return made

    def __reduce__(
        self,
    ) -> tuple[type[LanguageChoice], tuple[str, int | None, int | None, int]]:  # for copies
        return LanguageChoice, (str(self), self.audio_value, self.subtitle_value, self.sequence)


@dataclass(frozen=True, slots=True)
class DiscLanguages:
    """The languages that the buttons of a disc choose, and the track of each movie in each.

    ``audio`` and ``subtitle``: the register value of each language chosen, for the sound and for
    the subtitles. ``audio_tracks`` and ``subtitle_tracks``: for each movie (its title id in the
    program of ``bdmvkit``, its number), the track of each value that it has; a value that it
    lacks is not there.
    """

    audio: Mapping[str, int] = field(default_factory=dict)
    subtitle: Mapping[str, int] = field(default_factory=dict)
    audio_tracks: Mapping[str, Mapping[int, int]] = field(default_factory=dict)
    subtitle_tracks: Mapping[str, Mapping[int, int]] = field(default_factory=dict)

    @classmethod
    def of(cls, plan: DiscPlan) -> DiscLanguages:
        """The languages of the disc of ``plan``, from the buttons of its menus and pop-ups."""
        menus = [*plan.menus, *(title.popup for title in plan.titles if title.popup is not None)]
        buttons = [button for menu in menus for button in menu.buttons]
        audio = _values(button.audio_language for button in buttons)
        subtitle = _values(button.subtitle_language for button in buttons)
        return cls(
            audio,
            subtitle,
            {str(title.number): _having(audio, title.audio_track) for title in plan.titles},
            {str(title.number): _having(subtitle, title.subtitle_track) for title in plan.titles},
        )

    def choosing(self, action: str | None, audio: str | None, subtitle: str | None) -> str | None:
        """``action`` of a button, carrying the values of the languages that it chooses
        (``ButtonPlan.audio_language`` and ``subtitle_language``), if it chooses any: "stop" then
        stands for the action of a button that goes nowhere.
        """
        if audio is None and subtitle is None:
            return action
        return LanguageChoice(
            action or "stop",
            None if audio is None else self.audio[audio],
            None if subtitle is None else self.subtitle[subtitle],
        )


def _having(values: Mapping[str, int], track: Callable[[str], int | None]) -> dict[int, int]:
    """The track of a movie (``track``: its track of a language) for each value of a language
    that it has.
    """
    return {value: found for language, value in values.items() if (found := track(language))}


def _values(languages: Iterable[str | None]) -> dict[str, int]:
    """The register value of each language, from :data:`LANGUAGE_BASE` + 1 in alphabetic order."""
    chosen = sorted({language for language in languages if language})
    return {language: LANGUAGE_BASE + place for place, language in enumerate(chosen, 1)}
