"""Subtitle tracks of a title (by rank) and languages guessed from the file names."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.core.languages import guess_language, language_code
from bdstyler.core.tracks import (
    TrackError,
    moved_at,
    numbering,
    relabeled_at,
    subtitle_file_track,
    toggled_at,
    with_default_at,
    without_at,
)
from bdstyler.models import SubtitleTrack


@pytest.fixture
def tracks() -> list[SubtitleTrack]:
    return [
        SubtitleTrack(stream_index=3, language="fre", default=True),
        SubtitleTrack(stream_index=4, language="eng", enabled=False),
        SubtitleTrack(path=Path("film.ger.srt"), language="ger"),
    ]


class TestLanguages:
    @pytest.mark.parametrize(
        ("name", "code"),
        [
            ("film.fr.srt", "fre"),
            ("film.fre.srt", "fre"),
            ("film.fra.srt", "fre"),  # terminology code mapped to the disc code
            ("Film.French.srt", "fre"),
            ("film_ENG.srt", "eng"),
            ("film.polski.srt", "pol"),
            ("film.polskie.srt", "pol"),
            ("film.forced.polski.srt", "pol"),
            ("film.forced.de.srt", "ger"),
            ("Le film (2019) [VF].srt", "fre"),
            ("film.srt", "und"),
            ("fr.srt", "und"),  # the first token is the name of the movie
            ("Fargo.srt", "und"),
        ],
    )
    def test_guess_from_the_file_name(self, name: str, code: str) -> None:
        assert guess_language(Path(name)) == code

    @pytest.mark.parametrize(
        "name",
        [
            "La.Vie.en.Rose.srt",
            "Le.Diner.de.Cons.srt",
            "Jules.et.Jim.srt",
            "Le.Pere.Noel.est.une.ordure.srt",
            "Life.Is.Beautiful.1997.srt",
            "Star.Wars.Episode.VI.Return.of.the.Jedi.srt",
            "Harry.Potter.Pt.1.srt",
            "Stephen.Kings.It.2017.1080p.srt",
            "Tout-en-un.srt",
            "Vol-de-nuit.srt",
            "Film.fr.2019.srt",  # the language is the last word, or it is not read
        ],
    )
    def test_a_word_of_the_title_is_no_language(self, name: str) -> None:
        assert guess_language(Path(name)) == "und"

    @pytest.mark.parametrize(
        ("name", "code"),
        [
            ("Film.en.hi.srt", "eng"),  # for the hearing impaired, not in Hindi
            ("Movie (2020).en.hi.srt", "eng"),
            ("Movie.2020.1080p.BluRay.en.HI.srt", "eng"),
            ("Film.eng.forced.srt", "eng"),
            ("Film.fr.SDH.srt", "fre"),
            ("Film.de.cc.default.srt", "ger"),
            ("Film_es_full.srt", "spa"),
            ("Film.hi.srt", "hin"),  # no language before it: Hindi
            ("Film.hi.forced.srt", "hin"),
            ("Film.forced.srt", "und"),
            ("La.Vie.en.Rose.forced.srt", "und"),
            ("forced.srt", "und"),
        ],
    )
    def test_what_may_follow_the_language_is_passed_over(self, name: str, code: str) -> None:
        assert guess_language(Path(name)) == code

    @pytest.mark.parametrize(
        ("name", "code"),
        [
            ("Film.pt-BR.srt", "por"),
            ("Film.pt_br.srt", "por"),
            ("Film.es-419.srt", "spa"),
            ("Film.zh-Hant.forced.srt", "chi"),
            ("Film.en-US.sdh.srt", "eng"),
            ("Film.fr-CA.srt", "fre"),  # the French of Canada, not Catalan
            ("Film.es-AR.forced.srt", "spa"),  # nor Arabic
            ("Film.French-CA.srt", "fre"),
            ("Film.xx-BR.srt", "und"),
            ("Mon-film-en-fr.srt", "fre"),  # no tag there: words that hyphens separate
        ],
    )
    def test_the_region_of_a_language_tag_is_passed_over(self, name: str, code: str) -> None:
        assert guess_language(Path(name)) == code

    @pytest.mark.parametrize(
        ("name", "code"),
        [("Film_en.srt", "eng"), ("film-fr.srt", "fre"), ("Film [Deutsch].srt", "ger")],
    )
    def test_whatever_separates_the_words(self, name: str, code: str) -> None:
        assert guess_language(Path(name)) == code

    @pytest.mark.parametrize(
        ("text", "code"),
        [("fr", "fre"), (" ENG ", "eng"), ("deu", "ger"), ("und", "und"), ("xx", None), ("", None)],
    )
    def test_codes(self, text: str, code: str | None) -> None:
        assert language_code(text) == code


class TestTracks:
    def test_a_new_file_track(self) -> None:
        track = subtitle_file_track(Path("C:/films/film.en.srt"))
        assert (track.path, track.language, track.enabled, track.is_file) == (
            Path("C:/films/film.en.srt"),
            "eng",
            True,
            True,
        )
        assert track.label == "film.en.srt" and track.stream_index is None

    @pytest.mark.parametrize(
        ("name", "language"),
        [
            ("film.fr.srt", "fre"),
            ("film.fr.ass", "fre"),
            ("film.de.ssa", "ger"),
            ("film.en.vtt", "eng"),
            ("film.en.hi.vtt", "eng"),  # for the hearing impaired: not in Hindi
            ("film.forced.fr.ass", "fre"),
            ("film.pt-BR.vtt", "por"),
            ("Film Name - English.SSA", "eng"),
            ("film.ass", "und"),
            ("film.vtt", "und"),
        ],
    )
    def test_a_file_of_any_format_is_a_checked_track_with_the_language_of_its_name(
        self, name: str, language: str
    ) -> None:
        track = subtitle_file_track(Path("films") / name)
        assert (track.language, track.enabled, track.is_file, track.label) == (
            language,
            True,
            True,
            name,
        )
        assert (track.offset_ms, track.default, track.color, track.size) == (0, False, None, None)

    def test_numbering_skips_unchecked_tracks(self, tracks: list[SubtitleTrack]) -> None:
        assert numbering(tracks) == [1, None, 2]

    def test_unchecking_drops_the_default(self, tracks: list[SubtitleTrack]) -> None:
        result = toggled_at(tracks, 0, False)
        assert (result[0].enabled, result[0].default) == (False, False)
        assert tracks[0].default  # the original is not touched

    def test_moving_and_relabelling(self, tracks: list[SubtitleTrack]) -> None:
        assert [t.language for t in moved_at(tracks, 2, -5)] == ["ger", "fre", "eng"]
        assert relabeled_at(tracks, 1, " SPA ")[1].language == "spa"
        with pytest.raises(TrackError, match="trois lettres"):
            relabeled_at(tracks, 1, "español")

    def test_only_files_can_be_removed(self, tracks: list[SubtitleTrack]) -> None:
        assert [t.is_file for t in without_at(tracks, 2)] == [False, False]
        with pytest.raises(TrackError, match="décochez-la"):
            without_at(tracks, 0)

    def test_one_default_at_most_and_only_a_checked_one(self, tracks: list[SubtitleTrack]) -> None:
        assert [t.default for t in with_default_at(tracks, 2)] == [False, False, True]
        assert [t.default for t in with_default_at(tracks, None)] == [False, False, False]
        with pytest.raises(TrackError, match="cochée"):
            with_default_at(tracks, 1)

    def test_bad_positions(self, tracks: list[SubtitleTrack]) -> None:
        with pytest.raises(KeyError):
            toggled_at(tracks, 9, True)
